import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { BODY_HEADER_URL } from "../body/asset";
import { createBody } from "../body/body";
import type { BodySource } from "../body/load";
import type { Side } from "../body/rig";
import { lockPoint } from "../movement/hold";
import { frameAt, type Movement } from "../movement/movement";
import { perform } from "./perform";

/**
 * The brief's automatic checks, over every exercise in the library: the body loads and
 * poses, bones keep their length, hands stay on the bar, locked feet do not slide and
 * nothing goes through the floor. The library comes from the API (`make figures`).
 */

const PUBLIC = fileURLToPath(new URL("../../../../apps/web/public/", import.meta.url));
const LIBRARY = `${PUBLIC}dev-library.json`;
const PHASES = Array.from({ length: 21 }, (_, i) => i / 20);
const SIDES: Side[] = ["l", "r"];
// Tolerances, metres: bones are rigid; a hand on a bar or a planted foot may wobble by the
// joint solver's accuracy; skin points sit a little below the joint they hang from.
const BONE_STRETCH = 0.005;
const ON_BAR = 0.03;
const PLANTED = 0.03;
const BELOW_FLOOR = 0.03;

type Entry = { slug: string; content: { muscles_main: string[]; muscles_helper: string[]; movement: Movement } };

function readBody(): BodySource {
  const header = JSON.parse(readFileSync(`${PUBLIC}${BODY_HEADER_URL.slice(1)}`, "utf8"));
  const file = readFileSync(`${PUBLIC}anatomy/${header.binary}`);
  return { header, buffer: file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength) as ArrayBuffer };
}

if (!existsSync(LIBRARY)) throw new Error("apps/web/public/dev-library.json is missing: run `make figures` first");
const library = JSON.parse(readFileSync(LIBRARY, "utf8")) as Entry[];
const body = createBody(readBody());
const { rig } = body;
const at = (o: THREE.Object3D) => o.getWorldPosition(new THREE.Vector3());

function boneLengths(): number[] {
  return SIDES.flatMap((side) => {
    const s = rig.sides[side];
    return [
      at(s.shoulder).distanceTo(at(s.elbow)),
      at(s.elbow).distanceTo(at(s.grip)),
      at(s.hip).distanceTo(at(s.knee)),
      at(s.knee).distanceTo(at(s.ankle)),
    ];
  });
}

function floorPoints(): [string, THREE.Vector3][] {
  const named: [string, THREE.Vector3][] = [["head", at(rig.head)]];
  for (const side of SIDES) {
    const s = rig.sides[side];
    named.push([`${side} heel`, at(s.heel)], [`${side} toe`, at(s.toe)], [`${side} knee`, at(s.knee)], [`${side} hand`, at(s.grip)]);
  }
  return named;
}

rig.apply({ joints: {}, root: { pos: [0, 1, 0], rot: [0, 0, 0] } });
rig.update();
const restLengths = boneLengths();

describe("every exercise in the library", () => {
  it("has the whole library to check", () => {
    expect(library.length).toBeGreaterThanOrEqual(71);
  });

  for (const { slug, content } of library) {
    it(`${slug}: poses with rigid bones, hands on the bar, feet planted, above the floor`, () => {
      const { movement } = content;
      const performance = perform(body, movement, { main: content.muscles_main, helpers: content.muscles_helper });
      try {
        performance.pose(0);
        const lockStart = lockPoint(rig, movement.lock);
        const footLocked = movement.lock === "feet" ? SIDES : movement.lock === "l_foot" ? (["l"] as Side[]) : [];
        const ballsStart = Object.fromEntries(SIDES.map((side) => [side, at(rig.sides[side].ball)]));
        for (const phase of PHASES) {
          performance.pose(phase);
          boneLengths().forEach((length, i) => expect(Math.abs(length - restLengths[i]), `${slug} bone ${i} at ${phase}`).toBeLessThan(BONE_STRETCH));
          const bar = performance.equipment.barGrips();
          if (bar) for (const side of SIDES) expect(at(rig.sides[side].grip).distanceTo(bar[side]), `${slug} ${side} hand at ${phase}`).toBeLessThan(ON_BAR);
          // A jump lifts the locked point on purpose.
          const lift = new THREE.Vector3(...frameAt(movement, phase).lift);
          if (lockStart) {
            const moved = lockPoint(rig, movement.lock)!.sub(lift).sub(lockStart);
            // Feet are checked along the floor, as below.
            if (footLocked.length) moved.setY(0);
            expect(moved.length(), `${slug} lock at ${phase}`).toBeLessThan(PLANTED);
          }
          for (const side of footLocked) {
            // Sliding is moving along the floor. A heel that lifts (a lunge's back foot) may
            // tip the rigid foot onto its toes, which raises the ball a little.
            const moved = at(rig.sides[side].ball).sub(lift).sub(ballsStart[side]).setY(0);
            expect(moved.length(), `${slug} ${side} foot at ${phase}`).toBeLessThan(PLANTED);
          }
          for (const [name, point] of floorPoints()) expect(point.y, `${slug} ${name} at ${phase}`).toBeGreaterThan(-BELOW_FLOOR);
        }
      } finally {
        performance.dispose();
      }
    });
  }
});
