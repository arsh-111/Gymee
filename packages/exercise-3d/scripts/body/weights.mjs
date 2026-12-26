// Skin weights: which bones move each vertex, and how much. Four weights per vertex.
import * as THREE from "three";
import { distanceToBone } from "./rig.mjs";

const ARM_TOP = ["blade", "shoulderhelp", "upperarm"];
const TRUNK = ["pelvis", "lumbar", "chest"];
const TRUNK_TO_ARM = new Set(["chest", "lats"]);
/** Stretches the shoulder distance so only the tendon end near the armpit follows the arm. */
const ARM_REACH_SCALE = 1.6;
const THIGH = ["pelvis", "hiphelp", "thigh", "kneehelp", "shin"];

/** The bones each muscle group really crosses; a muscle never follows a joint it does not span. */
const MUSCLE_BONES = {
  chest: ["chest", ...ARM_TOP],
  frontdelts: ARM_TOP,
  delts: ARM_TOP,
  reardelts: ARM_TOP,
  traps: ["neck", "head", "chest", "blade"],
  upperback: ["chest", "blade"],
  lats: ["pelvis", "lumbar", "chest", ...ARM_TOP],
  cuff: ARM_TOP,
  lowback: TRUNK,
  abs: TRUNK,
  obliques: TRUNK,
  serratus: ["chest", "blade"],
  other: ["lumbar", "chest"],
  biceps: [...ARM_TOP, "elbowhelp", "forearm", "twist1"],
  triceps: [...ARM_TOP, "elbowhelp", "forearm"],
  forearms: ["upperarm", "elbowhelp", "forearm", "twist1", "twist2", "hand"],
  glutes: ["pelvis", "lumbar", "hiphelp", "thigh"],
  abductors: THIGH,
  quads: THIGH,
  hams: THIGH,
  adductors: THIGH,
  hipflexors: ["lumbar", ...THIGH],
  calves: ["thigh", "kneehelp", "shin", "foot"],
  shin: ["kneehelp", "shin", "foot", "toes"],
  neck: ["chest", "neck", "head", "blade"],
};

const FINGER_BONES = ["first", "second", "third", "fourth", "fifth"].flatMap((f) => [`${f}1`, `${f}2`]);

/** Bones a bone part is fixed to, by name. Long bones follow one rig bone; the spine blends. */
function boneTargets(name) {
  if (name === "femur") return ["thigh"];
  if (name === "tibia" || name === "fibula") return ["shin"];
  if (name === "patella") return ["kneehelp"];
  if (/^(hip_bone|sacrum|coccyx)$/.test(name)) return ["pelvis"];
  if (/^vertebra_l/.test(name) || /^vertebra_t1[0-2]$/.test(name)) return TRUNK;
  if (/^(vertebra_t|.*rib$|manubrium|body_of_sternum|xiphoid)/.test(name)) return ["chest"];
  if (/^(vertebra_c|atlas|axis)/.test(name)) return ["neck"];
  if (name === "clavicle" || name === "scapula") return ["blade"];
  if (name === "humerus") return ["upperarm"];
  if (name === "ulna") return ["forearm"];
  // The radius turns around the ulna, so it takes the twist bones along its length.
  if (name === "radius") return ["forearm", "twist1", "twist2"];
  throw new Error(`no bone for ${name}`);
}

/** The bones a part may follow. */
export function allowedBones(part) {
  if (part.kind === "muscle") {
    const allowed = MUSCLE_BONES[part.group];
    if (!allowed) throw new Error(`no bones for group ${part.group}`);
    return allowed;
  }
  if (part.kind === "bone") return boneTargets(part.name);
  if (part.group === "hand") return ["twist2", "hand", ...FINGER_BONES];
  if (part.group === "foot") return ["shin", "foot", "toes"];
  if (part.kind === "nail") return part.name.endsWith("foot") ? ["toes"] : FINGER_BONES.filter((b) => b.endsWith("2"));
  return ["head"]; // head skin, hair, brows, eyelashes
}

function smoothstep(a, b, x) {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

/** Spine blend by height (the brief): pelvis below L5, lumbar between, chest above T12. */
function trunkShare(y, joints) {
  const pelvis = 1 - smoothstep(joints.spineBase.y - 6, joints.spineBase.y + 4, y);
  const chest = smoothstep(joints.chestBase.y - 5, joints.chestBase.y + 7, y);
  return { pelvis, lumbar: Math.max(0, 1 - pelvis - chest), chest };
}

/** Raw weights for one vertex over the allowed bones. */
function vertexWeights(point, allowed, rig, joints, group) {
  const weights = new Map();
  const trunk = allowed.filter((b) => TRUNK.includes(b));
  // A hanging arm lies along the side of the chest and lats, so the distance to the whole
  // humerus would pull the lower muscle out with the arm. These muscles only reach the arm
  // at the shoulder: measure from the shoulder end of the arm bones.
  const isTrunkToArm = TRUNK_TO_ARM.has(group);
  for (const name of allowed) {
    if (TRUNK.includes(name)) continue;
    const bone = rig.get(name);
    const d = isTrunkToArm && ARM_TOP.includes(name) ? ARM_REACH_SCALE * point.distanceTo(bone.from ?? bone.head) : distanceToBone(point, bone);
    weights.set(name, 1 / Math.pow(d + 0.6, 4));
  }
  if (trunk.length) {
    // The trunk counts as one bone by distance, then splits by height.
    const nearest = Math.min(...trunk.map((n) => distanceToBone(point, rig.get(n))));
    const total = 1 / Math.pow(nearest + 0.6, 4);
    const share = trunkShare(point.y, joints);
    const sum = trunk.reduce((s, n) => s + share[n], 0) || 1;
    for (const n of trunk) weights.set(n, (total * share[n]) / sum || 0);
    if (trunk.length && [...weights.values()].every((w) => w === 0)) weights.set(trunk[0], 1);
  }
  return weights;
}

function neighbours(count, indices) {
  const sets = Array.from({ length: count }, () => new Set());
  for (let i = 0; i < indices.length; i += 3) {
    const [a, b, c] = [indices[i], indices[i + 1], indices[i + 2]];
    sets[a].add(b).add(c);
    sets[b].add(a).add(c);
    sets[c].add(a).add(b);
  }
  return sets.map((s) => [...s]);
}

/**
 * Four bone indices and weights per vertex for one part. `rig` maps bone names to bones;
 * `order` maps names to their index in the file. Soft parts are smoothed over the mesh so
 * no seam appears where the nearest bone changes.
 */
export function skinPart(part, rig, order, joints) {
  const allowed = allowedBones(part);
  const count = part.positions.length / 3;
  const point = new THREE.Vector3();
  let rows = [];
  for (let i = 0; i < count; i++) {
    point.fromArray(part.positions, i * 3);
    const raw = vertexWeights(point, allowed, rig, joints, part.group);
    rows.push(allowed.map((n) => raw.get(n) ?? 0));
  }
  rows = rows.map(normalise);
  const isRigid = part.kind === "bone" || part.kind === "hair" || part.group === "head";
  if (!isRigid) {
    const near = neighbours(count, part.indices);
    for (let pass = 0; pass < 4; pass++) {
      rows = rows.map((row, i) => {
        if (!near[i].length) return row;
        const mean = row.map((_, b) => near[i].reduce((s, n) => s + rows[n][b], 0) / near[i].length);
        return row.map((w, b) => 0.5 * w + 0.5 * mean[b]);
      });
    }
  }
  const index = new Uint8Array(count * 4);
  const weight = new Uint8Array(count * 4);
  rows.forEach((row, i) => {
    const top = row
      .map((w, b) => [w, b])
      .sort((x, y) => y[0] - x[0])
      .slice(0, 4);
    const sum = top.reduce((s, [w]) => s + w, 0) || 1;
    let left = 255;
    top.forEach(([w, b], k) => {
      index[i * 4 + k] = order.get(allowed[b]);
      const q = k === top.length - 1 ? left : Math.round((w / sum) * 255);
      weight[i * 4 + k] = Math.max(0, Math.min(left, q));
      left -= weight[i * 4 + k];
    });
  });
  return { index, weight };
}

function normalise(row) {
  const sum = row.reduce((s, w) => s + w, 0);
  return sum > 0 ? row.map((w) => w / sum) : row.map((_, i) => (i === 0 ? 1 : 0));
}
