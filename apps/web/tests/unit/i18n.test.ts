import { describe, expect, it } from "vitest";
import { t } from "@/lib/i18n";
import { dialArc } from "@/components/ui/productivity-dial";

describe("translations", () => {
  it("fills placeholders", () => {
    expect(t("productivity.rate", { percent: 70 })).toBe("Productivity rate 70%");
  });

  it("shows the key when a sentence is missing, so it is noticed", () => {
    expect(t("no.such.key")).toBe("no.such.key");
  });
});

describe("productivity dial", () => {
  it("never draws past a full plate or below empty", () => {
    expect(dialArc(150)).toBe(dialArc(100));
    expect(dialArc(-5)).toBe(0);
  });
});
