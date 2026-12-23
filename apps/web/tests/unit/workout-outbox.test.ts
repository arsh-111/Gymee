import "fake-indexeddb/auto";
import { describe, expect, it } from "vitest";
import {
  queueWorkout,
  queuedWorkouts,
  sendWaiting,
  type QueuedWorkout,
} from "@/features/training/workout-outbox";

let dbCount = 0;
const freshDb = () => `outbox-test-${(dbCount += 1)}`;

function workout(id: string, user_id = "rohan", queued_ms = 1): QueuedWorkout {
  return {
    id,
    user_id,
    queued_ms,
    body: { performed_on: "2026-12-23", sets: [{ exercise: "push-up", reps: 10 }] },
  };
}

describe("workout outbox", () => {
  it("keeps workouts until they are sent, oldest first", async () => {
    const db = freshDb();
    await queueWorkout(workout("b", "rohan", 2), db);
    await queueWorkout(workout("a", "rohan", 1), db);
    const sent: string[] = [];
    const left = await sendWaiting(
      "rohan",
      async (entry) => {
        sent.push(entry.id);
        return "sent";
      },
      db,
    );
    expect(sent).toEqual(["a", "b"]);
    expect(left).toBe(0);
  });

  it("stops at a failure that may pass and keeps everything after it", async () => {
    const db = freshDb();
    await queueWorkout(workout("a", "rohan", 1), db);
    await queueWorkout(workout("b", "rohan", 2), db);
    const left = await sendWaiting("rohan", async () => "retry", db);
    expect(left).toBe(2);
  });

  it("marks a refused workout instead of losing it, and never retries it by itself", async () => {
    const db = freshDb();
    await queueWorkout(workout("a"), db);
    await sendWaiting("rohan", async () => ({ refused: "invalid_input" }), db);
    const [kept] = await queuedWorkouts("rohan", db);
    expect(kept.refused_code).toBe("invalid_input");
    let calls = 0;
    await sendWaiting(
      "rohan",
      async () => {
        calls += 1;
        return "sent";
      },
      db,
    );
    expect(calls).toBe(0);
  });

  it("sends only the signed-in person's workouts on a shared phone", async () => {
    const db = freshDb();
    await queueWorkout(workout("mine", "rohan"), db);
    await queueWorkout(workout("theirs", "neha"), db);
    const sent: string[] = [];
    await sendWaiting(
      "rohan",
      async (entry) => {
        sent.push(entry.id);
        return "sent";
      },
      db,
    );
    expect(sent).toEqual(["mine"]);
    expect(await queuedWorkouts("neha", db)).toHaveLength(1);
  });
});
