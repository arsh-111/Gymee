"use client";

import { useEffect, useRef, useState, type RefObject } from "react";
import {
  ANATOMY_CREDIT,
  BODY_HEADER_URL,
  createPlayer,
  loadBody,
  type Movement,
  type Player,
  type PlayerFrame,
  type ScreenPoint,
  type WatchPart,
} from "@gymee/exercise-3d";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { stillUrl } from "@/lib/still-url";
import styles from "./exercise-player.module.css";

export type ExercisePlayerProps = {
  slug: string;
  movement: Movement;
  mainMuscles: string[];
  helperMuscles: string[];
  watchPart: WatchPart;
  watchText: string;
  mainLabel: string;
};

const SPEEDS = [1, 0.5, 0.25] as const;

type View = "loading" | "live" | "resting" | "unsupported" | "failed";

// One live 3D view at a time (the brief: phones have little graphics memory). Opening a
// player puts the one before it to rest, showing its still picture instead.
let restActive: (() => void) | null = null;

function isWebGLAvailable(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * EXL-2 to EXL-5, EXL-10 to EXL-12: the anatomical body performs the exercise. Play, pause,
 * slow motion, a slider through one repetition, zoom buttons, pinch or wheel zoom, drag to
 * turn and tap a muscle to zoom to it. A label points at the main muscle with a live
 * "Stretching" or "Squeezing" and a meter; a yellow label points at the part to keep an eye
 * on. Starts paused for people who prefer less motion. Without 3D, or when the body cannot
 * be downloaded, the still picture and the written steps stand alone.
 * Browser only: load it with `next/dynamic` and `ssr: false`.
 */
export default function ExercisePlayer(props: ExercisePlayerProps) {
  const stage = useRef<HTMLDivElement>(null);
  const player = useRef<Player | null>(null);
  const mainTag = useRef<HTMLDivElement>(null);
  const watchTag = useRef<HTMLDivElement>(null);
  const mainLine = useRef<SVGLineElement>(null);
  const watchLine = useRef<SVGLineElement>(null);
  const word = useRef<HTMLSpanElement>(null);
  const meter = useRef<HTMLSpanElement>(null);
  const slider = useRef<HTMLInputElement>(null);
  const isSliding = useRef(false);
  const lastSqueeze = useRef(0);
  const [view, setView] = useState<View>(() => (isWebGLAvailable() ? "loading" : "unsupported"));
  const [isPlaying, setIsPlaying] = useState(() => !prefersReducedMotion());
  const [speed, setSpeed] = useState<number>(1);
  const [isAuto, setIsAuto] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const { slug, movement, mainMuscles, helperMuscles, watchPart } = props;
  const overlay: Overlay = {
    mainTag,
    watchTag,
    mainLine,
    watchLine,
    word,
    meter,
    slider,
    isSliding,
    lastSqueeze,
  };

  useEffect(() => {
    const container = stage.current;
    if (!container || view === "unsupported" || view === "resting") return;
    let isCancelled = false;
    const rest = () => setView("resting");
    restActive?.();
    restActive = rest;
    loadBody(BODY_HEADER_URL)
      .then((source) => {
        if (isCancelled) return;
        player.current = createPlayer(
          container,
          source,
          { movement, main: mainMuscles, helpers: helperMuscles, watchPart },
          {
            isPaused: prefersReducedMotion(),
            onFrame: (frame) => drawOverlay(overlay, frame),
            onCameraTaken: () => setIsAuto(false),
          },
        );
        setView("live");
      })
      .catch(() => {
        if (!isCancelled) setView("failed");
      });
    return () => {
      isCancelled = true;
      if (restActive === rest) restActive = null;
      player.current?.dispose();
      player.current = null;
    };
    // `view` only decides whether to start; changes inside a live view must not restart it.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- see above
  }, [slug, movement, mainMuscles, helperMuscles, watchPart, attempt, view === "resting"]);

  function togglePlay() {
    const next = !isPlaying;
    if (next) player.current?.play();
    else player.current?.pause();
    setIsPlaying(next);
  }

  function changeSpeed(next: number) {
    player.current?.setSpeed(next);
    setSpeed(next);
  }

  function seek(value: number) {
    player.current?.seek(value);
    setIsPlaying(false);
  }

  function toggleAuto() {
    player.current?.setAutoCamera(!isAuto);
    setIsAuto(!isAuto);
  }

  function zoom(factor: number) {
    player.current?.zoom(factor);
  }

  function wake() {
    setView("loading");
    setAttempt((n) => n + 1);
  }

  if (view === "unsupported" || view === "failed") {
    return (
      <div className={styles.player}>
        <Still slug={slug} />
        <p className={styles.notice} role="status">
          {t(view === "unsupported" ? "exercise.no_3d" : "exercise.load_failed")}
        </p>
        {view === "failed" && (
          <Button variant="secondary" onClick={wake}>
            {t("exercise.try_again")}
          </Button>
        )}
        <p className={styles.credit}>{ANATOMY_CREDIT}</p>
      </div>
    );
  }

  return (
    <div className={styles.player}>
      <div ref={stage} className={styles.stage} role="img" aria-label={t("exercise.figure_alt")}>
        {view !== "live" && <Still slug={slug} />}
        {view === "loading" && (
          <p className={styles.overlayNote} role="status">
            {t("exercise.loading_3d")}
          </p>
        )}
        {view === "resting" && (
          <div className={styles.overlayNote}>
            <Button variant="primary" onClick={wake}>
              {t("exercise.show_3d")}
            </Button>
          </div>
        )}
        {view === "live" && (
          <>
            <svg className={styles.lines} aria-hidden="true">
              <line ref={mainLine} className={styles.mainLine} />
              <line ref={watchLine} className={styles.watchLine} />
            </svg>
            <div ref={mainTag} className={styles.mainTag} aria-hidden="true">
              <strong>{props.mainLabel}</strong>
              <span ref={word} className={styles.word} />
              <span className={styles.meter}>
                <span ref={meter} />
              </span>
            </div>
            <div ref={watchTag} className={styles.watchTag} aria-hidden="true">
              <strong>{t("exercise.legend_watch")}</strong> {props.watchText}
            </div>
          </>
        )}
      </div>
      {view === "live" && (
        <>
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
                ref={slider}
                type="range"
                min={0}
                max={0.999}
                step={0.001}
                defaultValue={0}
                onPointerDown={() => (isSliding.current = true)}
                onPointerUp={() => (isSliding.current = false)}
                onBlur={() => (isSliding.current = false)}
                onChange={(e) => seek(Number(e.target.value))}
              />
            </label>
          </div>
          <div className={styles.controls}>
            <Button
              variant="secondary"
              onClick={() => zoom(0.8)}
              aria-label={t("exercise.zoom_in")}
            >
              +
            </Button>
            <Button
              variant="secondary"
              onClick={() => zoom(1.25)}
              aria-label={t("exercise.zoom_out")}
            >
              −
            </Button>
            <label className={styles.toggle}>
              <input type="checkbox" checked={isAuto} onChange={toggleAuto} />
              <span>{t("exercise.auto_camera")}</span>
            </label>
            <span className="muted small">{t("exercise.turn_hint")}</span>
          </div>
          <p className={styles.legend}>
            <span className={styles.swatchStretch} /> {t("exercise.legend_stretch")}{" "}
            <span className={styles.swatchSqueeze} /> {t("exercise.legend_squeeze")}{" "}
            <span className={styles.swatchHelper} /> {t("exercise.legend_helper")}{" "}
            <span className={styles.swatchIdle} /> {t("exercise.legend_idle")}{" "}
            <span className={styles.swatchWatch} /> {t("exercise.legend_watch")}
          </p>
        </>
      )}
      {/* The licence's credit is quoted exactly, so it is not translated. */}
      <p className={styles.credit}>{ANATOMY_CREDIT}</p>
    </div>
  );
}

type Overlay = {
  mainTag: RefObject<HTMLDivElement | null>;
  watchTag: RefObject<HTMLDivElement | null>;
  mainLine: RefObject<SVGLineElement | null>;
  watchLine: RefObject<SVGLineElement | null>;
  word: RefObject<HTMLSpanElement | null>;
  meter: RefObject<HTMLSpanElement | null>;
  slider: RefObject<HTMLInputElement | null>;
  isSliding: RefObject<boolean>;
  lastSqueeze: RefObject<number>;
};

/** Labels follow the body every frame, so they are moved directly, not through React. */
function drawOverlay(o: Overlay, frame: PlayerFrame) {
  placeLabel(o.mainTag.current, o.mainLine.current, frame.main);
  placeLabel(o.watchTag.current, o.watchLine.current, frame.watch);
  const change = frame.squeeze - o.lastSqueeze.current;
  o.lastSqueeze.current = frame.squeeze;
  // Rising effort is squeezing; at a pause the word follows which end the muscle is at.
  const isSqueezing = Math.abs(change) < 1e-4 ? frame.squeeze >= 0.5 : change > 0;
  if (o.word.current)
    o.word.current.textContent = t(isSqueezing ? "exercise.squeezing" : "exercise.stretching");
  if (o.meter.current) o.meter.current.style.width = `${Math.round(frame.squeeze * 100)}%`;
  if (o.slider.current && !o.isSliding.current) o.slider.current.value = String(frame.progress);
}

/** A label stays in its corner; a line runs from it to its point on the body. */
function placeLabel(tag: HTMLDivElement | null, line: SVGLineElement | null, point: ScreenPoint) {
  if (!tag || !line) return;
  const box = tag.getBoundingClientRect();
  const parent = tag.offsetParent?.getBoundingClientRect();
  if (!parent) return;
  const isLeft = box.left - parent.left < parent.width / 2;
  const fromX = isLeft ? box.right - parent.left : box.left - parent.left;
  const fromY = box.top - parent.top + box.height / 2;
  line.setAttribute("x1", String(fromX));
  line.setAttribute("y1", String(fromY));
  line.setAttribute("x2", String(point.x));
  line.setAttribute("y2", String(point.y));
  line.style.opacity = point.isVisible ? "1" : "0";
}

/** The still picture, or nothing if this exercise has none yet. */
function Still({ slug }: { slug: string }) {
  const [isMissing, setIsMissing] = useState(false);
  if (isMissing) return null;
  return (
    // A plain img: the pictures are already small, sized files in /public.
    // eslint-disable-next-line @next/next/no-img-element -- see above
    <img className={styles.still} src={stillUrl(slug)} alt="" onError={() => setIsMissing(true)} />
  );
}
