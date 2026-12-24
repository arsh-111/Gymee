import * as THREE from "three";
import type { Body } from "../body/body";
import type { MuscleGroup } from "../body/format";
import type { Movement } from "../movement/movement";
import type { Performance } from "../player/perform";

/**
 * Where the camera looks (the owner's brief): the whole body through the repetition, or a
 * close-up of the working muscle from an angle where it is clearly seen.
 */

const VERTICAL_FOV = 34;

/** Unit vector from the body toward the camera: degrees around (0 = front) and above. */
export function viewDirection([azimuth, elevation]: [number, number]): THREE.Vector3 {
  const a = (azimuth * Math.PI) / 180;
  const e = (elevation * Math.PI) / 180;
  return new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e));
}

/** Muscles best seen from behind: back, glute and hamstring work. */
const SEEN_FROM_BEHIND = new Set<MuscleGroup>(["lats", "upperback", "lowback", "traps", "glutes", "hams", "reardelts", "calves", "triceps"]);

/** The close-up's direction: the exercise's own choice, or behind for back-side muscles. */
export function closeDirection(movement: Movement, main: MuscleGroup[]): [number, number] {
  if (movement.close_view) return movement.close_view;
  const [azimuth, elevation] = movement.view;
  if (main.some((g) => SEEN_FROM_BEHIND.has(g))) return [180 + (azimuth > 0 ? 25 : -25), Math.max(8, elevation)];
  return [azimuth, Math.max(6, elevation)];
}

/** Distance at which a sphere of `radius` fills the view, for this screen shape. */
export function distanceToFit(radius: number, aspect: number): number {
  const half = (VERTICAL_FOV / 2) * (Math.PI / 180);
  const halfWide = Math.atan(Math.tan(half) * aspect);
  return radius / Math.sin(Math.min(half, halfWide));
}

export const CAMERA_FOV = VERTICAL_FOV;

/** Points that bound the body: head, hands, elbows, shoulders, hips, knees and feet. */
function bodyPoints(body: Body): THREE.Vector3[] {
  const { rig } = body;
  const at = (o: THREE.Object3D, local?: THREE.Vector3) =>
    local ? o.localToWorld(local.clone()) : o.getWorldPosition(new THREE.Vector3());
  const points = [at(rig.head, new THREE.Vector3(0, 0.2, 0)), at(rig.chest), at(rig.root)];
  for (const s of [rig.sides.l, rig.sides.r]) {
    points.push(at(s.shoulder), at(s.elbow), at(s.grip), at(s.hip), at(s.knee), at(s.ball), at(s.heel), at(s.toe));
  }
  return points;
}

/** The whole body and its equipment through the loop: centre and distance for the camera. */
export function wholeBodyFraming(body: Body, performance: Performance, aspect: number) {
  const box = new THREE.Box3();
  for (const phase of [0, 0.25, 0.5, 0.75]) {
    performance.pose(phase);
    for (const p of bodyPoints(body)) box.expandByPoint(p);
  }
  // Fixed equipment counts too, but never a whole floor-length mat or bench past the body.
  const centre = box.getCenter(new THREE.Vector3());
  const radius = box.getSize(new THREE.Vector3()).length() / 2 + 0.12;
  return { centre, distance: Math.max(1.6, distanceToFit(radius, aspect) * 1.02) };
}

/** Sampled world points of the working muscles as posed now, split by body side. */
function musclePoints(body: Body, groups: MuscleGroup[]): Record<"l" | "r", THREE.Vector3[]> {
  const sides = { l: [] as THREE.Vector3[], r: [] as THREE.Vector3[] };
  const point = new THREE.Vector3();
  const local = new THREE.Vector3();
  for (const group of groups) {
    const entry = body.muscles.get(group);
    if (!entry) continue;
    const { mesh } = entry;
    const total = mesh.geometry.attributes.position.count;
    const step = Math.max(1, Math.floor(total / 400));
    for (let i = 0; i < total; i += step) {
      mesh.getVertexPosition(i, point);
      const world = point.applyMatrix4(mesh.matrixWorld).clone();
      // The body's left is +X in its own frame.
      sides[body.rig.root.worldToLocal(local.copy(world)).x >= 0 ? "l" : "r"].push(world);
    }
  }
  return sides;
}

function centreOf(points: THREE.Vector3[]): THREE.Vector3 {
  return points.reduce((sum, p) => sum.add(p), new THREE.Vector3()).divideScalar(Math.max(1, points.length));
}

/**
 * The close-up on the working muscles: where to look and from how far. Muscles on both
 * sides that sit far apart (shoulders, arms, legs) are seen on the side nearer the camera;
 * centring between them would put the head or the pelvis in the middle of the picture.
 */
export function closeUpFraming(body: Body, groups: MuscleGroup[], direction: THREE.Vector3, aspect: number) {
  const { l, r } = musclePoints(body, groups);
  let points = [...l, ...r];
  if (l.length && r.length) {
    const left = centreOf(l);
    const right = centreOf(r);
    if (left.distanceTo(right) > 0.28) points = left.dot(direction) > right.dot(direction) ? l : r;
  }
  if (!points.length) return { target: body.rig.chest.getWorldPosition(new THREE.Vector3()), distance: 1 };
  const target = centreOf(points);
  const far = points.reduce((most, p) => Math.max(most, p.distanceTo(target)), 0);
  const radius = THREE.MathUtils.clamp(far * 0.85, 0.22, 0.6);
  return { target, distance: Math.max(0.75, distanceToFit(radius, aspect) * 1.15) };
}

/**
 * Fades weight plates that stand between the camera and what it looks at (the brief: fade
 * plates that block the close-up). Each bar side has its own plate material.
 */
export function fadeBlockers(plates: THREE.Mesh[], eye: THREE.Vector3, target: THREE.Vector3, isClose: boolean): void {
  const centre = new THREE.Vector3();
  const toTarget = target.clone().sub(eye);
  const range = toTarget.length();
  toTarget.normalize();
  const faded = new Set<THREE.Material>();
  if (isClose) {
    for (const plate of plates) {
      plate.getWorldPosition(centre);
      const toPlate = centre.sub(eye);
      const distance = toPlate.length();
      const radius = (plate.geometry as THREE.CylinderGeometry).parameters.radiusTop;
      // In the picture (within the view's half-height, widened by the weight's own size)
      // and in front of the muscle: it hides part of the close-up.
      const angle = toPlate.normalize().angleTo(toTarget);
      const inView = angle < (VERTICAL_FOV / 2) * (Math.PI / 180) + Math.atan(radius / Math.max(0.1, distance));
      if (inView && distance < range) faded.add(plate.material as THREE.Material);
    }
  }
  for (const plate of plates) {
    const material = plate.material as THREE.MeshStandardMaterial;
    const fade = faded.has(material);
    material.transparent = fade;
    material.opacity = fade ? 0.16 : 1;
    material.depthWrite = !fade;
  }
}
