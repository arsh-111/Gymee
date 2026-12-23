import * as THREE from "three";
import type { Figure } from "./figure";
import { frameAt, type Movement } from "./movement";

/** Scene pieces shared by the live player and still pictures. */

export function createStage() {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xe8edf3);
  scene.fog = new THREE.Fog(0xe8edf3, 6, 14);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a96a8, 1.4));
  const sun = new THREE.DirectionalLight(0xffffff, 2.2);
  sun.position.set(2.5, 5, 3.5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.camera.left = -2.5;
  sun.shadow.camera.right = 2.5;
  sun.shadow.camera.top = 2.5;
  sun.shadow.camera.bottom = -2.5;
  scene.add(sun);
  const rim = new THREE.DirectionalLight(0xbcd3ff, 0.8);
  rim.position.set(-3, 2.5, -3);
  scene.add(rim);
  const floorGeometry = new THREE.CircleGeometry(6, 48);
  const floorMaterial = new THREE.MeshStandardMaterial({ color: 0xd5dce5, roughness: 0.95 });
  const floor = new THREE.Mesh(floorGeometry, floorMaterial);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  return {
    scene,
    sun,
    dispose: () => {
      floorGeometry.dispose();
      floorMaterial.dispose();
    },
  };
}

export function paint(mesh: THREE.Mesh, colour: number) {
  (mesh.material as THREE.MeshStandardMaterial).color.setHex(colour);
}

export function centreOf(meshes: THREE.Mesh[]): THREE.Vector3 {
  const sum = new THREE.Vector3();
  for (const mesh of meshes) sum.add(mesh.getWorldPosition(new THREE.Vector3()));
  return meshes.length ? sum.divideScalar(meshes.length) : sum;
}

const world = (object: THREE.Object3D, local?: THREE.Vector3) =>
  local ? object.localToWorld(local.clone()) : object.getWorldPosition(new THREE.Vector3());

const PALM = new THREE.Vector3(0, -0.075, 0);
const KNEE_FRONT = new THREE.Vector3(0, 0, 0.055);
const SHOULDER_BLADES = new THREE.Vector3(0, 0.16, -0.12);

/** The point that must stay put (EXL-2: feet on the floor, hands on the bar). */
export function lockPoint(figure: Figure, lock: Movement["lock"]): THREE.Vector3 | null {
  const { l, r } = figure.sides;
  if (lock === "feet") return world(l.ball).add(world(r.ball)).multiplyScalar(0.5);
  if (lock === "l_foot") return world(l.ball);
  if (lock === "hands") return world(l.grip).add(world(r.grip)).multiplyScalar(0.5);
  return null;
}

/** The lowest of the points that rest on a surface. */
function lowestPoint(
  figure: Figure,
  points: NonNullable<Movement["floor"]>["points"] | "l_foot",
): THREE.Vector3 {
  const { l, r } = figure.sides;
  const candidates =
    points === "l_foot"
      ? [l.ball, l.heel, l.toe].map((p) => world(p))
      : points === "feet"
        ? [l.ball, l.heel, l.toe, r.ball, r.heel, r.toe].map((p) => world(p))
        : points === "knees"
          ? [world(l.knee, KNEE_FRONT), world(r.knee, KNEE_FRONT)]
          : points === "hands"
            ? [world(l.wrist, PALM), world(r.wrist, PALM)]
            : [world(figure.chest, SHOULDER_BLADES)];
  return candidates.reduce((low, p) => (p.y < low.y ? p : low));
}

/** Puts the first pose's locked points at the ground height and returns where they stay. */
export function placeAtStart(figure: Figure, movement: Movement): THREE.Vector3 | null {
  figure.apply(frameAt(movement, movement.keys[0].at));
  figure.root.updateMatrixWorld(true);
  if (movement.ground !== null && movement.lock !== "pelvis") {
    const grounded = movement.lock === "none" ? "feet" : movement.lock;
    movement.root.pos[1] += movement.ground - lowestPoint(figure, grounded).y;
    figure.apply(frameAt(movement, movement.keys[0].at));
    figure.root.updateMatrixWorld(true);
  }
  if (movement.floor) tipOntoSurface(figure, movement.floor, lockPoint(figure, movement.lock));
  return lockPoint(figure, movement.lock);
}

/**
 * Tips the whole body forward or back about `pivot` (the locked hands or feet) until the
 * resting points touch the surface. Solved exactly in the side view: the angle that moves
 * the lowest resting point onto the surface while the pivot stays where it is.
 */
function tipOntoSurface(
  figure: Figure,
  floor: NonNullable<Movement["floor"]>,
  pivot: THREE.Vector3 | null,
) {
  const centre = pivot ?? world(figure.root);
  // A few passes, because the lowest point can change (toes, then heels) as the body tips.
  for (let pass = 0; pass < 3; pass++) {
    const resting = lowestPoint(figure, floor.points);
    if (Math.abs(resting.y - floor.y) < 0.002) return;
    const dy = resting.y - centre.y;
    const dz = resting.z - centre.z;
    const radius = Math.hypot(dy, dz);
    const height = floor.y - centre.y;
    if (radius < 0.05 || Math.abs(height) > radius) return;
    // Turning by θ about X moves dy to dy·cosθ − dz·sinθ = radius·cos(θ + β).
    const beta = Math.atan2(dz, dy);
    const base = Math.acos(height / radius);
    const [a, b] = [base - beta, -base - beta].map(normaliseAngle);
    rotateAbout(figure.root, centre, Math.abs(a) < Math.abs(b) ? a : b);
  }
}

function normaliseAngle(angle: number): number {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

/** Turns the figure about the world X axis through `centre` (the side view). */
function rotateAbout(root: THREE.Object3D, centre: THREE.Vector3, angle: number) {
  const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), angle);
  root.position.sub(centre).applyQuaternion(turn).add(centre);
  root.quaternion.premultiply(turn);
  root.updateMatrixWorld(true);
}

/** Keeps the locked point in place, rests the body on its surface, then adds any lift. */
export function holdLock(
  figure: Figure,
  movement: Movement,
  target: THREE.Vector3 | null,
  lift: [number, number, number] = [0, 0, 0],
) {
  figure.root.updateMatrixWorld(true);
  if (target) {
    const now = lockPoint(figure, movement.lock);
    if (now) {
      figure.root.position.add(target.clone().sub(now));
      figure.root.updateMatrixWorld(true);
    }
  }
  if (movement.floor) tipOntoSurface(figure, movement.floor, target);
  if (lift[0] || lift[1] || lift[2]) {
    figure.root.position.add(new THREE.Vector3(...lift));
    figure.root.updateMatrixWorld(true);
  }
}

/** Where to look and how far back to stand to see the whole body through the movement,
 * for a camera with a 40 degree vertical view on a screen of this shape. */
export function framing(
  figure: Figure,
  movement: Movement,
  lockTarget: THREE.Vector3 | null,
  aspect: number,
) {
  const box = new THREE.Box3();
  for (const phase of [0, 0.25, 0.5, 0.75]) {
    const frame = frameAt(movement, phase);
    figure.apply(frame);
    holdLock(figure, movement, lockTarget, frame.lift);
    box.expandByObject(figure.root);
  }
  const center = box.getCenter(new THREE.Vector3());
  const radius = box.getSize(new THREE.Vector3()).length() / 2;
  const halfVertical = (20 * Math.PI) / 180;
  const halfHorizontal = Math.atan(Math.tan(halfVertical) * aspect);
  const distance = (radius / Math.sin(Math.min(halfVertical, halfHorizontal))) * 1.02;
  return { center, distance: Math.max(1.4, distance) };
}

/** Unit vector from the figure toward the camera, from the exercise's view angles. */
export function viewDirection([azimuth, elevation]: [number, number]): THREE.Vector3 {
  const a = (azimuth * Math.PI) / 180;
  const e = (elevation * Math.PI) / 180;
  return new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e));
}
