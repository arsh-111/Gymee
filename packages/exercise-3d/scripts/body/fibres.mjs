// Fibre layout for every muscle vertex, and the athletic build.
//
// u: distance across the fibres in centimetres. It is constant along a fibre, so the shader
//    draws strands at fixed steps of u (one strand every STRAND_CM).
// t: where the vertex lies along the muscle, 0 at one end and 1 at the other.
// tendon: 1 on tendon, 0 on muscle belly; pale and flat in the shader.
import * as THREE from "three";

export const STRAND_CM = 0.16;
// Strands are grouped into bundles of this many; wrapped coordinates use a multiple of it
// so the pattern meets itself without a seam.
const BUNDLE = 12;

const v = (x, y, z) => new THREE.Vector3(x, y, z);

function pointsOf(part) {
  const out = [];
  for (let i = 0; i < part.positions.length; i += 3) out.push(v(...part.positions.subarray(i, i + 3)));
  return out;
}

function centroid(points) {
  return points.reduce((c, p) => c.add(p), v(0, 0, 0)).divideScalar(points.length);
}

/** The long axis of a point cloud (largest principal direction), by power iteration. */
function longAxis(points, c) {
  const m = [0, 0, 0, 0, 0, 0, 0, 0, 0];
  for (const p of points) {
    const d = p.clone().sub(c).toArray();
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) m[i * 3 + j] += d[i] * d[j];
  }
  let a = v(0.1, 1, 0.1).normalize();
  for (let k = 0; k < 40; k++) {
    a = v(m[0] * a.x + m[1] * a.y + m[2] * a.z, m[3] * a.x + m[4] * a.y + m[5] * a.z, m[6] * a.x + m[7] * a.y + m[8] * a.z).normalize();
  }
  return a.y < 0 ? a.negate() : a;
}

/** Angle around an axis turned into a seamless distance: a whole number of bundles per turn. */
function wrapped(angle, radius) {
  const strands = Math.max(BUNDLE, Math.round((2 * Math.PI * radius) / STRAND_CM / BUNDLE) * BUNDLE);
  return (angle / (2 * Math.PI)) * strands * STRAND_CM;
}

/** Along a limb: fibres run down the muscle's own long axis. `slant` tilts them (cm per cm). */
function limbLayout(points, { slant = 0, pennate = false } = {}) {
  const c = centroid(points);
  const axis = longAxis(points, c);
  const ref = Math.abs(axis.z) < 0.9 ? v(0, 0, 1) : v(1, 0, 0);
  const x = ref.clone().sub(axis.clone().multiplyScalar(ref.dot(axis))).normalize();
  const y = axis.clone().cross(x);
  const rel = points.map((p) => p.clone().sub(c));
  const along = rel.map((d) => d.dot(axis));
  const radius = rel.reduce((s, d, i) => s + d.clone().addScaledVector(axis, -along[i]).length(), 0) / rel.length;
  const [lo, hi] = [Math.min(...along), Math.max(...along)];
  return rel.map((d, i) => {
    const angle = Math.atan2(d.dot(y), d.dot(x));
    // Feathered muscles (rectus femoris) have fibres meeting at a central line, like a V.
    const across = pennate ? Math.abs(angle) * radius + 0.5 * along[i] : wrapped(angle, radius) + slant * along[i];
    return { u: across, t: (along[i] - lo) / (hi - lo || 1) };
  });
}

/** Fanning to one point (chest and lats to the upper arm): fibres are rays from `apex`. */
function fanLayout(points, apex) {
  const c = centroid(points);
  const toward = c.clone().sub(apex).normalize();
  // Measure angles in the plane the fan spreads in, around its mean ray.
  const normal = points
    .reduce((s, p) => s.add(p.clone().sub(apex).cross(toward)), v(0, 0, 0))
    .normalize();
  const side = normal.clone().cross(toward).normalize();
  const dist = points.map((p) => p.distanceTo(apex));
  const reach = Math.max(...dist);
  const mean = dist.reduce((s, d) => s + d, 0) / dist.length;
  return points.map((p, i) => {
    const d = p.clone().sub(apex);
    const angle = Math.atan2(d.dot(side), d.dot(toward));
    return { u: angle * mean, t: 1 - dist[i] / reach };
  });
}

/** Straight fibres in one direction across a fairly flat sheet (rhomboids, glutes, erectors). */
function sheetLayout(points, direction) {
  const c = centroid(points);
  const along = points.map((p) => p.clone().sub(c).dot(direction));
  // Across: around the body's vertical axis for sheets that wrap the trunk.
  const outward = v(c.x, 0, c.z).normalize();
  const across = direction.clone().cross(outward.lengthSq() ? outward : v(0, 0, 1)).normalize();
  const [lo, hi] = [Math.min(...along), Math.max(...along)];
  return points.map((p, i) => ({ u: p.clone().sub(c).dot(across), t: (along[i] - lo) / (hi - lo || 1) }));
}

/** Around the trunk at an angle (obliques "hands in pockets", intercostals the other way). */
function trunkWrapLayout(points, slope) {
  const ys = points.map((p) => p.y);
  const [lo, hi] = [Math.min(...ys), Math.max(...ys)];
  return points.map((p) => {
    const arc = Math.atan2(p.x, p.z) * 15; // 15 cm: the trunk's rough radius at the waist
    return { u: (arc + slope * p.y) / Math.SQRT2, t: (p.y - lo) / (hi - lo || 1) };
  });
}

/** Chooses the fibre pattern for a part from its name and group (the brief's anatomy). */
export function fibreLayout(part, joints) {
  const points = pointsOf(part);
  const { shoulder, elbow, hip } = joints;
  const name = part.name;
  if (/trapezius/.test(name)) return fanLayout(points, shoulder.clone().add(v(1.5, 3, -2.5)));
  if (/^(rectus_femoris)/.test(name)) return limbLayout(points, { pennate: true });
  if (/^vastus_lateralis/.test(name)) return limbLayout(points, { slant: 0.35 });
  if (/^vastus_medialis/.test(name)) return limbLayout(points, { slant: -0.5 });
  if (/^gluteus_medius/.test(name)) return fanLayout(points, hip.clone().add(v(-7.5, -1, -1)));
  switch (part.group) {
    case "chest":
      return fanLayout(points, shoulder.clone().add(v(1, -7, 2.5)));
    case "lats":
      return fanLayout(points, shoulder.clone().add(v(1.5, -7, 1)));
    case "frontdelts":
    case "delts":
    case "reardelts":
      return fanLayout(points, shoulder.clone().lerp(elbow, 0.42).add(v(-1.5, 0, 0)));
    case "cuff":
      return fanLayout(points, shoulder.clone().add(v(-1, 1, 0)));
    case "serratus":
      return fanLayout(points, v(-8, 125, -9));
    case "upperback":
      return sheetLayout(points, v(-1, -1, 0).normalize());
    case "glutes":
      return sheetLayout(points, v(-0.75, -0.66, 0).normalize());
    case "abs":
    case "lowback":
      return sheetLayout(points, v(0, 1, 0));
    case "obliques":
      return trunkWrapLayout(points, 1);
    case "other":
      return trunkWrapLayout(points, -1);
    default:
      return limbLayout(points);
  }
}

function smoothstep(a, b, x) {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

/** Fan-shaped groups: t runs from their wide origin (0) to the tendon at the apex (1). */
const FANS = new Set(["chest", "lats", "frontdelts", "delts", "reardelts", "cuff", "serratus"]);

/** Tendon amount from position along the muscle; whole parts that are tendon stay pale. */
export function tendonAmount(part, t) {
  if (/^(calcaneal_tendon|linea_alba)$/.test(part.name)) return 1;
  // The iliotibial band is a sheet of sinew over muscle: pale, but not white like a tendon.
  if (part.name === "iliotibial_tract") return 0.5;
  // A fan's wide origin on the ribs or spine is almost all muscle; its apex is tendon.
  const isFan = FANS.has(part.group) || /trapezius|gluteus_medius/.test(part.name);
  // Forearm muscles end in long tendons at the wrist (the low end, t near 0).
  const low = isFan ? 0.03 : part.group === "forearms" ? 0.32 : 0.11;
  const high = isFan ? 0.12 : 0.11;
  return Math.max(1 - smoothstep(0, low, t), 1 - smoothstep(0, high, 1 - t));
}

/** How far the belly of each group is pushed out, in cm (the brief's athletic build). */
const BULK_CM = {
  chest: 1.5,
  delts: 1.25,
  frontdelts: 1.25,
  reardelts: 1.2,
  quads: 1.25,
  triceps: 1.25,
  biceps: 1.1,
  lats: 1.0,
  glutes: 1.0,
  traps: 0.8,
  hams: 0.9,
  calves: 0.9,
  forearms: 0.85,
  obliques: 0.55,
  upperback: 0.6,
  lowback: 0.6,
  adductors: 0.7,
  abductors: 0.6,
  cuff: 0.5,
  abs: 0.4,
  neck: 0.4,
  shin: 0.35,
  serratus: 0.4,
  hipflexors: 0.4,
  other: 0,
};

/** Pushes the belly out along the normals: most in the middle, none at the tendons. */
export function addBulk(part, normals, fibre) {
  const amount = BULK_CM[part.group] ?? 0;
  if (!amount) return;
  for (let i = 0; i < fibre.length; i++) {
    const { t, tendon } = fibre[i];
    const push = amount * Math.pow(Math.sin(Math.PI * t), 0.8) * (1 - tendon);
    for (let k = 0; k < 3; k++) part.positions[i * 3 + k] += normals[i * 3 + k] * push;
  }
}
