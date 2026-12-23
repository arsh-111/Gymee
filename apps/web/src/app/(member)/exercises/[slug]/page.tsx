import { ExerciseDetail } from "@/features/exercises/exercise-detail";

/** `/exercises/[slug]` (EXL-2 to EXL-5, EXL-11 to EXL-13). */
export default async function ExercisePage({ params }: PageProps<"/exercises/[slug]">) {
  const { slug } = await params;
  return <ExerciseDetail slug={slug} />;
}
