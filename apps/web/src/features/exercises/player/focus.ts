import * as THREE from "three";
import type { Figure } from "./figure";
import { frameAt, type Movement } from "./movement";
import { holdLock } from "./stage";

/** The part of the body that moves in one repetition, and the path the moving hands or
 * feet trace, so the camera can watch the movement rather than the whole body. */
export type MotionFocus = { center: THREE.Vector3; radius: number; paths: THREE.Vector3[][] };

const SAMPLES = 48;
// A point counts as moving when it travels this share of the furthest-moving point.
const MOVING_SHARE = 0.35;
const MIN_TRAVEL = 0.05; // metres: below this the body is holding a position
const MARGIN = 0.14; // metres around the moving points, for the limbs' own thickness
const HELD_RADIUS = 0.35;

type Tracked = { object: THREE.Object3D; isEnd: boolean };

function trackedPoints(figure: Figure): Tracked[] {
  const points: Tracked[] = [
    // Framed but not traced: a line through the head reads as noise, not movement.
    { object: figure.head, isEnd: false },
    { object: figure.chest, isEnd: false },
    { object: figure.root, isEnd: false },
  ];
  for (const side of [figure.sides.l, figure.sides.r]) {
    points.push(
      { object: side.grip, isEnd: true },
      { object: side.ball, isEnd: true },
      { object: side.elbow, isEnd: false },
      { object: side.knee, isEnd: false },
      { object: side.shoulder, isEnd: false },
      { object: side.hip, isEnd: false },
    );
  }
  return points;
}

/**
 * Plays one repetition out of sight and measures how far each joint travels. Leaves the
 * figure in the last sampled pose; the player sets the right pose on its next frame.
 * `mainMeshes` are framed too, so a held position (a plank) still shows the working muscle.
 */
export function motionFocus(
  figure: Figure,
  movement: Movement,
  lockTarget: THREE.Vector3 | null,
  mainMeshes: THREE.Mesh[],
): MotionFocus {
  const points = trackedPoints(figure);
  const tracks = points.map(() => [] as THREE.Vector3[]);
  const muscleBox = new THREE.Box3();
  for (let i = 0; i < SAMPLES; i++) {
    const frame = frameAt(movement, i / SAMPLES);
    figure.apply(frame);
    holdLock(figure, movement, lockTarget, frame.lift);
    points.forEach((point, p) =>
      tracks[p].push(point.object.getWorldPosition(new THREE.Vector3())),
    );
    for (const mesh of mainMeshes)
      muscleBox.expandByPoint(mesh.getWorldPosition(new THREE.Vector3()));
  }
  const travel = tracks.map((track) => new THREE.Box3().setFromPoints(track));
  const distance = travel.map((box) => box.getSize(new THREE.Vector3()).length());
  const furthest = Math.max(...distance);

  if (furthest < MIN_TRAVEL) {
    const center = muscleBox.isEmpty()
      ? tracks[1][0].clone()
      : muscleBox.getCenter(new THREE.Vector3());
    return { center, radius: HELD_RADIUS, paths: [] };
  }
  const box = muscleBox.clone();
  distance.forEach((d, p) => {
    if (d >= Math.max(MIN_TRAVEL, MOVING_SHARE * furthest)) box.union(travel[p]);
  });
  const sphere = box.getBoundingSphere(new THREE.Sphere());
  // Trace the hands or feet that move most: both hands in a curl, both feet in a jump.
  const ends = points.map((point, p) => (point.isEnd ? distance[p] : 0));
  const longestEnd = Math.max(...ends);
  const paths =
    longestEnd < MIN_TRAVEL ? [] : tracks.filter((_, p) => ends[p] >= 0.8 * longestEnd).slice(0, 2);
  return { center: sphere.center, radius: sphere.radius + MARGIN, paths };
}

/** How far back a camera with this vertical view and screen shape must be to fit a sphere. */
export function distanceToFit(radius: number, verticalFovDeg: number, aspect: number): number {
  const vertical = (verticalFovDeg * Math.PI) / 180;
  const horizontal = 2 * Math.atan(Math.tan(vertical / 2) * aspect);
  return radius / Math.sin(Math.min(vertical, horizontal) / 2);
}

/** A dashed loop along a traced path. */
export function pathLine(path: THREE.Vector3[], material: THREE.LineDashedMaterial): THREE.Line {
  const geometry = new THREE.BufferGeometry().setFromPoints([...path, path[0]]);
  const line = new THREE.Line(geometry, material);
  line.computeLineDistances();
  return line;
}
