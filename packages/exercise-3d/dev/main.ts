// Development page for checking the body by eye and taking screenshots.
//   ?view=front|side|back|chest|back-close|arms|thighs|face|hand   the body standing still
//   window.__set(slug, phase, zoom)                                 an exercise from the library
// The library comes from `make figures` (apps/web/public/dev-library.json).
import * as THREE from "three";
import { createBody } from "../src/body/body";
import { BODY_HEADER_URL } from "../src/body/asset";
import { fetchBody } from "../src/body/load";
import { CAMERA_FOV, closeDirection, closeUpFraming, fadeBlockers, viewDirection, wholeBodyFraming } from "../src/camera/views";
import type { Movement } from "../src/movement/movement";
import { perform, type Performance } from "../src/player/perform";
import { addLighting, prepareRenderer } from "../src/stage/lighting";

const VIEWS: Record<string, { target: [number, number, number]; from: [number, number, number] }> = {
  front: { target: [0, 0.95, 0], from: [0, 1.05, 3.6] },
  side: { target: [0, 0.95, 0], from: [-3.6, 1.05, 0] },
  back: { target: [0, 0.95, 0], from: [0, 1.05, -3.6] },
  chest: { target: [0, 1.38, 0.05], from: [0.25, 1.45, 0.95] },
  "back-close": { target: [0, 1.3, -0.05], from: [-0.2, 1.4, -1.1] },
  arms: { target: [-0.24, 1.2, 0], from: [-0.85, 1.25, 0.75] },
  thighs: { target: [0, 0.62, 0.02], from: [0.35, 0.7, 1.15] },
  face: { target: [0, 1.62, 0.05], from: [0.12, 1.64, 0.6] },
  hand: { target: [-0.28, 0.86, 0.02], from: [-0.75, 0.95, 0.45] },
};

type LibraryEntry = {
  slug: string;
  content: { muscles_main: string[]; muscles_helper: string[]; movement: Movement };
};

const params = new URLSearchParams(location.search);
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(2, devicePixelRatio));
renderer.setSize(innerWidth, innerHeight);
prepareRenderer(renderer);
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const lighting = addLighting(scene, renderer);
const camera = new THREE.PerspectiveCamera(CAMERA_FOV, innerWidth / innerHeight, 0.05, 30);
const body = createBody(await fetchBody(BODY_HEADER_URL));
scene.add(body.object);

function standStill(viewName: string): void {
  const view = VIEWS[viewName] ?? VIEWS.front;
  body.rig.apply({ joints: {}, root: { pos: [0, 0, 0], rot: [0, 0, 0] } });
  body.rig.root.updateMatrixWorld(true);
  const sole = Math.min(...(["l", "r"] as const).map((s) => body.rig.sides[s].heel.getWorldPosition(new THREE.Vector3()).y));
  body.rig.root.position.y -= sole;
  body.update();
  camera.position.set(...view.from);
  camera.lookAt(...view.target);
  lighting.follow(camera, new THREE.Vector3(...view.target).setY(0.95));
  renderer.render(scene, camera);
}

let library: LibraryEntry[] | null = null;
let current: { slug: string; performance: Performance; movement: Movement } | null = null;

async function showExercise(slug: string, phase: number, zoom: number, angle?: [number, number]): Promise<void> {
  library ??= (await (await fetch("/dev-library.json")).json()) as LibraryEntry[];
  const entry = library.find((e) => e.slug === slug);
  if (!entry) throw new Error(`no exercise ${slug}`);
  if (current?.slug !== slug) {
    if (current) {
      scene.remove(current.performance.equipment.group);
      current.performance.dispose();
    }
    const movement = entry.content.movement;
    const performance = perform(body, movement, { main: entry.content.muscles_main, helpers: entry.content.muscles_helper });
    scene.add(performance.equipment.group);
    current = { slug, performance, movement };
  }
  const { performance, movement } = current;
  const aspect = innerWidth / innerHeight;
  const whole = wholeBodyFraming(body, performance, aspect);
  performance.pose(phase);
  let target: THREE.Vector3;
  let distance: number;
  let direction: THREE.Vector3;
  if (zoom) {
    direction = viewDirection(angle ?? closeDirection(movement, performance.mainGroups));
    ({ target, distance } = closeUpFraming(body, performance.mainGroups, direction, aspect));
  } else {
    target = whole.centre;
    distance = whole.distance;
    direction = viewDirection(angle ?? movement.view);
  }
  camera.position.copy(target).addScaledVector(direction, distance);
  camera.lookAt(target);
  fadeBlockers(performance.equipment.plates, camera.position, target, zoom === 1);
  lighting.follow(camera, target);
  renderer.render(scene, camera);
}

const hooks = window as unknown as { __ready: boolean; __set: typeof showExercise };
hooks.__set = showExercise;
(window as unknown as { __body: typeof body }).__body = body;
if (params.get("view")) standStill(params.get("view")!);
hooks.__ready = true;
