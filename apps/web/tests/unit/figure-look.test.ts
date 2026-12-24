import { describe, expect, it } from "vitest";
import { buildFigure } from "@/features/exercises/player/figure";
import { motionFocus } from "@/features/exercises/player/focus";
import type { Key, Movement } from "@/features/exercises/player/movement";
import { flexFactors } from "@/features/exercises/player/muscle-look";
import { placeAtStart } from "@/features/exercises/player/stage";

function movementOf(keys: Key[]): Movement {
  return {
    lock: "feet",
    ground: 0,
    tempo_s: 3,
    squeeze_at: 0.5,
    root: { pos: [0, 0.95, 0], rot: [0, 0, 0] },
    keys,
    props: [],
    view: [35, 10],
  };
}

describe("muscle flex (EXL-3)", () => {
  it("a squeezed muscle is shorter and thicker, a stretched one longer and thinner", () => {
    const squeezed = flexFactors(1);
    const stretched = flexFactors(0);
    expect(squeezed.length).toBeLessThan(1);
    expect(squeezed.thickness).toBeGreaterThan(1);
    expect(stretched.length).toBeGreaterThan(1);
    expect(stretched.thickness).toBeLessThan(1);
  });

  it("keeps roughly the same volume, so it reads as the same muscle", () => {
    for (const amount of [0, 0.5, 1]) {
      const { length, thickness } = flexFactors(amount);
      expect(length * thickness * thickness).toBeGreaterThan(0.9);
      expect(length * thickness * thickness).toBeLessThan(1.45);
    }
  });
});

describe("motion focus", () => {
  it("frames the moving arms in a curl, not the still legs, and traces the hands", () => {
    const curl = movementOf([
      { at: 0, pose: { elbow: [5, 90] } },
      { at: 0.5, pose: { elbow: [140, 90] } },
    ]);
    const figure = buildFigure();
    const lock = placeAtStart(figure, curl);
    const focus = motionFocus(figure, curl, lock, []);
    figure.root.updateMatrixWorld(true);
    const elbow = figure.sides.l.elbow.getWorldPosition(focus.center.clone());
    const ankle = figure.sides.l.ankle.getWorldPosition(focus.center.clone());
    expect(focus.center.distanceTo(elbow)).toBeLessThan(focus.center.distanceTo(ankle));
    expect(focus.radius).toBeLessThan(0.6);
    expect(focus.paths).toHaveLength(2); // both hands
    const heights = focus.paths[0].map((p) => p.y);
    expect(Math.max(...heights) - Math.min(...heights)).toBeGreaterThan(0.2);
    figure.dispose();
  });

  it("a held position draws no path and still frames the working muscle", () => {
    const plank = movementOf([{ at: 0, pose: {} }]);
    const figure = buildFigure();
    const lock = placeAtStart(figure, plank);
    const focus = motionFocus(figure, plank, lock, figure.muscles.get("abs") ?? []);
    expect(focus.paths).toHaveLength(0);
    expect(focus.radius).toBeGreaterThan(0.2);
    figure.dispose();
  });
});
