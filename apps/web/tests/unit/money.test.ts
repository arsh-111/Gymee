import { describe, expect, it } from "vitest";
import { formatRupees, parseRupees } from "@/lib/money";

describe("money", () => {
  it("formats paise as rupees with Indian grouping", () => {
    expect(formatRupees(250_000)).toBe("₹2,500");
    expect(formatRupees(16_700_000)).toBe("₹1,67,000");
    expect(formatRupees(250_050)).toBe("₹2,500.50");
  });

  it("parses what staff type into whole paise", () => {
    expect(parseRupees("2,500")).toBe(250_000);
    expect(parseRupees("₹2500.5")).toBe(250_050);
    expect(parseRupees("12.345")).toBeNull();
    expect(parseRupees("abc")).toBeNull();
  });
});
