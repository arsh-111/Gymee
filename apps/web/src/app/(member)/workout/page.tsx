import { WorkoutLogger } from "@/features/training/workout-logger";

/** `/workout?day=N` (USR-12): log the schedule's day N, or the next day to train. */
export default async function WorkoutPage({ searchParams }: PageProps<"/workout">) {
  const { day } = await searchParams;
  return <WorkoutLogger dayParam={typeof day === "string" ? day : null} />;
}
