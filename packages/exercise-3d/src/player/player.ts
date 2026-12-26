import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { createBody, type Body } from "../body/body";
import type { MuscleGroup } from "../body/format";
import type { BodySource } from "../body/load";
import { CAMERA_FOV, closeDirection, closeUpFraming, fadeBlockers, viewDirection, wholeBodyFraming } from "../camera/views";
import type { Movement } from "../movement/movement";
import { breathAt, loopSeconds, phaseAt, rhythmOf, SWITCH_SECONDS } from "../movement/timing";
import { addLighting, prepareRenderer } from "../stage/lighting";
import { perform } from "./perform";
import { watchPoint, type WatchPart } from "./watch-point";

/**
 * The live 3D view of one exercise, with no React (the brief: the package stays framework
 * free; the web app wraps it in one thin component). It draws into `container`, runs until
 * `dispose`, stops drawing while the page is hidden or the view is scrolled away, and frees
 * its graphics memory on close.
 */

export type PlayerExercise = {
  movement: Movement;
  main: string[];
  helpers: string[];
  watchPart: WatchPart;
};

export type ScreenPoint = { x: number; y: number; isVisible: boolean };

/** What the page needs every frame to draw labels and controls over the picture. */
export type PlayerFrame = {
  /** 0..1 through one repetition (or one camera stint for holds), for the slider. */
  progress: number;
  /** 1 squeezed, 0 stretched. Holds report their steady effort. */
  squeeze: number;
  isPlaying: boolean;
  isClose: boolean;
  main: ScreenPoint;
  watch: ScreenPoint;
};

export type PlayerOptions = {
  isPaused?: boolean;
  onFrame?: (frame: PlayerFrame) => void;
  /** The person took the camera (dragged, zoomed or tapped), so automatic views stopped. */
  onCameraTaken?: () => void;
};

export type Player = {
  play: () => void;
  pause: () => void;
  setSpeed: (speed: number) => void;
  /** Jumps to a point of the repetition (0..1) and pauses there. */
  seek: (progress: number) => void;
  /** Moves the camera nearer (factor < 1) or farther (> 1); stops the automatic views. */
  zoom: (factor: number) => void;
  setAutoCamera: (isOn: boolean) => void;
  dispose: () => void;
};

// Camera moves ease towards their goal at this rate per second.
const EASE_PER_SECOND = 3;
// Slow phone: this many frames over 45 ms drop the picture to lower quality once (B10).
const SLOW_FRAME_S = 0.045;
const SLOW_FRAMES_ALLOWED = 45;
// A press that moves less than this many pixels is a tap, not a drag.
const TAP_PX = 6;
// A tap picks a muscle with a sampled point this close to the finger, in pixels.
const PICK_PX = 24;
const PICK_SAMPLES = 300;

/** The muscle group under a tap at (x, y) in the picture, or null. */
function pickMuscle(body: Body, camera: THREE.Camera, x: number, y: number, width: number, height: number): MuscleGroup | null {
  const point = new THREE.Vector3();
  let best: { group: MuscleGroup; depth: number } | null = null;
  for (const [group, { mesh }] of body.muscles) {
    if (group === "other") continue;
    const total = mesh.geometry.attributes.position.count;
    const step = Math.max(1, Math.floor(total / PICK_SAMPLES));
    for (let i = 0; i < total; i += step) {
      mesh.getVertexPosition(i, point);
      point.applyMatrix4(mesh.matrixWorld).project(camera);
      const px = ((point.x + 1) / 2) * width;
      const py = ((1 - point.y) / 2) * height;
      if (point.z < 1 && Math.hypot(px - x, py - y) < PICK_PX && (!best || point.z < best.depth)) {
        best = { group: group as MuscleGroup, depth: point.z };
      }
    }
  }
  return best?.group ?? null;
}

export function createPlayer(
  container: HTMLElement,
  source: BodySource,
  exercise: PlayerExercise,
  options: PlayerOptions = {},
): Player {
  const { movement } = exercise;
  const size = () => ({ width: Math.max(1, container.clientWidth), height: Math.max(1, container.clientHeight) });
  const aspect = () => size().width / size().height;

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
  renderer.setSize(size().width, size().height);
  prepareRenderer(renderer);
  container.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const lighting = addLighting(scene, renderer);
  const body: Body = createBody(source);
  scene.add(body.object);
  const performance = perform(body, movement, { main: exercise.main, helpers: exercise.helpers });
  scene.add(performance.equipment.group);

  const camera = new THREE.PerspectiveCamera(CAMERA_FOV, aspect(), 0.05, 30);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.enablePan = false;
  controls.minDistance = 0.45;
  controls.maxDistance = 8;

  const rhythm = rhythmOf(movement);
  const loop = loopSeconds(movement);
  const stint = rhythm === "rep" ? loop : SWITCH_SECONDS;
  const whole = wholeBodyFraming(body, performance, aspect());
  const wholeDirection = viewDirection(movement.view);
  const closeDirectionVector = viewDirection(closeDirection(movement, performance.mainGroups));
  // The close-up is framed once, on the squeezed pose, so the camera does not chase the
  // muscle as it moves.
  performance.pose(movement.squeeze_at ?? movement.keys[0].at);
  const close = closeUpFraming(body, performance.mainGroups, closeDirectionVector, aspect());
  camera.position.copy(whole.centre).addScaledVector(wholeDirection, whole.distance);
  controls.target.copy(whole.centre);

  const state = {
    seconds: 0,
    speed: 1,
    isPlaying: !options.isPaused,
    isAuto: true,
    isOnScreen: true,
    isPageVisible: document.visibilityState === "visible",
    // A one-off camera goal (a tapped muscle); automatic views set theirs every frame.
    goal: null as { target: THREE.Vector3; position: THREE.Vector3 } | null,
    isClose: false,
  };

  function takeCamera(): void {
    if (state.isAuto) {
      state.isAuto = false;
      options.onCameraTaken?.();
    }
  }
  controls.addEventListener("start", () => {
    state.goal = null;
    takeCamera();
  });

  // Tap a muscle to zoom to it (the brief). Exact raycasting would pose all 49,000
  // vertices on the processor and freeze a phone, so a few hundred posed points per muscle
  // are enough: the nearest point under the finger, closest to the camera, wins.
  let pressedAt: { x: number; y: number } | null = null;
  const onPointerDown = (event: PointerEvent) => (pressedAt = { x: event.clientX, y: event.clientY });
  const onPointerUp = (event: PointerEvent) => {
    if (!pressedAt || Math.hypot(event.clientX - pressedAt.x, event.clientY - pressedAt.y) > TAP_PX) return;
    pressedAt = null;
    const rect = renderer.domElement.getBoundingClientRect();
    const group = pickMuscle(body, camera, event.clientX - rect.left, event.clientY - rect.top, rect.width, rect.height);
    if (!group) return;
    const direction = camera.position.clone().sub(controls.target).normalize();
    const framing = closeUpFraming(body, [group], direction, aspect());
    state.goal = { target: framing.target, position: framing.target.clone().addScaledVector(direction, framing.distance) };
    takeCamera();
  };
  renderer.domElement.addEventListener("pointerdown", onPointerDown);
  renderer.domElement.addEventListener("pointerup", onPointerUp);

  const project = (point: THREE.Vector3): ScreenPoint => {
    const p = point.clone().project(camera);
    const { width, height } = size();
    return { x: ((p.x + 1) / 2) * width, y: ((1 - p.y) / 2) * height, isVisible: p.z < 1 && Math.abs(p.x) <= 1 && Math.abs(p.y) <= 1 };
  };

  const timer = new THREE.Timer();
  let frameId = 0;
  let slowFrames = 0;
  let isLowQuality = false;
  let frameCount = 0;
  let mainAnchor = close.target.clone();

  function draw(): void {
    timer.update();
    const delta = Math.min(timer.getDelta(), 0.1);
    if (state.isPlaying) state.seconds += delta * state.speed;
    const phase = phaseAt(movement, state.seconds);
    performance.pose(phase, rhythm === "hold" ? breathAt(state.seconds) : 0);

    const blend = 1 - Math.exp(-EASE_PER_SECOND * delta);
    if (state.isAuto) {
      state.isClose = Math.floor(state.seconds / stint) % 2 === 1;
      const target = state.isClose ? close.target : whole.centre;
      const direction = state.isClose ? closeDirectionVector : wholeDirection;
      const distance = state.isClose ? close.distance : whole.distance;
      state.goal = { target, position: target.clone().addScaledVector(direction, distance) };
    }
    if (state.goal) {
      controls.target.lerp(state.goal.target, blend);
      camera.position.lerp(state.goal.position, blend);
    }
    controls.update();
    const isNear = camera.position.distanceTo(controls.target) < whole.distance * 0.7;
    fadeBlockers(performance.equipment.plates, camera.position, controls.target, isNear);
    lighting.follow(camera, controls.target);
    renderer.render(scene, camera);

    // The label's point moves with the muscle; measuring it costs a few hundred vertices.
    if (frameCount++ % 4 === 0) {
      const toEye = camera.position.clone().sub(controls.target).normalize();
      mainAnchor = closeUpFraming(body, performance.mainGroups, toEye, aspect()).target;
    }
    options.onFrame?.({
      progress: (((state.seconds % stint) + stint) % stint) / stint,
      squeeze: rhythm === "hold" ? 1 : performance.squeezeAt(phase),
      isPlaying: state.isPlaying,
      isClose: isNear,
      main: project(mainAnchor),
      watch: project(watchPoint(body, exercise.watchPart, camera.position)),
    });

    if (!isLowQuality && state.isPlaying && delta > SLOW_FRAME_S) slowFrames += 1;
    if (!isLowQuality && slowFrames > SLOW_FRAMES_ALLOWED) {
      isLowQuality = true;
      renderer.setPixelRatio(1);
      lighting.setQuality("low");
      renderer.setSize(size().width, size().height);
    }
  }

  function loopFrame(): void {
    frameId = requestAnimationFrame(loopFrame);
    draw();
  }
  function updateRunning(): void {
    const shouldRun = state.isOnScreen && state.isPageVisible;
    if (shouldRun && !frameId) {
      timer.update(); // no jump after a pause
      loopFrame();
    } else if (!shouldRun && frameId) {
      cancelAnimationFrame(frameId);
      frameId = 0;
    }
  }

  const onVisibility = () => {
    state.isPageVisible = document.visibilityState === "visible";
    updateRunning();
  };
  document.addEventListener("visibilitychange", onVisibility);
  const onScreen = new IntersectionObserver(([entry]) => {
    state.isOnScreen = entry.isIntersecting;
    updateRunning();
  });
  onScreen.observe(container);
  const resize = new ResizeObserver(() => {
    renderer.setSize(size().width, size().height);
    camera.aspect = aspect();
    camera.updateProjectionMatrix();
  });
  resize.observe(container);
  updateRunning();

  return {
    play: () => (state.isPlaying = true),
    pause: () => (state.isPlaying = false),
    setSpeed: (speed) => (state.speed = speed),
    seek: (progress) => {
      state.isPlaying = false;
      // Keep the camera stint (whole body or close-up) the person is watching.
      state.seconds = Math.floor(state.seconds / stint) * stint + progress * stint;
    },
    zoom: (factor) => {
      state.goal = null;
      takeCamera();
      camera.position.sub(controls.target).multiplyScalar(factor).add(controls.target);
    },
    setAutoCamera: (isOn) => {
      state.isAuto = isOn;
      if (!isOn) state.goal = null;
    },
    dispose: () => {
      cancelAnimationFrame(frameId);
      frameId = 0;
      document.removeEventListener("visibilitychange", onVisibility);
      onScreen.disconnect();
      resize.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onPointerDown);
      renderer.domElement.removeEventListener("pointerup", onPointerUp);
      controls.dispose();
      timer.dispose();
      performance.dispose();
      body.dispose();
      lighting.dispose();
      renderer.dispose();
      // Hand the graphics context back now, not when the garbage collector gets to it, so
      // opening and closing the player many times never runs out of contexts.
      renderer.forceContextLoss();
      renderer.domElement.remove();
    },
  };
}
