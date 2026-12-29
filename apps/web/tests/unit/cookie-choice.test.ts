import { describe, expect, it } from "vitest";
import { choiceFrom } from "@/lib/cookie-choice";

describe("the answer about cookies", () => {
  it("holds for one year, yes and no alike", () => {
    for (const choice of ["accepted", "rejected"]) {
      expect(choiceFrom(`${choice}:2026-12-29`, "2026-12-29")).toBe(choice);
      expect(choiceFrom(`${choice}:2026-12-29`, "2027-12-28")).toBe(choice);
      expect(choiceFrom(`${choice}:2026-12-29`, "2027-12-29")).toBeNull();
    }
  });

  it("counts as no answer when nothing, or something else, is saved", () => {
    for (const saved of [null, "", "accepted", "maybe:2026-12-29", "accepted:soon"])
      expect(choiceFrom(saved, "2026-12-29")).toBeNull();
  });
});
