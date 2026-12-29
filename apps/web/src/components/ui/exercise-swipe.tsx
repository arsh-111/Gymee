"use client";

import Link from "next/link";
import { stillUrl } from "@/lib/still-url";
import styles from "./exercise-swipe.module.css";
import ui from "./ui.module.css";

export type SwipeExercise = { slug: string; name: string; detail: string };

/** A small still of an exercise. A plain img: small files in /public. It is decorative (the
 * name is always beside it) and disappears when there is no picture. */
export function ExerciseStill({ slug, className }: { slug: string; className?: string }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element -- see above
    <img
      className={`${styles.still} ${className ?? ""}`}
      src={stillUrl(slug)}
      alt=""
      loading="lazy"
      onError={(event) => (event.currentTarget.style.visibility = "hidden")}
    />
  );
}

/** Exercises as cards that swipe sideways, each opening its details. `isPreview` leaves the
 * links out, for the phone on the public home page. */
export function ExerciseSwipe({
  label,
  exercises,
  isPreview = false,
}: {
  label: string;
  exercises: SwipeExercise[];
  isPreview?: boolean;
}) {
  return (
    <ul className={ui.swipe} aria-label={label}>
      {exercises.map(({ slug, name, detail }, index) => {
        const face = (
          <>
            <ExerciseStill slug={slug} className={styles.picture} />
            <span className={styles.name}>{name}</span>
            <span className={styles.detail}>{detail}</span>
          </>
        );
        return (
          <li key={`${slug}-${index}`}>
            {isPreview ? (
              <span className={styles.card}>{face}</span>
            ) : (
              <Link href={`/exercises/view?slug=${slug}`} className={styles.card}>
                {face}
              </Link>
            )}
          </li>
        );
      })}
    </ul>
  );
}
