"use client";

import { useEffect, useState } from "react";
import { stillUrl } from "@/features/exercises/still-url";

type LibraryEntry = { slug: string; content: { name: string } };

/** Development only: the still picture of every exercise side by side, to check poses by
 * eye. Reads `public/dev-library.json` (`make figures`); the pictures come from
 * `make stills`. Each exercise in motion is checked on the 3D package's viewing page. */
export function FigureSheet() {
  const [entries, setEntries] = useState<LibraryEntry[]>([]);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    void fetch("/dev-library.json")
      .then((response) => response.json() as Promise<LibraryEntry[]>)
      .then(setEntries)
      .catch(() => setProblem("Run `make stills` first."));
  }, []);

  if (problem) return <p role="alert">{problem}</p>;
  return (
    <ul style={{ display: "flex", flexWrap: "wrap", gap: 8, listStyle: "none", padding: 0 }}>
      {entries.map(({ slug, content }) => (
        <li key={slug} style={{ width: 200 }}>
          {/* eslint-disable-next-line @next/next/no-img-element -- development sheet */}
          <img src={stillUrl(slug)} alt={content.name} width={200} height={250} />
          <p className="small">{content.name}</p>
        </li>
      ))}
    </ul>
  );
}
