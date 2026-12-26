import * as THREE from "three";
import type { Rig, Side } from "../body/rig";

/**
 * Two-bone inverse kinematics for arms and legs (the owner's brief): the hand or foot goes
 * exactly to a target, the limb's bones keep their lengths, and the elbow or knee bends
 * toward the direction the data's own pose gave it (so a squat's knees still follow the toes).
 *
 * It sets the pose joints (shoulder and elbow, or hip and knee) of the rig; call it after
 * `rig.apply` and the hold, before drawing.
 */

const scratch = { q: new THREE.Quaternion(), m: new THREE.Matrix4() };

function worldPosition(object: THREE.Object3D): THREE.Vector3 {
  return object.getWorldPosition(new THREE.Vector3());
}

/**
 * Turns `upper` and bends `lower` so the end of `lower` (its child `end`) reaches `target`.
 * `bendsForward`: the elbow folds the forearm toward the upper arm's front (+Z); the knee
 * folds the shin toward the back.
 */
function reach(
  upper: THREE.Object3D,
  lower: THREE.Object3D,
  end: THREE.Object3D,
  target: THREE.Vector3,
  bendsForward: boolean,
): void {
  upper.updateMatrixWorld(true);
  const a = worldPosition(upper);
  const middle = worldPosition(lower);
  const tip = worldPosition(end);
  const upperLength = a.distanceTo(middle);
  const lowerLength = middle.distanceTo(tip);
  // The way the joint already points (from the data), kept as the bend direction.
  const toTarget = target.clone().sub(a);
  const distance = THREE.MathUtils.clamp(toTarget.length(), Math.abs(upperLength - lowerLength) + 1e-4, upperLength + lowerLength - 1e-4);
  const along = toTarget.normalize();
  const pole = middle.clone().sub(a);
  pole.addScaledVector(along, -pole.dot(along));
  if (pole.lengthSq() < 1e-8) pole.copy(bendsForward ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(0, 0, -1)).addScaledVector(along, -along.z);
  pole.normalize();
  const cos = (upperLength ** 2 + distance ** 2 - lowerLength ** 2) / (2 * upperLength * distance);
  const sin = Math.sqrt(Math.max(0, 1 - cos * cos));
  const joint = a.clone().addScaledVector(along, upperLength * cos).addScaledVector(pole, upperLength * sin);
  const reached = a.clone().addScaledVector(along, distance);

  // Upper bone: its -Y runs to the joint; +Z is the side the lower bone folds toward (arm)
  // or away from (leg), so the hinge (local X) lies across the bend.
  const limb = joint.clone().sub(a).normalize();
  const fold = reached.clone().sub(joint).normalize();
  const side = fold.clone().addScaledVector(limb, -fold.dot(limb));
  if (side.lengthSq() < 1e-8) side.copy(pole);
  side.normalize();
  const y = limb.clone().negate();
  const z = bendsForward ? side : side.clone().negate();
  const x = new THREE.Vector3().crossVectors(y, z).normalize();
  // Rebuild Z from X and Y so the three axes are exactly square to each other.
  const worldQuat = new THREE.Quaternion().setFromRotationMatrix(scratch.m.makeBasis(x, y, new THREE.Vector3().crossVectors(x, y)));
  const parentQuat = upper.parent ? upper.parent.getWorldQuaternion(scratch.q) : new THREE.Quaternion();
  upper.quaternion.copy(parentQuat.invert().multiply(worldQuat));
  // Lower bone: a hinge about its own X by the angle between the two bones.
  const bend = Math.acos(THREE.MathUtils.clamp(limb.dot(fold), -1, 1));
  lower.quaternion.setFromAxisAngle(new THREE.Vector3(1, 0, 0), bendsForward ? -bend : bend);
  upper.updateMatrixWorld(true);
}

/** Puts a hand's grip point on `target`, moving the shoulder and elbow. */
export function reachWithArm(rig: Rig, side: Side, target: THREE.Vector3): void {
  const s = rig.sides[side];
  // The grip is not on the forearm's line, so aim the wrist where the grip lands on target.
  const offset = worldPosition(s.grip).sub(worldPosition(s.wrist));
  for (let pass = 0; pass < 6; pass++) {
    reach(s.shoulder, s.elbow, s.wrist, target.clone().sub(offset), true);
    offset.copy(worldPosition(s.grip).sub(worldPosition(s.wrist)));
  }
}

/**
 * Puts an ankle on `target`, moving the hip and knee. With `footTurn` (the foot's world
 * turn when it was planted) the foot stays flat on the floor exactly as it was.
 */
export function reachWithLeg(rig: Rig, side: Side, target: THREE.Vector3, footTurn?: THREE.Quaternion): void {
  const s = rig.sides[side];
  reach(s.hip, s.knee, s.ankle, target, false);
  if (footTurn) {
    const parent = s.knee.getWorldQuaternion(new THREE.Quaternion());
    s.ankle.quaternion.copy(parent.invert().multiply(footTurn));
    s.ankle.updateMatrixWorld(true);
  }
}

