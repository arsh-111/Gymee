"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { buildFigure, COLOURS, type Figure, type MuscleId, type WatchPart } from "./figure";
import { distanceToFit, motionFocus, pathLine } from "./focus";
import { frameAt, mixColour, squeezeAmount, type Movement } from "./movement";
import { flex, glow } from "./muscle-look";
import { anchorsOf, buildProps } from "./props";
import {
  centreOf,
  createStage,
  framing,
  holdLock,
  paint,
  placeAtStart,
  viewDirection,
} from "./stage";
import styles from "./player.module.css";

export type PlayerProps = {
  movement: Movement;
  mainMuscles: MuscleId[];
  helperMuscles: MuscleId[];
  watchPart: WatchPart;
  watchText: string;
  mainLabel: string;
};

const SPEEDS = [1, 0.5, 0.25] as const;
// Auto zoom (EXL-10): two repetitions watch the moving part of the body, the third shows
// the whole body for context.
const FOCUS_REPS = 2;
const MIN_FOCUS_DISTANCE = 0.8;
const PATH_COLOUR = 0x0d9488;
const SMOOTHING = 3; // per second
const LABEL_GAP = 12; // px between a label and its point

export function isWebGLAvailable(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

type Live = {
  isPlaying: boolean;
  speed: number;
  phase: number;
  isAutoZoom: boolean;
  zoomBy: number;
};

/**
 * EXL-2 to EXL-5, EXL-10, EXL-11: the figure performs the exercise. Play, pause, slow
 * down, scrub through one repetition, zoom and turn it. Starts paused for people who
 * prefer less motion, frees graphics memory on close and lowers quality on slow phones
 * (B10). Without 3D the page's written steps stand alone (EXL-12).
 */
export default function ExercisePlayer(props: PlayerProps) {
  const holder = useRef<HTMLDivElement>(null);
  const mainTag = useRef<HTMLSpanElement>(null);
  // B10: start paused for people who prefer less motion.
  const [startsStill] = useState(prefersReducedMotion);
  const live = useRef<Live>({
    isPlaying: !startsStill,
    speed: 1,
    phase: 0,
    isAutoZoom: true,
    zoomBy: 1,
  });
  const [isPlaying, setIsPlaying] = useState(!startsStill);
  const [speed, setSpeed] = useState<number>(1);
  const [phase, setPhase] = useState(0);
  const [isAutoZoom, setIsAutoZoom] = useState(true);
  const [isSupported] = useState(isWebGLAvailable);
  // A copy as text: the scene is rebuilt only when the exercise really changes, and the
  // scene may adjust its own copy (placing the feet on the floor).
  const spec = useMemo(() => JSON.stringify(props), [props]);

  useEffect(() => {
    const container = holder.current;
    if (!container || !isSupported) return;
    // Controls talk to the running scene through `live`.
    return startScene(container, JSON.parse(spec) as PlayerProps, live, {
      mainTag: mainTag.current,
      onPhase: setPhase,
      onAutoZoomOff: () => setIsAutoZoom(false),
    });
  }, [spec, isSupported]);

  if (!isSupported) {
    return <p className={styles.unsupported}>{t("exercise.no_3d")}</p>;
  }

  function togglePlay() {
    live.current.isPlaying = !live.current.isPlaying;
    setIsPlaying(live.current.isPlaying);
  }

  function changeSpeed(next: number) {
    live.current.speed = next;
    setSpeed(next);
  }

  function scrub(value: number) {
    live.current.isPlaying = false;
    live.current.phase = value;
    setIsPlaying(false);
    setPhase(value);
  }

  function toggleAutoZoom() {
    live.current.isAutoZoom = !live.current.isAutoZoom;
    setIsAutoZoom(live.current.isAutoZoom);
  }

  function zoom(factor: number) {
    live.current.isAutoZoom = false;
    live.current.zoomBy *= factor;
    setIsAutoZoom(false);
  }

  return (
    <div className={styles.player}>
      <div ref={holder} className={styles.stage} role="img" aria-label={t("exercise.figure_alt")}>
        <span ref={mainTag} className={styles.mainTag} aria-hidden="true">
          {props.mainLabel}
        </span>
        <span className={styles.watchTag} aria-hidden="true">
          {props.watchText}
        </span>
      </div>
      <div className={styles.controls}>
        <Button variant="primary" onClick={togglePlay}>
          {isPlaying ? t("exercise.pause") : t("exercise.play")}
        </Button>
        <label className={styles.speed}>
          <span className="visually-hidden">{t("exercise.speed")}</span>
          <select value={speed} onChange={(e) => changeSpeed(Number(e.target.value))}>
            {SPEEDS.map((value) => (
              <option key={value} value={value}>
                {t("exercise.speed_value", { speed: String(value) })}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.scrub}>
          <span className="visually-hidden">{t("exercise.scrub")}</span>
          <input
            type="range"
            min={0}
            max={0.999}
            step={0.001}
            value={phase}
            onChange={(e) => scrub(Number(e.target.value))}
          />
        </label>
      </div>
      <div className={styles.controls}>
        <Button variant="secondary" onClick={() => zoom(0.8)} aria-label={t("exercise.zoom_in")}>
          +
        </Button>
        <Button variant="secondary" onClick={() => zoom(1.25)} aria-label={t("exercise.zoom_out")}>
          −
        </Button>
        <label className={styles.toggle}>
          <input type="checkbox" checked={isAutoZoom} onChange={toggleAutoZoom} />
          <span>{t("exercise.auto_zoom")}</span>
        </label>
        <span className="muted small">{t("exercise.turn_hint")}</span>
      </div>
      <p className={styles.legend}>
        <span className={styles.swatchStretch} /> {t("exercise.legend_stretch")}{" "}
        <span className={styles.swatchSqueeze} /> {t("exercise.legend_squeeze")}{" "}
        <span className={styles.swatchHelper} /> {t("exercise.legend_helper")}{" "}
        <span className={styles.swatchWatch} /> {t("exercise.legend_watch")}{" "}
        <span className={styles.swatchPath} /> {t("exercise.legend_path")}
      </p>
    </div>
  );
}

type Hooks = {
  mainTag: HTMLSpanElement | null;
  onPhase: (phase: number) => void;
  onAutoZoomOff: () => void;
};

/** Builds the scene and runs it until the returned clean-up is called. */
function startScene(
  container: HTMLDivElement,
  props: PlayerProps,
  live: React.RefObject<Live>,
  hooks: Hooks,
): () => void {
  const { movement } = props;
  const width = () => container.clientWidth;
  const height = () => container.clientHeight;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(width(), height());
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.prepend(renderer.domElement);

  const { scene, sun, dispose: disposeStage } = createStage();

  const figure: Figure = buildFigure();
  scene.add(figure.root);
  const lockTarget = placeAtStart(figure, movement);
  const rig = buildProps(movement.props, figure, anchorsOf(figure));
  scene.add(rig.group);

  // Yellow rings on the part to keep an eye on (EXL-11).
  const ringGeometry = new THREE.TorusGeometry(0.075, 0.009, 10, 32);
  const ringMaterial = new THREE.MeshBasicMaterial({ color: COLOURS.watch });
  const rings = figure.watch[props.watchPart].map((anchor) => {
    const ring = new THREE.Mesh(ringGeometry, ringMaterial);
    scene.add(ring);
    return { ring, anchor };
  });

  const camera = new THREE.PerspectiveCamera(40, width() / height(), 0.05, 50);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.enablePan = false;
  controls.minDistance = 0.5;
  controls.maxDistance = 8;
  controls.addEventListener("start", () => {
    live.current.isAutoZoom = false;
    hooks.onAutoZoomOff();
  });

  const whole = framing(figure, movement, lockTarget, width() / height());
  const direction = viewDirection(movement.view);
  camera.position.copy(whole.center).addScaledVector(direction, whole.distance);
  controls.target.copy(whole.center);

  const mainMeshes = props.mainMuscles.flatMap((id) => figure.muscles.get(id) ?? []);
  const helperMeshes = props.helperMuscles.flatMap((id) => figure.muscles.get(id) ?? []);
  for (const mesh of helperMeshes) {
    paint(mesh, COLOURS.helper);
    glow(mesh, COLOURS.helper, 0.12);
  }

  // What moves in one repetition, and the path of the moving hands or feet.
  const focus = motionFocus(figure, movement, lockTarget, mainMeshes);
  const focusDistance = Math.min(
    Math.max(distanceToFit(focus.radius, camera.fov, width() / height()), MIN_FOCUS_DISTANCE),
    whole.distance,
  );
  const pathMaterial = new THREE.LineDashedMaterial({
    color: PATH_COLOUR,
    dashSize: 0.03,
    gapSize: 0.02,
    transparent: true,
    opacity: 0.8,
  });
  const paths = focus.paths.map((path) => pathLine(path, pathMaterial));
  for (const line of paths) scene.add(line);

  const clock = new THREE.Clock();
  const projected = new THREE.Vector3();
  let frameId = 0;
  let slowFrames = 0;
  let isReduced = false;
  let lastShownPhase = -1;
  let rep = 0;

  // Labels sit beside their point: the muscle name to the right, the yellow note to the
  // left, so they do not cover each other. Each moves to the other side, and then
  // inside the edge, when it would leave the picture on a narrow phone.
  function place(tag: HTMLSpanElement | null, at: THREE.Vector3, side: "left" | "right") {
    if (!tag) return;
    projected.copy(at).project(camera);
    tag.style.opacity = projected.z < 1 ? "1" : "0";
    const x = ((projected.x + 1) / 2) * width();
    const y = ((1 - projected.y) / 2) * height();
    const room = tag.offsetWidth + LABEL_GAP;
    const fitsLeft = x - room >= 0;
    const fitsRight = x + room <= width();
    const goesLeft = side === "left" ? fitsLeft || !fitsRight : !fitsRight && fitsLeft;
    const left = goesLeft ? x - room : x + LABEL_GAP;
    tag.style.transform = `translate(${Math.min(Math.max(left, 0), width() - tag.offsetWidth)}px, ${y}px)`;
  }

  function tick() {
    frameId = requestAnimationFrame(tick);
    const seconds = Math.min(clock.getDelta(), 0.1);
    const state = live.current;
    if (state.isPlaying) {
      const next = state.phase + (seconds * state.speed) / movement.tempo_s;
      if (next >= 1) rep += 1;
      state.phase = next % 1;
    }
    const frame = frameAt(movement, state.phase);
    figure.apply(frame);
    holdLock(figure, movement, lockTarget, frame.lift);
    rig.update();

    const squeeze = squeezeAmount(movement, state.phase);
    const colour = mixColour(COLOURS.stretch, COLOURS.squeeze, squeeze);
    for (const mesh of mainMeshes) {
      paint(mesh, colour);
      flex(mesh, squeeze);
      glow(mesh, colour, 0.08 + 0.4 * squeeze);
    }
    // Helpers work with the main muscle, but less.
    for (const mesh of helperMeshes) flex(mesh, 0.35 + 0.3 * squeeze);
    const mainAt = centreOf(mainMeshes);
    for (const { ring, anchor } of rings) {
      anchor.getWorldPosition(ring.position);
      ring.lookAt(camera.position);
    }

    if (state.isAutoZoom) {
      const isClose = rep % (FOCUS_REPS + 1) < FOCUS_REPS;
      const target = isClose ? focus.center : whole.center;
      const distance = isClose ? focusDistance : whole.distance;
      const blend = 1 - Math.exp(-SMOOTHING * seconds);
      controls.target.lerp(target, blend);
      const wanted = controls.target.clone().addScaledVector(direction, distance);
      camera.position.lerp(wanted, blend);
    } else if (state.zoomBy !== 1) {
      const offset = camera.position.clone().sub(controls.target).multiplyScalar(state.zoomBy);
      camera.position.copy(controls.target).add(offset);
      state.zoomBy = 1;
    }
    controls.update();
    renderer.render(scene, camera);
    place(hooks.mainTag, mainAt, "right");

    // Slow phone: drop to plain pixels and no shadows once (B10).
    if (!isReduced && seconds > 0.045) slowFrames += 1;
    if (!isReduced && slowFrames > 45) {
      isReduced = true;
      renderer.setPixelRatio(1);
      renderer.shadowMap.enabled = false;
      sun.castShadow = false;
    }
    if (Math.abs(state.phase - lastShownPhase) > 0.02) {
      lastShownPhase = state.phase;
      hooks.onPhase(state.phase);
    }
  }
  tick();

  const resize = new ResizeObserver(() => {
    renderer.setSize(width(), height());
    camera.aspect = width() / height();
    camera.updateProjectionMatrix();
  });
  resize.observe(container);

  return () => {
    cancelAnimationFrame(frameId);
    resize.disconnect();
    controls.dispose();
    figure.dispose();
    rig.dispose();
    ringGeometry.dispose();
    ringMaterial.dispose();
    for (const line of paths) line.geometry.dispose();
    pathMaterial.dispose();
    disposeStage();
    renderer.dispose();
    renderer.domElement.remove();
  };
}
