import { CorrectExercise } from "@/features/exercises/review-library";

/** `/platform/exercises/[slug]` (EXL-9): add (`new`) or correct an exercise. */
export default async function CorrectExercisePage({
  params,
}: PageProps<"/platform/exercises/[slug]">) {
  const { slug } = await params;
  return <CorrectExercise slug={slug} />;
}
