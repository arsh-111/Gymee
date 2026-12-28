"use client";

import { CorrectExercise } from "@/features/exercises/review-library";
import { FromAddress } from "@/lib/from-address";

/** `/platform/exercises/view?slug=` (EXL-9): add (`new`) or correct an exercise. */
export default function CorrectExercisePage() {
  return <FromAddress name="slug">{(slug) => <CorrectExercise slug={slug} />}</FromAddress>;
}
