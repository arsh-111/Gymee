import { describe, expect, it } from "vitest";
import { formatDuration, weekOf } from "@/lib/dates";

describe("formatDuration", () => {
  it("shows minutes, whole hours and both", () => {
    expect(formatDuration(45)).toBe("45 min");
    expect(formatDuration(120)).toBe("2 h");
    expect(formatDuration(90)).toBe("1 h 30 min");
    expect(formatDuration(0)).toBe("0 min");
  });
});

describe("weekOf", () => {
  it("runs Monday to Sunday, also across a month and a year", () => {
    const newYear = weekOf("2027-01-01"); // a Friday
    expect(newYear[0]).toBe("2026-12-28");
    expect(newYear[6]).toBe("2027-01-03");
  });

  it("keeps a Sunday in the week that is ending", () => {
    expect(weekOf("2026-12-27")[0]).toBe("2026-12-21");
    expect(weekOf("2026-12-27")[6]).toBe("2026-12-27");
  });
});
