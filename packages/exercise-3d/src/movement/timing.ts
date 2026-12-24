import type { Movement } from "./movement";

/**
 * Time to movement phase (the owner's brief): one repetition is a 0.45 s pause, the lift in
 * 1.5 s, a 0.6 s pause and the lowering in 2.3 s. The lift runs from the stretched end of the
 * loop to the squeezed end (`squeeze_at`). Holds breathe gently; repeating movements loop at
 * an even pace over `tempo_s`.
 *
 * The movement maths already eases in and out of each key, so phase moves evenly here.
 */

export const REP = { pause: 0.45, lift: 1.5, top: 0.6, lower: 2.3 } as const;
export const REP_SECONDS = REP.pause + REP.lift + REP.top + REP.lower;
/** Holds and repeating movements change camera every this many seconds. */
export const SWITCH_SECONDS = 4.5;

export type Rhythm = "rep" | "cycle" | "hold";

export function rhythmOf(movement: Movement): Rhythm {
  if (movement.rhythm) return movement.rhythm;
  return movement.squeeze_at === null ? "hold" : "rep";
}

/** Seconds one loop takes, so the camera can switch views between repetitions. */
export function loopSeconds(movement: Movement): number {
  const rhythm = rhythmOf(movement);
  return rhythm === "rep" ? REP_SECONDS : rhythm === "cycle" ? movement.tempo_s : SWITCH_SECONDS;
}

/** Where in the loop (0..1) the movement is `seconds` into playing. */
export function phaseAt(movement: Movement, seconds: number): number {
  const rhythm = rhythmOf(movement);
  if (rhythm === "cycle") return wrap(seconds / movement.tempo_s);
  if (rhythm === "hold") return movement.keys[0].at;
  const squeezed = movement.squeeze_at ?? 0.5;
  const stretched = squeezed + 0.5;
  const t = ((seconds % REP_SECONDS) + REP_SECONDS) % REP_SECONDS;
  if (t < REP.pause) return wrap(stretched);
  if (t < REP.pause + REP.lift) return wrap(stretched + 0.5 * ((t - REP.pause) / REP.lift));
  if (t < REP.pause + REP.lift + REP.top) return wrap(squeezed);
  return wrap(squeezed + 0.5 * ((t - REP.pause - REP.lift - REP.top) / REP.lower));
}

/** For the slider: where in one repetition (0..1 of its time) a phase falls, lift first. */
export function repFraction(movement: Movement, seconds: number): number {
  return (((seconds % loopSeconds(movement)) + loopSeconds(movement)) % loopSeconds(movement)) / loopSeconds(movement);
}

/** A hold's breathing: a slow rise and fall of the chest, 0..1, about 12 breaths a minute. */
export function breathAt(seconds: number): number {
  return 0.5 - 0.5 * Math.cos((2 * Math.PI * seconds) / 5);
}

function wrap(phase: number): number {
  return ((phase % 1) + 1) % 1;
}
