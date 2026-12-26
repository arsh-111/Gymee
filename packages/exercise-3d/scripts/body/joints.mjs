// Joint centres found from the bones themselves (the brief: fit a sphere to the femur and
// humerus heads; the middle of the condyles for knees and elbows). Right side, centimetres.
import * as THREE from "three";
import { splitName } from "./classify.mjs";
import { readFbx } from "./meshes.mjs";

/** Bones the rig measures, full resolution, right side and midline: name -> Vector3[]. */
export function readLandmarkBones(skeletonPath) {
  const wanted =
    /^(femur|tibia|fibula|humerus|radius|ulna|clavicle|scapula|talus|calcaneus|hip_bone|sacrum|vertebra_[clt]\d+|atlas_c1|parietal_bone|(first|second|third|fourth|fifth)_(metacarpal|metatarsal)_bone|(proximal|middle|distal)_phalanx_of_(first|second|third|fourth|fifth)_finger_of_(hand|foot)|(lunate|scaphoid|capitate)_bone)$/;
  const bones = new Map();
  for (const { raw, geometry } of readFbx(skeletonPath)) {
    const { base, side } = splitName(raw);
    if (side === "l" || !wanted.test(base)) continue;
    const p = geometry.attributes.position;
    const points = [];
    for (let i = 0; i < p.count; i++) points.push(new THREE.Vector3(p.getX(i), p.getY(i), p.getZ(i)));
    bones.set(base, points);
  }
  return bones;
}

function centroid(points) {
  const c = new THREE.Vector3();
  for (const p of points) c.add(p);
  return c.divideScalar(points.length);
}

function bounds(points) {
  return new THREE.Box3().setFromPoints(points);
}

/** Least-squares sphere through points: solves |p|^2 = 2 c.p + k for centre c. */
export function fitSphere(points) {
  const m = Array.from({ length: 4 }, () => [0, 0, 0, 0]);
  const v = [0, 0, 0, 0];
  for (const p of points) {
    const row = [2 * p.x, 2 * p.y, 2 * p.z, 1];
    const rhs = p.lengthSq();
    for (let i = 0; i < 4; i++) {
      v[i] += row[i] * rhs;
      for (let j = 0; j < 4; j++) m[i][j] += row[i] * row[j];
    }
  }
  const [x, y, z, k] = solve4(m, v);
  const centre = new THREE.Vector3(x, y, z);
  return { centre, radius: Math.sqrt(k + centre.lengthSq()) };
}

function solve4(m, v) {
  const a = m.map((row, i) => [...row, v[i]]);
  for (let c = 0; c < 4; c++) {
    let pivot = c;
    for (let r = c + 1; r < 4; r++) if (Math.abs(a[r][c]) > Math.abs(a[pivot][c])) pivot = r;
    [a[c], a[pivot]] = [a[pivot], a[c]];
    for (let r = 0; r < 4; r++) {
      if (r === c) continue;
      const f = a[r][c] / a[c][c];
      for (let k = c; k < 5; k++) a[r][k] -= f * a[c][k];
    }
  }
  return a.map((row, i) => row[4] / row[i]);
}

/**
 * The ball of a long bone's head: the points near the top that lie toward the midline
 * (femur and humerus heads both point medially). Fitted twice, keeping points near the sphere.
 */
function headCentre(points, depth) {
  const top = bounds(points).max.y;
  const near = points.filter((p) => p.y > top - depth);
  // Right side: the midline is toward +x, so the head is the higher-x half of the top.
  const midX = (bounds(near).min.x + bounds(near).max.x) / 2;
  let ball = fitSphere(near.filter((p) => p.x > midX));
  const onBall = near.filter((p) => Math.abs(p.distanceTo(ball.centre) - ball.radius) < 0.35);
  if (onBall.length > 30) ball = fitSphere(onBall);
  return ball.centre;
}

/** Between the two condyles at the lower end of a long bone, raised by `lift`. */
function condyleCentre(points, depth, lift) {
  const low = bounds(points).min.y;
  const end = bounds(points.filter((p) => p.y < low + depth));
  const centre = end.getCenter(new THREE.Vector3());
  return centre.setY(low + lift);
}

/** The far end of a finger or toe bone along its own length (fingers point down, toes forward). */
function distalEnd(points, toward) {
  const c = centroid(points);
  let far = -Infinity;
  for (const p of points) far = Math.max(far, p.clone().sub(c).dot(toward));
  const end = points.filter((p) => p.clone().sub(c).dot(toward) > far - 0.4);
  return centroid(end);
}

function proximalEnd(points, toward) {
  return distalEnd(points, toward.clone().negate());
}

const FINGERS = ["first", "second", "third", "fourth", "fifth"];

/** Every joint centre the rig needs, in centimetres, bind pose (anatomical position). */
export function findJoints(bones) {
  const get = (name) => {
    const points = bones.get(name);
    if (!points) throw new Error(`missing bone ${name}`);
    return points;
  };
  const down = new THREE.Vector3(0, -1, 0);
  const forward = new THREE.Vector3(0, 0, 1);
  const hip = headCentre(get("femur"), 7);
  const knee = condyleCentre(get("femur"), 3.5, 2.2);
  const ankle = centroid(get("talus").filter((p) => p.y > bounds(get("talus")).max.y - 1.6));
  const toes = centroid(FINGERS.map((f) => distalEnd(get(`${f}_metatarsal_bone`), forward)));
  const shoulder = headCentre(get("humerus"), 6);
  const elbow = condyleCentre(get("humerus"), 2.5, 1.2);
  const radiusEnd = bounds(get("radius")).min.y;
  const wrist = centroid([...get("lunate_bone"), ...get("scaphoid_bone")]).setY(radiusEnd - 0.6);
  // The blade pivots where the clavicle meets the breastbone (its most medial end).
  const clavicle = get("clavicle");
  const blade = proximalEnd(clavicle, new THREE.Vector3(-1, 0, 0));
  const fingers = FINGERS.map((f) => {
    const knuckle = distalEnd(get(`${f}_metacarpal_bone`), down);
    const proximal = get(`proximal_phalanx_of_${f}_finger_of_hand`);
    const middle = f === "first" ? null : get(`middle_phalanx_of_${f}_finger_of_hand`);
    const distal = get(`distal_phalanx_of_${f}_finger_of_hand`);
    // Two bones per finger: knuckle to the middle joint, then the rest of the finger.
    const midJoint = distalEnd(proximal, down);
    const tip = distalEnd(distal, down);
    return { name: f, base: f === "first" ? proximalEnd(get("first_metacarpal_bone"), down) : knuckle, knuckle, midJoint, tip, middle: !!middle };
  });
  const vertebra = (name) => centroid(get(name));
  const spineBase = vertebra("vertebra_l5").lerp(centroid(get("sacrum")), 0.5);
  const chestBase = vertebra("vertebra_t12").lerp(vertebra("vertebra_l1"), 0.5);
  const neckBase = vertebra("vertebra_c7").lerp(vertebra("vertebra_t1"), 0.5);
  const headBase = centroid(get("atlas_c1"));
  const headTop = bounds(get("parietal_bone")).max.y;
  const soleY = bounds(get("calcaneus")).min.y;
  return { hip, knee, ankle, toes, shoulder, elbow, wrist, blade, fingers, spineBase, chestBase, neckBase, headBase, headTop, soleY };
}
