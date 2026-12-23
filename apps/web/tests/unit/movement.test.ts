import { describe, expect, it } from "vitest";
import { frameAt, type Key, type Movement } from "@/features/exercises/player/movement";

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

const knee = (movement: Movement, phase: number) => frameAt(movement, phase).joints.l_knee[0];

describe("frameAt", () => {
  const squat = movementOf([
    { at: 0, pose: { knee: [0] } },
    { at: 0.5, pose: { knee: [120] } },
  ]);

  it("hits each key exactly and loops back to the first", () => {
    expect(knee(squat, 0)).toBeCloseTo(0);
    expect(knee(squat, 0.5)).toBeCloseTo(120);
    expect(knee(squat, 1)).toBeCloseTo(0);
    expect(knee(squat, 0.25)).toBeCloseTo(60);
  });

  it("starts and stops slowly at a key where the movement turns back", () => {
    const early = knee(squat, 0.05) - knee(squat, 0);
    const middle = knee(squat, 0.275) - knee(squat, 0.225);
    expect(early).toBeLessThan(middle / 3);
  });

  it("flows through an in-between key without stopping or overshooting", () => {
    const climb = movementOf([
      { at: 0, pose: { knee: [0] } },
      { at: 0.25, pose: { knee: [60] } },
      { at: 0.5, pose: { knee: [120] } },
    ]);
    const before = knee(climb, 0.25) - knee(climb, 0.24);
    const after = knee(climb, 0.26) - knee(climb, 0.25);
    expect(before).toBeGreaterThan(0.5);
    expect(after).toBeGreaterThan(0.5);
    for (let phase = 0; phase < 1; phase += 0.01) {
      expect(knee(climb, phase)).toBeLessThanOrEqual(120.0001);
      expect(knee(climb, phase)).toBeGreaterThanOrEqual(-0.0001);
    }
  });

  it("moves the root and the lift between keys that set them", () => {
    const jump = movementOf([
      { at: 0, pose: {} },
      { at: 0.5, pose: {}, root: { pos: [0, 1.2, 0] }, lift: [0, 0.3, 0] },
    ]);
    expect(frameAt(jump, 0.5).root.pos[1]).toBeCloseTo(1.2);
    expect(frameAt(jump, 0.5).lift[1]).toBeCloseTo(0.3);
    expect(frameAt(jump, 0).root.pos[1]).toBeCloseTo(0.95);
  });
});
