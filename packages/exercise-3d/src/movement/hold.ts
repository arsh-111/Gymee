import * as THREE from "three";
import type { Rig, Side } from "../body/rig";
import { frameAt, type Frame, type Movement } from "./movement";

/**
 * Keeping the body where it belongs (EXL-2): the locked point stays put (feet on the floor,
 * hands on the bar, pelvis on the bench), resting points sit on their surface, and the
 * whole body is lifted for the air time of a jump. The lock holds one point; `perform`
 * then plants each locked foot and keeps every foot above the floor.
 */

const world = (object: THREE.Object3D, local?: THREE.Vector3) =>
  local ? object.localToWorld(local.clone()) : object.getWorldPosition(new THREE.Vector3());

const KNEE_FRONT = new THREE.Vector3(0, 0, 0.055);
const SHOULDER_BLADES = new THREE.Vector3(0, 0.17, -0.12);

/** The point that must stay put. */
export function lockPoint(rig: Rig, lock: Movement["lock"]): THREE.Vector3 | null {
  const { l, r } = rig.sides;
  if (lock === "feet") return world(l.ball).add(world(r.ball)).multiplyScalar(0.5);
  if (lock === "l_foot") return world(l.ball);
  if (lock === "hands") return world(l.grip).add(world(r.grip)).multiplyScalar(0.5);
  // Kneeling: the front of the knees stays on the floor.
  if (lock === "knees") return world(l.knee, KNEE_FRONT).add(world(r.knee, KNEE_FRONT)).multiplyScalar(0.5);
  return null;
}

/** The foot that carries the body when it pivots on `pivot` (hands down in a plank): the
 * one farther away, so a knee driven forward (mountain climber) never props the body up. */
function supportingFoot(rig: Rig, pivot: THREE.Vector3): Side {
  const { l, r } = rig.sides;
  return world(l.ankle).distanceTo(pivot) >= world(r.ankle).distanceTo(pivot) ? "l" : "r";
}

/** The lowest of the points that rest on a surface. */
function lowestPoint(
  rig: Rig,
  points: NonNullable<Movement["floor"]>["points"] | "l_foot",
  pivot: THREE.Vector3 | null = null,
): THREE.Vector3 {
  const { l, r } = rig.sides;
  const footPoints = (side: Side) => [rig.sides[side].ball, rig.sides[side].heel, rig.sides[side].toe].map((p) => world(p));
  const candidates =
    points === "l_foot"
      ? footPoints("l")
      : points === "feet"
        ? pivot
          ? footPoints(supportingFoot(rig, pivot))
          : [...footPoints("l"), ...footPoints("r")]
        : points === "knees"
          ? [world(l.knee, KNEE_FRONT), world(r.knee, KNEE_FRONT)]
          : points === "hands"
            ? [world(l.grip), world(r.grip)]
            : [world(rig.chest, SHOULDER_BLADES)];
  return candidates.reduce((low, p) => (p.y < low.y ? p : low), candidates[0]);
}

/** Puts the first pose's locked points at the ground height and returns where they stay.
 * Changes `movement.root.pos` (a working copy the player owns). */
export function placeAtStart(rig: Rig, movement: Movement): THREE.Vector3 | null {
  rig.apply(frameAt(movement, movement.keys[0].at));
  rig.root.updateMatrixWorld(true);
  if (movement.ground !== null && movement.lock !== "pelvis") {
    const grounded = movement.lock === "none" ? "feet" : movement.lock;
    movement.root.pos[1] += movement.ground - lowestPoint(rig, grounded).y;
    rig.apply(frameAt(movement, movement.keys[0].at));
    rig.root.updateMatrixWorld(true);
  }
  if (movement.floor) tipOntoSurface(rig, movement.floor, lockPoint(rig, movement.lock));
  return lockPoint(rig, movement.lock);
}

/** Tips the body about `pivot` until its resting points touch the surface (side view). */
function tipOntoSurface(rig: Rig, floor: NonNullable<Movement["floor"]>, pivot: THREE.Vector3 | null) {
  const centre = pivot ?? world(rig.root);
  // A few passes, because the lowest point can change (toes, then heels) as the body tips.
  for (let pass = 0; pass < 3; pass++) {
    const resting = lowestPoint(rig, floor.points, pivot);
    if (Math.abs(resting.y - floor.y) < 0.002) return;
    const dy = resting.y - centre.y;
    const dz = resting.z - centre.z;
    const radius = Math.hypot(dy, dz);
    const height = floor.y - centre.y;
    if (radius < 0.05 || Math.abs(height) > radius) return;
    const beta = Math.atan2(dz, dy);
    const base = Math.acos(height / radius);
    const [a, b] = [base - beta, -base - beta].map((x) => Math.atan2(Math.sin(x), Math.cos(x)));
    rotateAbout(rig.root, centre, Math.abs(a) < Math.abs(b) ? a : b);
  }
}

function rotateAbout(root: THREE.Object3D, centre: THREE.Vector3, angle: number) {
  const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), angle);
  root.position.sub(centre).applyQuaternion(turn).add(centre);
  root.quaternion.premultiply(turn);
  root.updateMatrixWorld(true);
}

/** Keeps the locked point in place, rests the body on its surface, then adds any lift. */
export function holdLock(rig: Rig, movement: Movement, target: THREE.Vector3 | null, lift: Frame["lift"] = [0, 0, 0]) {
  rig.root.updateMatrixWorld(true);
  if (target) {
    const now = lockPoint(rig, movement.lock);
    if (now) {
      rig.root.position.add(target.clone().sub(now));
      rig.root.updateMatrixWorld(true);
    }
  }
  if (movement.floor) tipOntoSurface(rig, movement.floor, target);
  if (lift[0] || lift[1] || lift[2]) {
    rig.root.position.add(new THREE.Vector3(...lift));
    rig.root.updateMatrixWorld(true);
  }
}

/**
 * Where each ankle must be for its foot to rest flat on the floor where the first pose
 * puts it (`plant_feet`): the ankle moved down until the lowest point of the sole is at 0.
 */
export function footPlants(rig: Rig): Record<Side, THREE.Vector3> {
  rig.root.updateMatrixWorld(true);
  const plant = (side: Side) => {
    const s = rig.sides[side];
    const lowest = Math.min(...[s.ball, s.heel, s.toe].map((p) => world(p).y));
    const ankle = world(s.ankle);
    return ankle.setY(ankle.y - lowest);
  };
  return { l: plant("l"), r: plant("r") };
}
