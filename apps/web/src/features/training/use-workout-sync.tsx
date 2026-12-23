"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useOnline } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Banner } from "@/components/ui/state-view";
import {
  discardWorkout,
  queuedWorkouts,
  sendWaiting,
  type QueuedWorkout,
  type SendOutcome,
} from "./workout-outbox";

/** One send of one workout. Network trouble and server trouble are tried again later;
 * a refusal (for example an exercise no longer in the library) is kept for the person. */
async function sendWorkout(entry: QueuedWorkout): Promise<SendOutcome> {
  try {
    const result = await api.PUT("/api/v1/training/logs/{log_id}", {
      params: { path: { log_id: entry.id } },
      body: entry.body,
    });
    const { ok, status } = result.response;
    if (ok) return "sent";
    if (status === 401 || status === 408 || status === 429 || status >= 500) return "retry";
    return { refused: (result.error as { code?: string } | undefined)?.code ?? "server_error" };
  } catch {
    return "retry"; // No internet.
  }
}

/** USR-12: sends waiting workouts when the screen opens and whenever the phone comes
 * back online. `waiting` lists what is still on the phone. */
export function useWorkoutSync(userId: string | undefined) {
  const isOnline = useOnline();
  const [waiting, setWaiting] = useState<QueuedWorkout[]>([]);

  const sync = useCallback(async () => {
    if (!userId) return;
    try {
      if (navigator.onLine) await sendWaiting(userId, sendWorkout);
    } finally {
      setWaiting(await queuedWorkouts(userId));
    }
  }, [userId]);

  useEffect(() => {
    void sync();
  }, [sync, isOnline]);

  const discard = useCallback(
    async (id: string) => {
      await discardWorkout(id);
      await sync();
    },
    [sync],
  );

  return { waiting, sync, discard };
}

/** Workouts still on the phone: how many wait for the internet, and any the server
 * refused, which the person can discard. */
export function WaitingWorkouts({
  waiting,
  onDiscard,
}: {
  waiting: QueuedWorkout[];
  onDiscard: (id: string) => void;
}) {
  const refused = waiting.filter((entry) => entry.refused_code);
  const pending = waiting.length - refused.length;
  if (!waiting.length) return null;
  return (
    <div className="stack">
      {pending > 0 && <Banner tone="warn">{t("workout.waiting", { count: pending })}</Banner>}
      {refused.map((entry) => (
        <Banner key={entry.id} tone="bad">
          {t("workout.refused", { date: entry.body.performed_on })}{" "}
          <Button variant="ghost" onClick={() => onDiscard(entry.id)}>
            {t("workout.discard")}
          </Button>
        </Banner>
      ))}
    </div>
  );
}
