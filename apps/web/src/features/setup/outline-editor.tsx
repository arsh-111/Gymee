"use client";

import { useEffect, useRef, useState } from "react";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Banner } from "@/components/ui/state-view";
import { type Corner, OutlinePicture, type Position } from "./outline-picture";

// ATT-19: the fewest corners that enclose an area. The most is the gym's setting.
const MIN_CORNERS = 3;

/** ATT-19: the owner walks around the gym and saves each corner on reaching it. The phone's
 * position updates by itself while walking; nothing leaves the phone until "Save outline".
 * `onSave` and `onClear` answer whether the server accepted; `problem` is why it did not. */
export function OutlineEditor({
  saved,
  maxCorners,
  isBusy,
  problem,
  onSave,
  onClear,
}: {
  saved: Corner[];
  maxCorners: number;
  isBusy: boolean;
  problem: string | null;
  onSave: (corners: Corner[]) => Promise<boolean>;
  onClear: () => Promise<boolean>;
}) {
  const [corners, setCorners] = useState(saved);
  const [isWalking, setIsWalking] = useState(false);
  const [here, setHere] = useState<Position | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const watch = useRef<number | null>(null);

  function stop() {
    if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
    watch.current = null;
    setIsWalking(false);
    setHere(null);
  }

  // Leaving the page turns the phone's GPS off.
  useEffect(
    () => () => {
      if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
    },
    [],
  );

  function start() {
    setNotice(null);
    if (!("geolocation" in navigator)) return setNotice(t("settings.location_unavailable"));
    setIsWalking(true);
    watch.current = navigator.geolocation.watchPosition(
      ({ coords }) => {
        setNotice(null);
        setHere({ corner: [coords.latitude, coords.longitude], accuracyM: coords.accuracy });
      },
      (problem) => {
        if (problem.code === problem.PERMISSION_DENIED) {
          stop();
          setNotice(t("settings.location_denied"));
        } else {
          // The signal may come back, so keep listening, but never save an old position.
          setHere(null);
          setNotice(t("settings.outline_no_signal"));
        }
      },
      { enableHighAccuracy: true, maximumAge: 0 },
    );
  }

  return (
    <>
      <h3>{t("settings.outline")}</h3>
      <p className="muted">{t("settings.outline_help", { min: MIN_CORNERS, max: maxCorners })}</p>
      {notice && <Banner tone="warn">{notice}</Banner>}
      {(corners.length > 0 || here) && <OutlinePicture corners={corners} here={here} />}
      {isWalking && (
        <p>
          {here ? (
            <>
              <strong>{formatCorner(here.corner)}</strong>
              <br />
              <span className="muted small">
                {t("settings.outline_accuracy", { metres: Math.ceil(here.accuracyM) })}
              </span>
            </>
          ) : (
            t("settings.outline_finding")
          )}
        </p>
      )}
      <div className="row">
        {isWalking ? (
          <>
            <Button
              variant="primary"
              onClick={() => here && setCorners([...corners, here.corner])}
              disabled={!here || isBusy || corners.length >= maxCorners}
            >
              {t("settings.outline_add_here", { number: corners.length + 1 })}
            </Button>
            <Button onClick={stop}>{t("settings.outline_stop")}</Button>
          </>
        ) : (
          <Button onClick={start} disabled={isBusy || corners.length >= maxCorners}>
            {t(corners.length > 0 ? "settings.outline_add_more" : "settings.outline_start")}
          </Button>
        )}
      </div>
      {corners.length > 0 && (
        <ol className="stack" aria-label={t("settings.outline_corners")}>
          {corners.map((corner, index) => (
            <li key={`${index}-${corner.join()}`} className="spread">
              <span>
                {index + 1}. {formatCorner(corner)}
              </span>
              <Button
                variant="ghost"
                onClick={() => setCorners(corners.filter((_, i) => i !== index))}
              >
                {t("settings.outline_remove_corner", { number: index + 1 })}
              </Button>
            </li>
          ))}
        </ol>
      )}
      {problem && <Banner tone="bad">{problem}</Banner>}
      {(corners.length > 0 || saved.length > 0) && (
        <div className="row">
          <Button
            variant="primary"
            onClick={async () => {
              if (await onSave(corners)) stop();
            }}
            disabled={isBusy || corners.length < MIN_CORNERS}
          >
            {t("settings.outline_save")}
          </Button>
          {saved.length > 0 && (
            <Button
              variant="danger"
              onClick={async () => {
                if (await onClear()) setCorners([]);
              }}
              disabled={isBusy}
            >
              {t("settings.outline_clear")}
            </Button>
          )}
        </div>
      )}
    </>
  );
}

function formatCorner([latitude, longitude]: Corner): string {
  return `${latitude.toFixed(6)}, ${longitude.toFixed(6)}`;
}
