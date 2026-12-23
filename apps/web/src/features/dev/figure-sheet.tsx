"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import type { MuscleId } from "@/features/exercises/player/figure";
import type { Movement } from "@/features/exercises/player/movement";
import { renderStills } from "@/features/exercises/player/still";

type LibraryEntry = {
  slug: string;
  content: {
    name: string;
    muscles_main: MuscleId[];
    muscles_helper: MuscleId[];
    movement: Movement;
  };
};

/** Development only: frames of several exercises side by side, to check poses by eye.
 * Reads `public/dev-library.json`, which `make figures` writes from the API's library. */
export function FigureSheet() {
  const params = useSearchParams();
  const [cells, setCells] = useState<{ label: string; src: string }[]>([]);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    const wanted = params.get("slugs")?.split(",") ?? null;
    const phases = (params.get("phases") ?? "0,0.5").split(",").map(Number);
    void fetch("/dev-library.json")
      .then((response) => response.json() as Promise<LibraryEntry[]>)
      .then((library) => {
        const chosen = library.filter((entry) => !wanted || wanted.includes(entry.slug));
        const stills = chosen.flatMap((entry) =>
          phases.map((phase) => ({
            label: `${entry.slug} @ ${phase}`,
            still: {
              movement: entry.content.movement,
              main: entry.content.muscles_main,
              helpers: entry.content.muscles_helper,
              phase,
            },
          })),
        );
        const pictures = renderStills(
          stills.map((s) => s.still),
          320,
          360,
        );
        setCells(stills.map((s, i) => ({ label: s.label, src: pictures[i] })));
      })
      .catch((caught: unknown) => setProblem(String(caught)));
  }, [params]);

  return (
    <main style={{ padding: 8 }}>
      {problem && <p role="alert">{problem}</p>}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 320px)", gap: 4 }}>
        {cells.map((cell) => (
          <figure key={cell.label} style={{ margin: 0 }}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={cell.src} alt={cell.label} width={320} height={360} />
            <figcaption style={{ fontSize: 12 }}>{cell.label}</figcaption>
          </figure>
        ))}
      </div>
    </main>
  );
}
