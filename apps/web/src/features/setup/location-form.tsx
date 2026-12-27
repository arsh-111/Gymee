"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { hasMessage, t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, TextField } from "@/components/ui/field";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

type GymSettings = components["schemas"]["GymSettings"];
type Corner = [number, number];
type Place = { latitude: number | null; longitude: number | null; outline: Corner[] | null };

// ATT-19: the fewest corners that enclose an area. The most is the gym's setting.
const MIN_CORNERS = 3;

/** ATT-15, ATT-19: the owner sets the gym's position, either one point or an outline of
 * its corners, plus the check-in distance. The server validates the outline and refuses
 * one that cannot work, with the reason. */
export function LocationForm({
  settings,
  onSaved,
}: {
  settings: GymSettings;
  onSaved: (message: string) => void;
}) {
  const savedOutline = (settings.location_outline ?? []).map((c) => [c[0], c[1]] as Corner);
  const [radius, setRadius] = useState(String(settings.checkin_radius_m));
  const [isOn, setIsOn] = useState(settings.is_location_checkin_on);
  const [corners, setCorners] = useState<Corner[]>(savedOutline);
  const [typed, setTyped] = useState({ latitude: "", longitude: "" });
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const hasPlace = settings.latitude !== null && settings.longitude !== null;
  const hasOutline = savedOutline.length > 0;
  const maxCorners = settings.outline_max_points;

  async function save(place: Place) {
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/gym/location", {
          body: { ...place, checkin_radius_m: Number(radius), is_location_checkin_on: isOn },
        }),
      ),
    );
    if (done) onSaved(t("settings.location_saved"));
  }

  function withHere(use: (latitude: number, longitude: number) => void) {
    setNotice(null);
    if (!("geolocation" in navigator)) {
      setNotice(t("settings.location_unavailable"));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (place) => use(place.coords.latitude, place.coords.longitude),
      () => setNotice(t("settings.location_denied")),
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  function addCorner(corner: Corner) {
    if (corners.length >= maxCorners) {
      setNotice(t("settings.outline_full", { max: maxCorners }));
      return;
    }
    setCorners([...corners, corner]);
  }

  function addTyped() {
    const latitude = Number(typed.latitude);
    const longitude = Number(typed.longitude);
    if (
      !typed.latitude ||
      !typed.longitude ||
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude)
    ) {
      setNotice(t("settings.outline_typed_invalid"));
      return;
    }
    setNotice(null);
    addCorner([latitude, longitude]);
    setTyped({ latitude: "", longitude: "" });
  }

  // Saving only the distance keeps whatever the gym already has: its outline or its point.
  const current: Place = hasOutline
    ? { latitude: null, longitude: null, outline: savedOutline }
    : { latitude: settings.latitude, longitude: settings.longitude, outline: null };

  return (
    <Card id="location">
      <h2>{t("settings.location")}</h2>
      <p className="muted">
        {hasOutline
          ? t("settings.outline_set", { count: savedOutline.length })
          : hasPlace
            ? t("settings.location_set")
            : t("settings.location_help")}
      </p>
      {notice && <Banner tone="warn">{notice}</Banner>}
      {error?.code === "invalid_outline" && error.details ? (
        <Banner tone="bad">{outlineProblem(error.details)}</Banner>
      ) : (
        <FormError error={error} />
      )}
      <div className="grid-2">
        <TextField
          label={t("settings.radius")}
          hint={t("settings.radius_hint")}
          type="number"
          min={50}
          max={300}
          value={radius}
          onChange={(e) => setRadius(e.target.value)}
        />
        <CheckboxField
          label={t("settings.location_on")}
          checked={isOn}
          onChange={(e) => setIsOn(e.target.checked)}
        />
      </div>
      <div className="row">
        {!hasOutline && (
          <Button
            variant="primary"
            onClick={() =>
              withHere((latitude, longitude) => void save({ latitude, longitude, outline: null }))
            }
            disabled={isBusy}
          >
            {t("settings.use_here")}
          </Button>
        )}
        {hasPlace && (
          <Button onClick={() => void save(current)} disabled={isBusy}>
            {t("settings.save_radius")}
          </Button>
        )}
      </div>

      <h3>{t("settings.outline")}</h3>
      <p className="muted">{t("settings.outline_help", { min: MIN_CORNERS, max: maxCorners })}</p>
      {corners.length > 0 && (
        <ol aria-label={t("settings.outline_corners")}>
          {corners.map(([latitude, longitude], index) => (
            <li key={`${index}-${latitude}-${longitude}`} className="row">
              <span>
                {latitude.toFixed(6)}, {longitude.toFixed(6)}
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
      <div className="row">
        <Button
          onClick={() => withHere((latitude, longitude) => addCorner([latitude, longitude]))}
          disabled={isBusy || corners.length >= maxCorners}
        >
          {t("settings.outline_add_here")}
        </Button>
      </div>
      <div className="grid-2">
        <TextField
          label={t("settings.outline_latitude")}
          inputMode="decimal"
          value={typed.latitude}
          onChange={(e) => setTyped({ ...typed, latitude: e.target.value })}
        />
        <TextField
          label={t("settings.outline_longitude")}
          inputMode="decimal"
          value={typed.longitude}
          onChange={(e) => setTyped({ ...typed, longitude: e.target.value })}
        />
      </div>
      <div className="row">
        <Button onClick={addTyped} disabled={isBusy || corners.length >= maxCorners}>
          {t("settings.outline_add_typed")}
        </Button>
        <Button
          variant="primary"
          onClick={() => void save({ latitude: null, longitude: null, outline: corners })}
          disabled={isBusy || corners.length < MIN_CORNERS}
        >
          {t("settings.outline_save")}
        </Button>
        {hasOutline && (
          <Button
            variant="danger"
            onClick={() =>
              void save({
                latitude: settings.latitude,
                longitude: settings.longitude,
                outline: null,
              })
            }
            disabled={isBusy}
          >
            {t("settings.outline_clear")}
          </Button>
        )}
      </div>
    </Card>
  );
}

/** ATT-19: the server says which rule the outline broke; the sentence comes from here. */
function outlineProblem(details: Record<string, unknown>): string {
  const key = `settings.outline_problem_${String(details.problem)}`;
  if (!hasMessage(key)) return t("errors.server_error");
  return t(key, {
    min_points: Number(details.min_points),
    max_points: Number(details.max_points),
    max_span_m: Number(details.max_span_m),
  });
}
