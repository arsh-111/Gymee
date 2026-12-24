import { describe, expect, it } from "vitest";
import { tiedRanks } from "@/features/analytics/analytics-screen";

describe("tiedRanks", () => {
  it("shares a rank between equal values and skips the places they take", () => {
    expect(tiedRanks([14, 6, 4, 1, 1, 1])).toEqual([1, 2, 3, 4, 4, 4]);
    expect(tiedRanks([5, 5, 3])).toEqual([1, 1, 3]);
    expect(tiedRanks([])).toEqual([]);
  });
});
