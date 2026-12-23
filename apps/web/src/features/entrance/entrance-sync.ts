/**
 * Keeping the entrance device and the server in step (B8 "How scans upload safely").
 * The device only adds scans; the server alone changes members and status.
 */
import createClient from "openapi-fetch";
import type { components, paths } from "@gymee/api-client";
import { ApiError, unwrap } from "@/lib/api";
import type { EntranceStore, SavedMember } from "./entrance-store";

type SyncMembersOut = components["schemas"]["SyncMembersOut"];
type SyncScansIn = components["schemas"]["SyncScansIn"];
type SyncScansOut = components["schemas"]["SyncScansOut"];
type DeviceMember = components["schemas"]["DeviceMemberOut"];

export const APP_VERSION = "1";
export const BATCH_SIZE = 100;
export const SYNC_EVERY_MS = 5 * 60_000;
const FIRST_RETRY_MS = 5_000;
const LONGEST_RETRY_MS = 5 * 60_000;
const UPLOAD_LOCK = "gymee-entrance-upload";

export type DeviceApi = {
  getMembers(query: {
    cursor?: string;
    device_time: string;
    pending_scans: number;
    app_version: string;
  }): Promise<SyncMembersOut>;
  postScans(body: SyncScansIn): Promise<SyncScansOut>;
  getPhoto(url: string): Promise<Blob>;
};

/** AUTH-6: the device's own sign-in. It never sends a person's cookies. */
export function deviceApi(token: string): DeviceApi {
  const client = createClient<paths>({ baseUrl: "", credentials: "omit" });
  client.use({
    onRequest({ request }) {
      request.headers.set("Authorization", `Device ${token}`);
      return request;
    },
  });
  return {
    async getMembers(query) {
      return unwrap(await client.GET("/api/v1/sync/members", { params: { query } }));
    },
    async postScans(body) {
      return unwrap(await client.POST("/api/v1/sync/scans", { body }));
    },
    async getPhoto(url) {
      const response = await fetch(url, { credentials: "omit" });
      if (!response.ok) throw new ApiError(response.status, "photo_unavailable", null);
      return response.blob();
    },
  };
}

export function isCancelledError(error: unknown): boolean {
  return error instanceof ApiError && error.code === "device_cancelled";
}

export function isNotSetUpError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

/** B8: retry after 5 seconds, doubling up to 5 minutes, with a random spread so
 * devices that lost the internet together do not all retry together. */
export function nextRetryDelayMs(attempt: number, random: () => number = Math.random): number {
  const base = Math.min(LONGEST_RETRY_MS, FIRST_RETRY_MS * 2 ** attempt);
  return Math.round(base * (0.8 + random() * 0.4));
}

function toSaved(member: DeviceMember): SavedMember {
  return {
    id: member.id,
    name: member.name,
    photo_key: member.photo_key,
    ends_on: member.ends_on,
    status: member.status,
    qr_keys: member.qr_keys,
    credential_ids: member.qr_keys.map((k) => k.credential_id.replace(/-/g, "")),
    card_hashes: member.card_hashes,
  };
}

async function savePhotos(store: EntranceStore, api: DeviceApi, members: DeviceMember[]) {
  for (const member of members) {
    if (!member.photo_key || !member.photo_url || (await store.hasPhoto(member.photo_key)))
      continue;
    try {
      await store.putPhoto(member.photo_key, await api.getPhoto(member.photo_url));
    } catch {
      // A missing photo only means no photo on screen; the next sync tries again.
    }
  }
}

/** ATT-10: the whole list the first time, then changes only. Raises the API error; a
 * cancelled device (ATT-14) erases its member list first. */
export async function syncMemberList(store: EntranceStore, api: DeviceApi): Promise<void> {
  const cursor = await store.getState<string>("cursor");
  let listing: SyncMembersOut;
  try {
    listing = await api.getMembers({
      ...(cursor ? { cursor } : {}),
      device_time: new Date().toISOString(),
      pending_scans: await store.countScans(),
      app_version: APP_VERSION,
    });
  } catch (error) {
    if (isCancelledError(error)) {
      await store.eraseMembers();
      await store.setState("isCancelled", true);
    }
    throw error;
  }
  const saved = listing.members.map(toSaved);
  if (listing.is_full) await store.replaceMembers(saved);
  else await store.applyChanges(saved, listing.removed);
  if (listing.cursor) await store.setState("cursor", listing.cursor);
  await store.setState("clockOffsetMs", listing.clock_offset_ms);
  await store.setState("codeMaxAgeSeconds", listing.code_max_age_seconds);
  await store.setState("lastSyncAt", Date.parse(listing.server_time));
  await savePhotos(store, api, listing.members);
}

/** Send waiting scans, oldest first, up to 100 at a time, until none are left. A scan
 * leaves the outbox only after the server answered for it (ATT-11). Raises on failure;
 * whatever was confirmed before stays confirmed. Returns how many were sent. */
export async function uploadWaiting(store: EntranceStore, api: DeviceApi): Promise<number> {
  let sent = 0;
  for (;;) {
    const batch = await store.oldestScans(BATCH_SIZE);
    if (batch.length === 0) return sent;
    const answer = await api.postScans({
      device_time: new Date().toISOString(),
      app_version: APP_VERSION,
      // What will still wait once this batch is saved, for the owner's screen (ATT-13).
      pending_scans: (await store.countScans()) - batch.length,
      scans: batch.map(({ scan_id, scanned_at, code }) => ({ scan_id, scanned_at, code })),
    });
    const waiting = new Set(batch.map((s) => s.scan_id));
    const answered = answer.results.map((r) => r.scan_id).filter((id) => waiting.has(id));
    if (answered.length === 0) throw new Error("The server answered for none of the scans.");
    await store.removeScans(answered);
    await store.setState("clockOffsetMs", answer.clock_offset_ms);
    sent += answered.length;
  }
}

/** Only one tab uploads at a time (B8): another tab already holding the lock is left
 * to finish. Browsers without Web Locks have one tab in practice. */
export async function withUploadLock(work: () => Promise<void>): Promise<void> {
  if (typeof navigator === "undefined" || !("locks" in navigator)) return work();
  await navigator.locks.request(UPLOAD_LOCK, { ifAvailable: true }, async (lock) => {
    if (lock) await work();
  });
}
