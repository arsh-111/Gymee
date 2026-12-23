/**
 * What the entrance device does with one scanned text, offline (B8, ATT-1, ATT-2, ATT-5).
 * A code it can trust, or one it cannot check yet (a member not on the device), is
 * saved to the outbox before the answer is shown. An old or forged code is not saved.
 */
import { cardHash, isFresh, parseCode, verifyPhoneCode } from "@/lib/entrance-codes";
import type { EntranceStore, SavedMember, WaitingScan } from "./entrance-store";

export type DisplayStatus = "active" | "due" | "frozen" | "expired";

export type Verdict =
  | {
      kind: "recorded";
      member: SavedMember | null;
      status: DisplayStatus | null;
      daysLeft: number | null;
    }
  | { kind: "old_code" }
  | { kind: "forged" }
  | { kind: "not_a_code" };

const DAY_MS = 86_400_000;

function localIsoDate(ms: number): string {
  const d = new Date(ms);
  const month = String(d.getMonth() + 1).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Active or Expired from the saved end date (B8 "What works without internet"), so a
 * list a few days old still shows the truth for a membership that ended since. */
export function displayStatus(
  member: SavedMember,
  nowMs: number,
): { status: DisplayStatus; daysLeft: number | null } {
  if (!member.ends_on) return { status: "expired", daysLeft: null };
  // The end date is the last day the member may train, so it counts: ends today = 1 day left,
  // the same count staff and the member see.
  const daysLeft =
    Math.round(
      (Date.parse(`${member.ends_on}T00:00:00Z`) - Date.parse(`${localIsoDate(nowMs)}T00:00:00Z`)) /
        DAY_MS,
    ) + 1;
  if (daysLeft < 1) return { status: "expired", daysLeft: null };
  if (member.status === "frozen") return { status: "frozen", daysLeft };
  if (member.status === "due_soon") return { status: "due", daysLeft };
  return { status: "active", daysLeft };
}

async function findMember(
  store: EntranceStore,
  text: string,
  nowMs: number,
  maxAgeSeconds: number,
): Promise<Verdict> {
  const code = parseCode(text);
  if (code === null) return { kind: "not_a_code" };
  let member: SavedMember | undefined;
  if (code.kind === "phone") {
    // Checked before the signature: an old code is refused even for an unknown member.
    if (!isFresh(code.madeAtMs, nowMs, maxAgeSeconds)) return { kind: "old_code" };
    member = await store.memberByCredential(code.credentialId);
    const key = member?.qr_keys.find(
      (k) => k.credential_id.replace(/-/g, "") === code.credentialId,
    );
    if (key && !(await verifyPhoneCode(code, key.public_key))) return { kind: "forged" };
  } else {
    member = await store.memberByCard(await cardHash(code));
  }
  if (!member) return { kind: "recorded", member: null, status: null, daysLeft: null };
  return { kind: "recorded", member, ...displayStatus(member, nowMs) };
}

/** Check one scan and, if it should count, save it. `nowMs` is the device clock
 * corrected by the offset measured at the last sync. */
export async function checkScan(
  store: EntranceStore,
  text: string,
  nowMs: number,
  maxAgeSeconds: number,
): Promise<Verdict> {
  const verdict = await findMember(store, text, nowMs, maxAgeSeconds);
  if (verdict.kind !== "recorded") return verdict;
  const scan: WaitingScan = {
    scan_id: crypto.randomUUID(),
    scanned_at: new Date(nowMs).toISOString(),
    scanned_ms: nowMs,
    code: text.trim(),
    member_id: verdict.member?.id ?? null,
  };
  await store.addScan(scan);
  return verdict;
}
