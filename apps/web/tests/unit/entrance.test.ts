/**
 * The entrance device offline (B8, B13 "Offline"): saved list, codes, outbox and retries.
 * The server half of these acceptance lines is in apps/api/tests/integration/test_entrance.py.
 */
import "fake-indexeddb/auto";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { checkScan, displayStatus } from "@/features/entrance/check-scan";
import { EntranceStore, type SavedMember } from "@/features/entrance/entrance-store";
import {
  nextRetryDelayMs,
  syncMemberList,
  uploadWaiting,
  type DeviceApi,
} from "@/features/entrance/entrance-sync";
import { ApiError } from "@/lib/api";
import { cardHash, makePhoneCode, makePhoneKey, parseCode } from "@/lib/entrance-codes";

const NOW = Date.parse("2026-12-23T10:00:00+05:30");
const MAX_AGE = 60;
let dbCount = 0;
let store: EntranceStore;
let dbName: string;

beforeEach(async () => {
  dbName = `entrance-test-${dbCount++}`;
  store = await EntranceStore.open(dbName);
});

afterEach(() => store.close());

function cardText(n: number): string {
  return `C1.${String(n).padStart(22, "a")}`;
}

async function memberWithCard(
  n: number,
  endsOn: string | null = "2027-03-22",
): Promise<SavedMember> {
  const code = parseCode(cardText(n));
  if (code?.kind !== "card") throw new Error("bad test card");
  return {
    id: `member-${n}`,
    name: `Member ${n}`,
    photo_key: `photos/${n}.jpg`,
    ends_on: endsOn,
    status: endsOn && endsOn >= "2026-12-23" ? "active" : "expired",
    qr_keys: [],
    credential_ids: [],
    card_hashes: [await cardHash(code)],
  };
}

/** A fake server that saves each scan id once, like the real one (ATT-11). */
function fakeServer() {
  const saved = new Set<string>();
  let failNext = 0;
  let loseAnswerNext = 0;
  const api: DeviceApi = {
    async getMembers() {
      throw new Error("not used");
    },
    async postScans(body) {
      if (failNext > 0) {
        failNext--;
        throw new TypeError("Failed to fetch"); // No internet.
      }
      const results = body.scans.map((s) => {
        const isNew = !saved.has(s.scan_id);
        saved.add(s.scan_id);
        return { scan_id: s.scan_id, result: isNew ? "saved" : "duplicate", flag: null } as const;
      });
      if (loseAnswerNext > 0) {
        loseAnswerNext--;
        throw new TypeError("Failed to fetch"); // Saved, but the answer never arrived.
      }
      return { results, server_time: new Date().toISOString(), clock_offset_ms: 0 };
    },
    async getPhoto() {
      return new Blob(["photo"]);
    },
  };
  return {
    api,
    saved,
    failNext: (n: number) => (failNext = n),
    loseAnswerNext: (n: number) => (loseAnswerNext = n),
  };
}

describe("saved member list", () => {
  it("with 500 members saved and the internet off, shows the right name, photo and status for 50 different members", async () => {
    const list = await Promise.all(
      Array.from({ length: 500 }, (_, n) =>
        memberWithCard(n, n % 10 === 0 ? "2026-12-01" : "2027-03-22"),
      ),
    );
    await store.replaceMembers(list);
    for (let n = 0; n < 500; n += 10) {
      const verdict = await checkScan(store, cardText(n + 3), NOW, MAX_AGE);
      expect(verdict.kind).toBe("recorded");
      if (verdict.kind !== "recorded") continue;
      expect(verdict.member?.name).toBe(`Member ${n + 3}`);
      expect(verdict.member?.photo_key).toBe(`photos/${n + 3}.jpg`);
      expect(verdict.status).toBe("active");
      const expired = await checkScan(store, cardText(n), NOW, MAX_AGE);
      expect(expired.kind === "recorded" && expired.status).toBe("expired");
    }
    expect(await store.countScans()).toBe(100); // Expired members are still recorded (ATT-9).
  });

  it("works out Expired from the saved end date, even if the list says active", () => {
    const member = { status: "active", ends_on: "2026-12-22" } as SavedMember;
    expect(displayStatus(member, NOW)).toEqual({ status: "expired", daysLeft: null });
    expect(displayStatus({ ...member, ends_on: "2026-12-30" }, NOW)).toEqual({
      status: "active",
      daysLeft: 8, // 23 to 30 December, both days counted
    });
    expect(displayStatus({ ...member, ends_on: "2026-12-23" }, NOW).daysLeft).toBe(1); // ends today
  });

  it("downloads the whole list first, then applies changes and removals", async () => {
    const calls: (string | undefined)[] = [];
    const member = (id: string, name: string) => ({
      id,
      name,
      photo_key: null,
      photo_url: null,
      ends_on: "2027-03-22",
      status: "active",
      qr_keys: [],
      card_hashes: [],
    });
    const responses = [
      {
        members: [member("a", "Asha"), member("b", "Vikram")],
        removed: [],
        cursor: "c1",
        is_full: true,
      },
      { members: [member("a", "Asha Rao")], removed: ["b"], cursor: "c2", is_full: false },
    ];
    const api: DeviceApi = {
      async getMembers(query) {
        calls.push(query.cursor);
        return {
          ...responses[calls.length - 1]!,
          server_time: new Date(NOW).toISOString(),
          clock_offset_ms: 1500,
          code_max_age_seconds: 60,
        };
      },
      postScans: async () => {
        throw new Error("not used");
      },
      getPhoto: async () => new Blob([]),
    };
    await syncMemberList(store, api);
    await syncMemberList(store, api);
    expect(calls).toEqual([undefined, "c1"]);
    expect((await store.allMembers()).map((m) => m.name)).toEqual(["Asha Rao"]);
    expect(await store.getState("clockOffsetMs")).toBe(1500);
    expect(await store.getState("lastSyncAt")).toBe(NOW);
  });

  it("a cancelled device erases its member list but keeps waiting scans", async () => {
    await store.replaceMembers([await memberWithCard(1)]);
    await checkScan(store, cardText(1), NOW, MAX_AGE);
    const api: DeviceApi = {
      getMembers: async () => {
        throw new ApiError(403, "device_cancelled", null);
      },
      postScans: async () => {
        throw new Error("not used");
      },
      getPhoto: async () => new Blob([]),
    };
    await expect(syncMemberList(store, api)).rejects.toThrow();
    expect(await store.countMembers()).toBe(0);
    expect(await store.getState("isCancelled")).toBe(true);
    expect(await store.countScans()).toBe(1);
  });
});

describe("phone codes", () => {
  async function memberWithPhone() {
    const { keys, publicKey } = await makePhoneKey();
    const credential = "0f8fad5b-d9cb-469f-a165-70867728950e";
    const member: SavedMember = {
      ...(await memberWithCard(9)),
      qr_keys: [{ credential_id: credential, public_key: publicKey }],
      credential_ids: [credential.replace(/-/g, "")],
    };
    await store.replaceMembers([member]);
    return { keys, credential };
  }

  it("a valid code is checked offline and recorded", async () => {
    const { keys, credential } = await memberWithPhone();
    const code = await makePhoneCode(credential, keys.privateKey, NOW - 20_000);
    const verdict = await checkScan(store, code, NOW, MAX_AGE);
    expect(verdict.kind === "recorded" && verdict.member?.name).toBe("Member 9");
    expect(await store.countScans()).toBe(1);
  });

  it("a screenshot taken two minutes earlier is rejected and not recorded", async () => {
    const { keys, credential } = await memberWithPhone();
    const screenshot = await makePhoneCode(credential, keys.privateKey, NOW - 120_000);
    expect((await checkScan(store, screenshot, NOW, MAX_AGE)).kind).toBe("old_code");
    expect(await store.countScans()).toBe(0);
  });

  it("a code signed by another phone is refused", async () => {
    const { credential } = await memberWithPhone();
    const other = await makePhoneKey();
    const forged = await makePhoneCode(credential, other.keys.privateKey, NOW);
    expect((await checkScan(store, forged, NOW, MAX_AGE)).kind).toBe("forged");
  });

  it("a fresh code of a member not yet on the device is recorded for the server to match", async () => {
    const other = await makePhoneKey();
    const code = await makePhoneCode(crypto.randomUUID(), other.keys.privateKey, NOW);
    const verdict = await checkScan(store, code, NOW, MAX_AGE);
    expect(verdict).toEqual({ kind: "recorded", member: null, status: null, daysLeft: null });
    expect(await store.countScans()).toBe(1);
  });

  it("anything else is not a code", async () => {
    expect((await checkScan(store, "https://example.com", NOW, MAX_AGE)).kind).toBe("not_a_code");
  });
});

describe("outbox and upload", () => {
  async function scanMany(count: number) {
    await store.replaceMembers([await memberWithCard(1)]);
    for (let n = 0; n < count; n++) await checkScan(store, cardText(1), NOW + n * 1000, MAX_AGE);
  }

  it("with Wi-Fi off, 20 scans are stored, and all 20 appear once after reconnecting", async () => {
    await scanMany(20);
    const server = fakeServer();
    server.failNext(1);
    await expect(uploadWaiting(store, server.api)).rejects.toThrow();
    expect(await store.countScans()).toBe(20);
    expect(await uploadWaiting(store, server.api)).toBe(20);
    expect(server.saved.size).toBe(20);
    expect(await store.countScans()).toBe(0);
  });

  it("the device restarts with 100 scans waiting, and all 100 upload", async () => {
    await scanMany(100);
    store.close();
    store = await EntranceStore.open(dbName); // A restart: a new connection to the same data.
    const server = fakeServer();
    expect(await uploadWaiting(store, server.api)).toBe(100);
    expect(server.saved.size).toBe(100);
  });

  it("the internet is cut halfway through an upload of 300 scans; after it returns the server holds exactly 300", async () => {
    await scanMany(300);
    const server = fakeServer();
    server.loseAnswerNext(1); // The first batch is saved but its answer is lost.
    await expect(uploadWaiting(store, server.api)).rejects.toThrow();
    expect(await store.countScans()).toBe(300);
    await uploadWaiting(store, server.api);
    expect(server.saved.size).toBe(300);
    expect(await store.countScans()).toBe(0);
  });

  it("sends oldest first, at most 100 at a time", async () => {
    await scanMany(150);
    const sizes: number[] = [];
    const firstTimes: string[] = [];
    const server = fakeServer();
    const api: DeviceApi = {
      ...server.api,
      async postScans(body) {
        sizes.push(body.scans.length);
        firstTimes.push(body.scans[0]!.scanned_at);
        return server.api.postScans(body);
      },
    };
    await uploadWaiting(store, api);
    expect(sizes).toEqual([100, 50]);
    expect(firstTimes[0]! < firstTimes[1]!).toBe(true);
  });

  it("retries after 5 seconds, doubling to 5 minutes, with a random spread", () => {
    expect(nextRetryDelayMs(0, () => 0.5)).toBe(5_000);
    expect(nextRetryDelayMs(1, () => 0.5)).toBe(10_000);
    expect(nextRetryDelayMs(20, () => 0.5)).toBe(300_000);
    expect(nextRetryDelayMs(0, () => 0)).toBe(4_000);
    expect(nextRetryDelayMs(0, () => 1)).toBe(6_000);
  });
});

describe("RFID cards (ATT-7)", () => {
  it("hashes a tapped number the same way the server does, whatever the letter case", async () => {
    // sha256("R1.04A1B2C3D4"), as apps/api/app/modules/attendance/codes.py computes it.
    const serverHash = "5c7700a7d0d713fa8b1e7c61816a6250f124e9deac4b59efb2287793a0e0d600";
    for (const typed of ["04a1b2c3d4", " 04A1B2C3D4 "]) {
      const code = parseCode(typed);
      if (code?.kind !== "card") throw new Error("not read as a card");
      expect(await cardHash(code)).toBe(serverHash);
    }
  });

  it("ignores numbers too short or too long to be a card", () => {
    expect(parseCode("1234567")).toBeNull();
    expect(parseCode("1".repeat(21))).toBeNull();
  });
});
