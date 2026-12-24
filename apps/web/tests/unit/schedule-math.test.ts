import { describe, expect, it } from "vitest";
import { estimateMinutes, moveItem, nextDayIndex } from "@/features/training/schedule-math";
import { gramsToKg, kgToGrams } from "@/lib/weights";

const item = (sets: number, reps: number | null, seconds: number | null = null, rest_s = 60) => ({
  sets,
  reps,
  seconds,
  rest_s,
});

describe("schedule math", () => {
  it("estimates a session from sets, repetitions, holds and rest", () => {
    // 3 x (10 x 3 s + 60 s) = 270 s, 3 x (30 s + 45 s) = 225 s: 495 s, about 10 minutes.
    expect(estimateMinutes([item(3, 10), item(3, null, 30, 45)])).toBe(10);
    expect(estimateMinutes([])).toBe(5);
  });

  it("picks the training day after the last workout and skips rest days", () => {
    const days = [
      { name: "Mon", items: [item(3, 10)] },
      { name: "Tue", items: [] },
      { name: "Wed", items: [item(3, 10)] },
    ];
    expect(nextDayIndex(days, null)).toBe(0);
    expect(nextDayIndex(days, "Mon")).toBe(2);
    expect(nextDayIndex(days, "Wed")).toBe(0);
    expect(nextDayIndex(days, "Renamed day")).toBe(0);
    expect(nextDayIndex([{ name: "Rest", items: [] }], null)).toBe(-1);
  });

  it("converts kilograms and grams without decimals in storage", () => {
    expect(gramsToKg(42500)).toBe("42.5");
    expect(gramsToKg(null)).toBe("");
    expect(kgToGrams("42.5")).toBe(42500);
    expect(kgToGrams("12,25")).toBe(12250);
    expect(kgToGrams("")).toBeNull();
    expect(kgToGrams("-3")).toBeNull();
  });

  it("moves entries within bounds only", () => {
    expect(moveItem(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
    expect(moveItem(["a", "b"], 0, -1)).toEqual(["a", "b"]);
  });
});
