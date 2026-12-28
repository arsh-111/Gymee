import styles from "./exercise-loop.module.css";

/** One repetition of an exercise from the 3D library, played as a strip of 30 frames made by
 * `make stills`: one small picture instead of the 3D player. Still with reduced motion. */
export function ExerciseLoop({ slug }: { slug: string }) {
  return (
    <div className={styles.loop} aria-hidden="true">
      <div
        className={styles.frames}
        style={{ backgroundImage: `url(/exercise-loops/${slug}.webp)` }}
      />
    </div>
  );
}
