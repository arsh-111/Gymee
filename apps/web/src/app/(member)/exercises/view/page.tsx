"use client";

import { ExerciseDetail } from "@/features/exercises/exercise-detail";
import { FromAddress } from "@/lib/from-address";

/** `/exercises/view?slug=` (EXL-2 to EXL-5, EXL-11 to EXL-13). */
export default function ExercisePage() {
  return <FromAddress name="slug">{(slug) => <ExerciseDetail slug={slug} />}</FromAddress>;
}
