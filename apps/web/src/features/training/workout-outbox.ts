/**
 * Workouts waiting to reach the server (USR-12: logging works without internet). Each
 * finished workout is saved here first under the id the phone made, then sent; sending
 * it twice changes nothing on the server (rule 4). Entries carry the person's id, so a
 * workout is only ever sent by the account that logged it, even on a shared phone.
 */
import { openDB, type DBSchema, type IDBPDatabase } from "idb";
import type { components } from "@gymee/api-client";

export type WorkoutBody = components["schemas"]["LogIn"];
export type QueuedWorkout = {
  id: string;
  user_id: string;
  body: WorkoutBody;
  queued_ms: number;
  /** Set when the server refused it for good; the person decides to discard it. */
  refused_code?: string;
};

/** What happened to one send. */
export type SendOutcome = "sent" | "retry" | { refused: string };

interface OutboxDb extends DBSchema {
  workouts: { key: string; value: QueuedWorkout; indexes: { by_user: string } };
}

export const WORKOUT_DB = "gymee-workouts";

async function open(name: string): Promise<IDBPDatabase<OutboxDb>> {
  return openDB<OutboxDb>(name, 1, {
    upgrade(database, oldVersion) {
      // A later version adds stores here and never drops this one: no lost workouts.
      if (oldVersion < 1) {
        const store = database.createObjectStore("workouts", { keyPath: "id" });
        store.createIndex("by_user", "user_id");
      }
    },
  });
}

export async function queueWorkout(entry: QueuedWorkout, name = WORKOUT_DB): Promise<void> {
  const db = await open(name);
  await db.put("workouts", entry);
  db.close();
}

export async function queuedWorkouts(userId: string, name = WORKOUT_DB): Promise<QueuedWorkout[]> {
  const db = await open(name);
  const entries = await db.getAllFromIndex("workouts", "by_user", userId);
  db.close();
  return entries.sort((a, b) => a.queued_ms - b.queued_ms);
}

export async function discardWorkout(id: string, name = WORKOUT_DB): Promise<void> {
  const db = await open(name);
  await db.delete("workouts", id);
  db.close();
}

/**
 * Send this person's waiting workouts, oldest first. A sent one leaves the outbox; one the
 * server refuses for good stays, marked, until the person discards it, so nothing typed is
 * lost silently. Stops at the first failure that may pass (no internet, server busy).
 * Returns how many are still waiting.
 */
export async function sendWaiting(
  userId: string,
  send: (entry: QueuedWorkout) => Promise<SendOutcome>,
  name = WORKOUT_DB,
): Promise<number> {
  const waiting = (await queuedWorkouts(userId, name)).filter((entry) => !entry.refused_code);
  for (const entry of waiting) {
    const outcome = await send(entry);
    if (outcome === "retry") break;
    if (outcome === "sent") await discardWorkout(entry.id, name);
    else await queueWorkout({ ...entry, refused_code: outcome.refused }, name);
  }
  return (await queuedWorkouts(userId, name)).length;
}
