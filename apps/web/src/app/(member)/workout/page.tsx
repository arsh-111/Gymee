"use client";

import { WorkoutLogger } from "@/features/training/workout-logger";
import { FromAddress } from "@/lib/from-address";

/** `/workout?day=N` (USR-12): log the schedule's day N, or the next day to train. */
export default function WorkoutPage() {
  return <FromAddress name="day">{(day) => <WorkoutLogger dayParam={day || null} />}</FromAddress>;
}
