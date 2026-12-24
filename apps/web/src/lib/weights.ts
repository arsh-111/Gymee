/** Weights are whole grams in the API (rule 3 applies the same idea to money). */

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
