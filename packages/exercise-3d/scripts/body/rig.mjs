// The bones the body is skinned to, laid out from the measured joint centres (cm, bind pose).
// Right side and midline only; the player mirrors the right side to make the left.
//
// Each bone has a head (where it pivots) and a tail (where its segment ends), used to
// weight the skin by distance. Helper bones sit half-way through the shoulder, elbow, hip
// and knee so the skin there follows half the bend instead of collapsing.
import * as THREE from "three";

const v = (x, y, z) => new THREE.Vector3(x, y, z);

/** Builds the bone list. `drives` names the pose joint whose movement the bone follows. */
export function buildRig(j) {
  const bones = [];
  const add = (name, side, head, tail, extra = {}) => {
    bones.push({ name, side, head: head.clone(), tail: tail.clone(), ...extra });
  };
  const hipMid = v(0, j.hip.y, j.hip.z);
  // The pelvis pivot sits 5 cm above the hip joints, where the movement data puts its root.
  const pelvis = hipMid.clone().add(v(0, 5, 0));
  add("pelvis", "m", pelvis, j.spineBase);
  add("lumbar", "m", j.spineBase, j.chestBase);
  add("chest", "m", j.chestBase, j.neckBase);
  add("neck", "m", j.neckBase, j.headBase);
  add("head", "m", j.headBase, v(0, j.headTop, j.headBase.z));

  add("blade", "r", j.blade, j.shoulder);
  add("upperarm", "r", j.shoulder, j.elbow);
  add("forearm", "r", j.elbow, j.elbow.clone().lerp(j.wrist, 1 / 3));
  add("twist1", "r", j.elbow.clone().lerp(j.wrist, 1 / 3), j.elbow.clone().lerp(j.wrist, 2 / 3), { twist: 1 / 3 });
  add("twist2", "r", j.elbow.clone().lerp(j.wrist, 2 / 3), j.wrist, { twist: 2 / 3 });
  const middleKnuckle = j.fingers[2].knuckle;
  add("hand", "r", j.wrist, middleKnuckle);
  for (const f of j.fingers) {
    add(`${f.name}1`, "r", f.knuckle, f.midJoint, { finger: f.name });
    add(`${f.name}2`, "r", f.midJoint, f.tip, { finger: f.name });
  }
  add("thigh", "r", j.hip, j.knee);
  add("shin", "r", j.knee, j.ankle);
  add("foot", "r", j.ankle, j.toes);
  const toeTip = j.toes.clone().add(v(-0.8, -1.2, 4.5));
  add("toes", "r", j.toes, toeTip);

  // Half-way helpers: a short segment through the joint, along both neighbours.
  const helper = (name, at, before, after) => {
    const dir = after.clone().sub(before).normalize().multiplyScalar(2.5);
    add(name, "r", at, at.clone().add(dir), { helper: true, from: at.clone().sub(dir) });
  };
  helper("shoulderhelp", j.shoulder, j.blade, j.elbow);
  helper("elbowhelp", j.elbow, j.shoulder, j.wrist);
  helper("hiphelp", j.hip, pelvis, j.knee);
  helper("kneehelp", j.knee, j.hip, j.ankle);
  return bones;
}

/** Shortest distance from a point to a bone's segment (helpers span both sides of the joint). */
export function distanceToBone(point, bone) {
  const start = bone.from ?? bone.head;
  const seg = bone.tail.clone().sub(start);
  const t = Math.min(1, Math.max(0, point.clone().sub(start).dot(seg) / seg.lengthSq()));
  return point.distanceTo(start.clone().addScaledVector(seg, t));
}

/** Where on a bone's segment a point projects, 0 at the head and 1 at the tail. */
export function alongBone(point, bone) {
  const seg = bone.tail.clone().sub(bone.head);
  return point.clone().sub(bone.head).dot(seg) / seg.lengthSq();
}
