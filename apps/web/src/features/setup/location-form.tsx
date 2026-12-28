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
import { OutlineEditor } from "./outline-editor";
import type { Corner } from "./outline-picture";

type GymSettings = components["schemas"]["GymSettings"];
type Place = { latitude: number | null; longitude: number | null; outline: Corner[] | null };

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
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const hasPlace = settings.latitude !== null && settings.longitude !== null;
  const hasOutline = savedOutline.length > 0;

  async function save(place: Place): Promise<boolean> {
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/gym/location", {
          body: { ...place, checkin_radius_m: Number(radius), is_location_checkin_on: isOn },
        }),
      ),
    );
    if (done) onSaved(t("settings.location_saved"));
    return Boolean(done);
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

  // Saving only the distance keeps whatever the gym already has: its outline or its point.
  const current: Place = hasOutline
    ? { latitude: null, longitude: null, outline: savedOutline }
    : { latitude: settings.latitude, longitude: settings.longitude, outline: null };

  const refusal =
    error?.code === "invalid_outline" && error.details ? outlineProblem(error.details) : null;

  return (
    <Card id="location" className="stack">
      <h2>{t("settings.location")}</h2>
      <p className="muted">
        {hasOutline
          ? t("settings.outline_set", { count: savedOutline.length })
          : hasPlace
            ? t("settings.location_set")
            : t("settings.location_help")}
      </p>
      {notice && <Banner tone="warn">{notice}</Banner>}
      {!refusal && <FormError error={error} />}
      <CheckboxField
        label={t("settings.location_on")}
        checked={isOn}
        onChange={(e) => setIsOn(e.target.checked)}
      />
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

      <OutlineEditor
        saved={savedOutline}
        maxCorners={settings.outline_max_points}
        isBusy={isBusy}
        problem={refusal}
        onSave={(outline) => save({ latitude: null, longitude: null, outline })}
        onClear={() =>
          save({ latitude: settings.latitude, longitude: settings.longitude, outline: null })
        }
      />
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
