/**
 * The entrance device's own database (B8 "Entrance device"): the saved member list,
 * waiting scans, photos and sync state, all in IndexedDB so they survive closing the
 * app, restarting the device and updating the app (ATT-12).
 */
import { openDB, type DBSchema, type IDBPDatabase } from "idb";

export type SavedMember = {
  id: string;
  name: string;
  photo_key: string | null;
  ends_on: string | null;
  status: string;
  qr_keys: { credential_id: string; public_key: string }[];
  /** Credential ids without dashes, as they appear in a phone code. */
  credential_ids: string[];
  card_hashes: string[];
};

export type WaitingScan = {
  scan_id: string;
  scanned_at: string;
  scanned_ms: number;
  code: string;
  member_id: string | null;
};

export type StateKey =
  "token" | "cursor" | "lastSyncAt" | "clockOffsetMs" | "codeMaxAgeSeconds" | "isCancelled";

interface EntranceDb extends DBSchema {
  members: {
    key: string;
    value: SavedMember;
    indexes: { by_credential: string; by_card: string };
  };
  outbox: { key: string; value: WaitingScan; indexes: { by_time: number } };
  photos: { key: string; value: Blob };
  state: { key: StateKey; value: unknown };
}

export const ENTRANCE_DB = "gymee-entrance";

export class EntranceStore {
  private constructor(private readonly db: IDBPDatabase<EntranceDb>) {}

  static async open(name: string = ENTRANCE_DB): Promise<EntranceStore> {
    const db = await openDB<EntranceDb>(name, 1, {
      upgrade(database, oldVersion) {
        // ATT-12: a later version adds stores or indexes here and never deletes the
        // outbox, so an app update cannot lose waiting scans.
        if (oldVersion < 1) {
          const members = database.createObjectStore("members", { keyPath: "id" });
          members.createIndex("by_credential", "credential_ids", { multiEntry: true });
          members.createIndex("by_card", "card_hashes", { multiEntry: true });
          const outbox = database.createObjectStore("outbox", { keyPath: "scan_id" });
          outbox.createIndex("by_time", "scanned_ms");
          database.createObjectStore("photos");
          database.createObjectStore("state");
        }
      },
    });
    return new EntranceStore(db);
  }

  close(): void {
    this.db.close();
  }

  async getState<T>(key: StateKey): Promise<T | undefined> {
    return (await this.db.get("state", key)) as T | undefined;
  }

  async setState(key: StateKey, value: unknown): Promise<void> {
    await this.db.put("state", value, key);
  }

  // --- Member list (ATT-10) ---

  /** First download: the whole list replaces what was saved. */
  async replaceMembers(list: SavedMember[]): Promise<void> {
    const tx = this.db.transaction("members", "readwrite");
    await tx.store.clear();
    await Promise.all(list.map((m) => tx.store.put(m)));
    await tx.done;
  }

  async applyChanges(changed: SavedMember[], removedIds: string[]): Promise<void> {
    const tx = this.db.transaction("members", "readwrite");
    await Promise.all([
      ...changed.map((m) => tx.store.put(m)),
      ...removedIds.map((id) => tx.store.delete(id)),
    ]);
    await tx.done;
  }

  /** ATT-14: a cancelled device keeps nothing about members. Waiting scans stay. */
  async eraseMembers(): Promise<void> {
    const tx = this.db.transaction(["members", "photos", "state"], "readwrite");
    await Promise.all([
      tx.objectStore("members").clear(),
      tx.objectStore("photos").clear(),
      tx.objectStore("state").delete("cursor"),
    ]);
    await tx.done;
  }

  async memberById(id: string): Promise<SavedMember | undefined> {
    return this.db.get("members", id);
  }

  async memberByCredential(credentialId: string): Promise<SavedMember | undefined> {
    return this.db.getFromIndex("members", "by_credential", credentialId);
  }

  async memberByCard(hash: string): Promise<SavedMember | undefined> {
    return this.db.getFromIndex("members", "by_card", hash);
  }

  async countMembers(): Promise<number> {
    return this.db.count("members");
  }

  async allMembers(): Promise<SavedMember[]> {
    return this.db.getAll("members");
  }

  // --- Photos ---

  async putPhoto(key: string, photo: Blob): Promise<void> {
    await this.db.put("photos", photo, key);
  }

  async getPhoto(key: string): Promise<Blob | undefined> {
    return this.db.get("photos", key);
  }

  async hasPhoto(key: string): Promise<boolean> {
    return (await this.db.getKey("photos", key)) !== undefined;
  }

  // --- Outbox (ATT-5, ATT-11) ---

  /** Saved before the result is shown, so a scan is never lost to a crash (B8). */
  async addScan(scan: WaitingScan): Promise<void> {
    await this.db.put("outbox", scan);
  }

  async oldestScans(limit: number): Promise<WaitingScan[]> {
    return this.db.getAllFromIndex("outbox", "by_time", null, limit);
  }

  /** Called only with scans the server has answered for (B8). */
  async removeScans(scanIds: string[]): Promise<void> {
    const tx = this.db.transaction("outbox", "readwrite");
    await Promise.all(scanIds.map((id) => tx.store.delete(id)));
    await tx.done;
  }

  async countScans(): Promise<number> {
    return this.db.count("outbox");
  }
}
