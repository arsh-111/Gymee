/** Small calculations for the plan, workout and home screens. No React, no network. */

export type PlannedItem = {
  sets: number;
  reps: number | null;
  seconds: number | null;
  rest_s: number;
};
export type PlannedDay = { name: string; items: PlannedItem[] };

// About three seconds a repetition, which is the library's usual tempo.
const SECONDS_PER_REP = 3;

/** Rough length of one day's session in minutes, rounded to 5 and never under 5. */
export function estimateMinutes(items: PlannedItem[]): number {
  const seconds = items.reduce((total, item) => {
    const work = item.seconds ?? (item.reps ?? 0) * SECONDS_PER_REP;
    return total + item.sets * (work + item.rest_s);
  }, 0);
  return Math.max(5, Math.round(seconds / 300) * 5);
}

/**
 * The day to train next: the training day after the latest workout's day, matched by
 * name and skipping rest days (days with no exercises). The first training day when
 * nothing matches. -1 when the schedule has no training day at all.
 */
export function nextDayIndex(days: PlannedDay[], lastDayName: string | null | undefined): number {
  const training = days.flatMap((day, index) => (day.items.length ? [index] : []));
  if (!training.length) return -1;
  const last = lastDayName ? days.findIndex((day) => day.name === lastDayName) : -1;
  if (last === -1) return training[0];
  return training.find((index) => index > last) ?? training[0];
}

/** Grams as kilograms for the screen: 42500 → "42.5". */
export function gramsToKg(grams: number | null | undefined): string {
  if (!grams) return "";
  return String(Math.round(grams / 10) / 100);
}

/** Kilograms typed by the person as whole grams; empty or invalid input is no weight. */
export function kgToGrams(kg: string): number | null {
  const value = Number(kg.replace(",", "."));
  if (!kg.trim() || !Number.isFinite(value) || value <= 0) return null;
  return Math.round(value * 1000);
}

/** Move one entry of a list up or down, returning a new list. */
export function moveItem<T>(list: T[], index: number, by: -1 | 1): T[] {
  const target = index + by;
  if (target < 0 || target >= list.length) return list;
  const next = [...list];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}
