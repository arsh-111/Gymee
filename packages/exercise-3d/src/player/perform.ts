import * as THREE from "three";
import type { Body } from "../body/body";
import type { MuscleGroup } from "../body/format";
import type { Side } from "../body/rig";
import { anchorsOf, buildEquipment, type Equipment } from "../equipment/equipment";
import { footPlants, holdLock, placeAtStart } from "../movement/hold";
import { reachWithArm, reachWithLeg } from "../movement/ik";
import { frameAt, squeezeAmount, type Movement } from "../movement/movement";

/**
 * One exercise performed by the body: poses it for any phase of the loop, keeps it on its
 * locks and equipment, and colours the muscles (EXL-3).
 */

/** Muscle names in the exercise data, and the body's muscle groups they colour. */
/** Surface muscles lying over a deeper one: the erectors under the lats' sheet, the
 * rotator cuff under the deltoids and traps. */
const COVERED_BY: Partial<Record<MuscleGroup, MuscleGroup[]>> = {
  lowback: ["lats", "serratus"],
  // The external oblique's tendon sheet lies over the rectus abdominis.
  abs: ["obliques"],
  cuff: ["delts", "reardelts", "traps"],
};

export const MUSCLE_GROUP_OF: Record<string, MuscleGroup> = {
  chest: "chest",
  front_delts: "frontdelts",
  side_delts: "delts",
  rear_delts: "reardelts",
  biceps: "biceps",
  triceps: "triceps",
  forearms: "forearms",
  traps: "traps",
  upper_back: "upperback",
  lats: "lats",
  lower_back: "lowback",
  abs: "abs",
  obliques: "obliques",
  glutes: "glutes",
  hip_flexors: "hipflexors",
  quads: "quads",
  hamstrings: "hams",
  adductors: "adductors",
  abductors: "abductors",
  calves: "calves",
  serratus: "serratus",
  neck: "neck",
  shin: "shin",
  cuff: "cuff",
};

// A planted foot this close to its spot is left alone, metres.
const BALL_TOLERANCE_M = 0.005;

export const LOOK_COLOURS = {
  stretch: new THREE.Color(0x2f6bff),
  squeeze: new THREE.Color(0xe0262b),
  helper: new THREE.Color(0xf47a16),
} as const;

export type Performance = {
  equipment: Equipment;
  mainGroups: MuscleGroup[];
  helperGroups: MuscleGroup[];
  /** Poses everything for a phase (0..1); `breath` (0..1) lifts the chest in holds. */
  pose: (phase: number, breath?: number) => void;
  /** 1 squeezed, 0 stretched, at a phase. */
  squeezeAt: (phase: number) => number;
  dispose: () => void;
};

export function perform(
  body: Body,
  source: Movement,
  muscles: { main: string[]; helpers: string[] },
): Performance {
  // A working copy: placing the body at the start changes the root's height.
  const movement: Movement = structuredClone(source);
  const { rig } = body;
  const lockTarget = placeAtStart(rig, movement);
  const equipment = buildEquipment(movement.props, rig, anchorsOf(rig));
  const plants = movement.plant_feet ? footPlants(rig) : null;
  const footTurns = plants
    ? {
        l: rig.sides.l.ankle.getWorldQuaternion(new THREE.Quaternion()),
        r: rig.sides.r.ankle.getWorldQuaternion(new THREE.Quaternion()),
      }
    : null;
  const plantedSides: Side[] = !movement.plant_hand ? [] : movement.plant_hand.side === "both" ? ["l", "r"] : [movement.plant_hand.side];
  const handPlants = new Map(
    plantedSides.map((side) => [side, rig.sides[side].grip.getWorldPosition(new THREE.Vector3()).setY(movement.plant_hand!.y)]),
  );
  const verticalBar = movement.props.find((p) => p.kind === "barbell" && p.hold === "hands" && p.path === "vertical");
  const barLine = verticalBar
    ? rig.sides.l.grip.getWorldPosition(new THREE.Vector3()).add(rig.sides.r.grip.getWorldPosition(new THREE.Vector3())).multiplyScalar(0.5)
    : null;
  const sides: Side[] = ["l", "r"];
  for (const side of sides) rig.setGrip(side, equipment.grips[side] ? 1 : 0.15);

  const toGroups = (names: string[]) =>
    names.map((n) => MUSCLE_GROUP_OF[n]).filter((g): g is MuscleGroup => Boolean(g));
  const mainGroups = toGroups(muscles.main);
  const helperGroups = toGroups(muscles.helpers).filter((g) => !mainGroups.includes(g));

  const lockedFeet: Side[] = movement.plant_feet ? [] : movement.lock === "feet" ? sides : movement.lock === "l_foot" ? ["l"] : [];
  const ballPlants = new Map(lockedFeet.map((side) => [side, rig.sides[side].ball.getWorldPosition(new THREE.Vector3())]));

  /** Bends the leg so the ball of the foot lands on `at`, keeping the foot's own angle. */
  function putBallAt(side: Side, at: THREE.Vector3): void {
    const s = rig.sides[side];
    // Leave a foot that is already there: on a straight leg the solver has no knee bend to
    // aim by and would twist the leg, swinging the foot round.
    if (s.ball.getWorldPosition(new THREE.Vector3()).distanceTo(at) < BALL_TOLERANCE_M) return;
    moveFoot(side, at.clone().sub(s.ball.getWorldPosition(new THREE.Vector3())));
  }

  /** Moves a foot by `shift` with the leg, keeping the foot's own turn (so the ball lands
   * exactly, and a straight leg's twist cannot swing the foot round). */
  function moveFoot(side: Side, shift: THREE.Vector3): void {
    const s = rig.sides[side];
    const turn = s.ankle.getWorldQuaternion(new THREE.Quaternion());
    reachWithLeg(rig, side, s.ankle.getWorldPosition(new THREE.Vector3()).add(shift), turn);
  }

  function pose(phase: number, breath = 0): void {
    const frame = frameAt(movement, phase);
    if (breath) frame.joints.chest = [frame.joints.chest[0] - 2.5 * breath, frame.joints.chest[1], frame.joints.chest[2]];
    rig.apply(frame);
    holdLock(rig, movement, lockTarget, frame.lift);
    const onBar = equipment.barGrips();
    if (onBar) for (const side of sides) reachWithArm(rig, side, onBar[side]);
    if (barLine) {
      // The bar only moves up and down over its first place; the hands reach for it.
      const left = rig.sides.l.grip.getWorldPosition(new THREE.Vector3());
      const right = rig.sides.r.grip.getWorldPosition(new THREE.Vector3());
      const shift = new THREE.Vector3(barLine.x, 0, barLine.z).sub(left.clone().add(right).multiplyScalar(0.5).setY(0));
      reachWithArm(rig, "l", left.add(shift));
      reachWithArm(rig, "r", right.add(shift));
    }
    if (plants && footTurns) for (const side of sides) reachWithLeg(rig, side, plants[side], footTurns[side]);
    for (const [side, at] of handPlants) reachWithArm(rig, side, at);
    const pedals = equipment.pedalTargets?.(phase);
    // The ball of each foot rides its pedal.
    if (pedals) for (const side of sides) putBallAt(side, pedals[side]);
    // A locked foot stays exactly where it stood (the lock alone holds only the point
    // between the feet, so a squat would slide them); the heel may still lift.
    const lift = new THREE.Vector3(...frame.lift);
    for (const [side, at] of ballPlants) putBallAt(side, at.clone().add(lift));
    // No foot goes through the floor: a free foot swinging through (a knee drive), or the
    // rigid toes of a planted foot whose heel lifts (the back foot of a lunge), which then
    // rest on their tips.
    if (!pedals) {
      for (const side of sides) {
        const s = rig.sides[side];
        const lowest = Math.min(...[s.ball, s.heel, s.toe].map((p) => p.getWorldPosition(new THREE.Vector3()).y));
        if (lowest < 0) moveFoot(side, new THREE.Vector3(0, -lowest, 0));
      }
    }
    body.update();
    equipment.update();
    paint(squeezeAmount(movement, phase));
  }

  // Muscles that lie over a deeper working muscle turn see-through so it can be seen.
  const covering = new Set(
    [...mainGroups, ...helperGroups].flatMap((g) => COVERED_BY[g] ?? []).filter((g) => !mainGroups.includes(g)),
  );

  function paint(squeeze: number): void {
    const effort = movement.squeeze_at === null ? 0.75 : squeeze;
    const tint = LOOK_COLOURS.stretch.clone().lerp(LOOK_COLOURS.squeeze, effort);
    for (const [group, { material }] of body.muscles) {
      if (mainGroups.includes(group as MuscleGroup)) {
        material.look({ tint, tintAmount: 0.82, glow: 0.12 + 0.33 * effort, swell: 2 * effort - 1, dim: 0, opacity: 1 });
      } else if (helperGroups.includes(group as MuscleGroup)) {
        material.look({ tint: LOOK_COLOURS.helper, tintAmount: 0.7, glow: 0.08 + 0.12 * effort, swell: 0.3 * effort, dim: 0, opacity: covering.has(group as MuscleGroup) ? 0.45 : 1 });
      } else {
        material.look({ tintAmount: 0, glow: 0, swell: 0, dim: 0.7, opacity: covering.has(group as MuscleGroup) ? 0.25 : 1 });
      }
    }
  }

  return {
    equipment,
    mainGroups,
    helperGroups,
    pose,
    squeezeAt: (phase) => squeezeAmount(movement, phase),
    dispose: () => equipment.dispose(),
  };
}
