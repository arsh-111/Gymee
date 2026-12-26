import { describe, expect, it } from "vitest";
import type { Movement } from "./movement";
import { REP, REP_SECONDS, phaseAt, rhythmOf } from "./timing";

const lift = { squeeze_at: 0, keys: [{ at: 0 }, { at: 0.5 }], tempo_s: 3 } as unknown as Movement;

describe("repetition timing", () => {
  it("takes 4.85 s: pause, lift, pause, lower", () => {
    expect(REP_SECONDS).toBeCloseTo(4.85);
  });

  it("waits at the stretch, lifts to the squeeze, waits, then lowers", () => {
    expect(phaseAt(lift, 0.2)).toBeCloseTo(0.5);
    expect(phaseAt(lift, REP.pause + REP.lift / 2)).toBeCloseTo(0.75);
    expect(phaseAt(lift, REP.pause + REP.lift + 0.3)).toBeCloseTo(0);
    expect(phaseAt(lift, REP_SECONDS - REP.lower / 2)).toBeCloseTo(0.25);
  });

  it("treats a movement without a squeeze as a hold", () => {
    expect(rhythmOf({ ...lift, squeeze_at: null } as unknown as Movement)).toBe("hold");
  });
});
