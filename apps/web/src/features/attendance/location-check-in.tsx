"use client";

import { useEffect, useRef, useState } from "react";
import { api, newIdempotencyKey, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";

type Result =
  | "checked_in"
  | "already_checked_in"
  | "undone"
  | "too_far"
  | "not_accurate"
  | "closed"
  | "off"
  | "denied"
  | "unavailable";

const DISMISSED_KEY = "gymee.location-asked";

/** Checked in by this opening of the app, or by an earlier one during the same visit. */
function isCheckedIn(result: Result | null): boolean {
  return result === "checked_in" || result === "already_checked_in";
}

/** One reading with a 10-second limit, then dropped (B8, ATT-20). */
function readLocationOnce(): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) =>
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: true,
      timeout: 10_000,
      maximumAge: 0,
    }),
  );
}

/**
 * ATT-15 to ATT-18: opening the app at the gym records the visit with no further tap.
 * The reason comes before the browser asks; saying no never blocks the member.
 */
export function LocationCheckIn({ onCheckedIn }: { onCheckedIn?: () => void }) {
  const { me } = useSession();
  const hasConsent = me.data?.consents.includes("location") ?? false;
  const [isDismissed, setIsDismissed] = useState(
    () => typeof window !== "undefined" && localStorage.getItem(DISMISSED_KEY) === "1",
  );
  const [result, setResult] = useState<Result | null>(null);
  const [visitId, setVisitId] = useState<string | null>(null);
  const [isUndone, setIsUndone] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const hasRun = useRef(false);

  async function checkIn() {
    if (!("geolocation" in navigator)) return setResult("unavailable");
    let position: GeolocationPosition;
    try {
      position = await readLocationOnce();
    } catch (failure) {
      const denied = (failure as GeolocationPositionError).code === 1;
      return setResult(denied ? "denied" : "not_accurate");
    }
    const answer = await run(async () =>
      unwrap(
        await api.POST("/api/v1/visits/location", {
          params: { header: { "Idempotency-Key": newIdempotencyKey() } },
          body: {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy_m: position.coords.accuracy,
          },
        }),
      ),
    );
    if (!answer) return;
    setResult(answer.result);
    setVisitId(answer.visit?.id ?? null);
    if (isCheckedIn(answer.result)) onCheckedIn?.();
  }

  useEffect(() => {
    if (!hasConsent || hasRun.current) return;
    hasRun.current = true;
    void checkIn();
    // Read once per opening of the app, never again while it stays open (Part A).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasConsent]);

  async function setConsent(isGiven: boolean) {
    const isSaved = await run(async () => {
      unwrap(await api.PUT("/api/v1/me/consents/location", { body: { is_given: isGiven } }));
      return true;
    });
    if (isSaved) me.reload();
    if (!isGiven) setResult(null);
  }

  async function undo() {
    if (!visitId) return;
    const isSaved = await run(async () => {
      unwrap(
        await api.POST("/api/v1/visits/{visit_id}/undo", {
          params: { path: { visit_id: visitId } },
        }),
      );
      return true;
    });
    if (isSaved) {
      setIsUndone(true);
      onCheckedIn?.();
    }
  }

  if (!hasConsent) {
    if (isDismissed) return null;
    return (
      <Card>
        <h2>{t("checkin.ask_title")}</h2>
        <p>{t("checkin.ask_body")}</p>
        <p className="muted small">{t("checkin.ask_privacy")}</p>
        <FormError error={error} />
        <div className="row">
          <Button variant="primary" disabled={isBusy} onClick={() => void setConsent(true)}>
            {t("checkin.allow")}
          </Button>
          <Button
            onClick={() => {
              localStorage.setItem(DISMISSED_KEY, "1");
              setIsDismissed(true);
            }}
          >
            {t("checkin.not_now")}
          </Button>
        </div>
      </Card>
    );
  }

  const isIn = isCheckedIn(result);
  return (
    <Card className="stack">
      {result === null && <p className="muted">{t("checkin.checking")}</p>}
      {isIn && !isUndone && (
        <>
          <Banner tone="ok">{t("checkin.checked_in")}</Banner>
          <button type="button" className="link-button" onClick={() => void undo()}>
            {t("checkin.not_at_gym")}
          </button>
        </>
      )}
      {isIn && isUndone && <p>{t("checkin.undone_now")}</p>}
      {result !== null && !isIn && (
        <>
          <p>{t(`checkin.result_${result}`)}</p>
          <p className="muted small">{t("checkin.fallback")}</p>
        </>
      )}
      <FormError error={error} />
      <button type="button" className="link-button small" onClick={() => void setConsent(false)}>
        {t("checkin.turn_off")}
      </button>
    </Card>
  );
}
