import { describe, expect, it } from "vitest";
import { formatDuration } from "@/lib/dates";

describe("formatDuration", () => {
  it("shows minutes, whole hours and both", () => {
    expect(formatDuration(45)).toBe("45 min");
    expect(formatDuration(120)).toBe("2 h");
    expect(formatDuration(90)).toBe("1 h 30 min");
    expect(formatDuration(0)).toBe("0 min");
  });
});
