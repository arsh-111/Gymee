import { notFound } from "next/navigation";
import { Suspense } from "react";
import { FigureSheet } from "@/features/dev/figure-sheet";

/** `/dev/figures`: development only, the still picture of every exercise (`make stills` first). */
export default function FiguresPage() {
  if (process.env.NODE_ENV === "production") notFound();
  return (
    <Suspense>
      <FigureSheet />
    </Suspense>
  );
}
