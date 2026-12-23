"use client";

import Link from "next/link";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { SetupChecklist } from "./setup-checklist";
import styles from "./setup.module.css";

type GymSettings = components["schemas"]["GymSettings"];
type Draft = {
  name: string;
  address: string;
  contact_number: string;
  receipt_name: string;
  receipt_prefix: string;
  gst_number: string;
  upi_id: string;
  opens_at: string;
  closes_at: string;
  closed_weekdays: number[];
  reminder_days: string;
  inactive_after_days: string;
  regular_percent: string;
  irregular_percent: string;
};

const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6];

function toDraft(s: GymSettings): Draft {
  return {
    name: s.name,
    address: s.address ?? "",
    contact_number: s.contact_number ?? "",
    receipt_name: s.receipt_name ?? "",
    receipt_prefix: s.receipt_prefix ?? "",
    gst_number: s.gst_number ?? "",
    upi_id: s.upi_id ?? "",
    opens_at: s.opens_at.slice(0, 5),
    closes_at: s.closes_at.slice(0, 5),
    closed_weekdays: s.closed_weekdays,
    reminder_days: s.reminder_days.join(", "),
    inactive_after_days: String(s.inactive_after_days),
    regular_percent: String(s.regular_percent),
    irregular_percent: String(s.irregular_percent),
  };
}

/** The owner's gym settings (GYM-5). Fees, days and limits live here, never in code. */
export function GymSettingsScreen() {
  const settings = useApi(async () => unwrap(await api.GET("/api/v1/gym/settings")), []);
  // Kept here: the form remounts on each new settings version, which would drop it.
  const [notice, setNotice] = useState<string | null>(null);
  const saved = (message: string) => {
    setNotice(message);
    settings.reload();
  };
  return (
    <>
      <PageHeader
        title={t("settings.title")}
        subtitle={t("settings.subtitle")}
        action={
          <span className="row">
            <Link href="/staff/settings/staff">{t("settings.staff_link")}</Link>
            <Link href="/staff/settings/devices">{t("settings.devices_link")}</Link>
          </span>
        }
      />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <StateView loadable={settings}>
          {(data) => (
            <>
              {/* Remounted on each save so the checklist re-reads its steps. */}
              <SetupChecklist key={`checklist-${data.version}`} />
              <SettingsForm
                key={data.version}
                settings={data}
                onSaved={() => saved(t("settings.saved"))}
                onReload={settings.reload}
              />
              <LocationForm settings={data} onSaved={saved} />
            </>
          )}
        </StateView>
      </div>
    </>
  );
}

function SettingsForm({
  settings,
  onSaved,
  onReload,
}: {
  settings: GymSettings;
  onSaved: () => void;
  onReload: () => void;
}) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(settings));
  const { isBusy, error, run } = useFormAction();
  const set = (key: keyof Draft) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setDraft({ ...draft, [key]: event.target.value });

  function toggleDay(day: number) {
    const closed = draft.closed_weekdays.includes(day)
      ? draft.closed_weekdays.filter((d) => d !== day)
      : [...draft.closed_weekdays, day].sort();
    setDraft({ ...draft, closed_weekdays: closed });
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/gym/settings", {
          body: {
            version: settings.version,
            name: draft.name,
            address: draft.address,
            contact_number: draft.contact_number,
            receipt_name: draft.receipt_name,
            receipt_prefix: draft.receipt_prefix,
            gst_number: draft.gst_number,
            upi_id: draft.upi_id,
            opens_at: draft.opens_at,
            closes_at: draft.closes_at,
            closed_weekdays: draft.closed_weekdays,
            reminder_days: draft.reminder_days
              .split(",")
              .map((d) => Number(d.trim()))
              .filter((d) => Number.isInteger(d)),
            inactive_after_days: Number(draft.inactive_after_days),
            regular_percent: Number(draft.regular_percent),
            irregular_percent: Number(draft.irregular_percent),
          },
        }),
      ),
    );
    if (done) onSaved();
  }

  return (
    <form onSubmit={save} className="stack" noValidate>
      <FormError error={error} />
      {error?.code === "stale_version" && (
        <Button onClick={onReload}>{t("settings.load_newer")}</Button>
      )}
      <Card id="profile">
        <h2>{t("settings.profile")}</h2>
        <div className="grid-2">
          <TextField
            label={t("settings.name")}
            value={draft.name}
            onChange={set("name")}
            required
          />
          <TextField
            label={t("settings.contact_number")}
            value={draft.contact_number}
            onChange={set("contact_number")}
            inputMode="tel"
            autoComplete="tel"
          />
        </div>
        <TextField label={t("settings.address")} value={draft.address} onChange={set("address")} />
      </Card>
      <Card id="billing">
        <h2>{t("settings.billing")}</h2>
        <div className="grid-2">
          <TextField
            label={t("settings.receipt_name")}
            hint={t("settings.receipt_name_hint")}
            value={draft.receipt_name}
            onChange={set("receipt_name")}
          />
          <TextField
            label={t("settings.receipt_prefix")}
            hint={t("settings.receipt_prefix_hint")}
            value={draft.receipt_prefix}
            onChange={set("receipt_prefix")}
            maxLength={10}
          />
          <TextField
            label={t("settings.gst_number")}
            hint={t("settings.optional")}
            value={draft.gst_number}
            onChange={set("gst_number")}
            maxLength={15}
          />
          <TextField
            label={t("settings.upi_id")}
            hint={t("settings.optional")}
            value={draft.upi_id}
            onChange={set("upi_id")}
          />
        </div>
      </Card>
      <Card id="hours">
        <h2>{t("settings.hours")}</h2>
        <div className="grid-2">
          <TextField
            label={t("settings.opens_at")}
            type="time"
            value={draft.opens_at}
            onChange={set("opens_at")}
          />
          <TextField
            label={t("settings.closes_at")}
            type="time"
            value={draft.closes_at}
            onChange={set("closes_at")}
          />
        </div>
        <fieldset className={styles.days}>
          <legend>{t("settings.closed_days")}</legend>
          {WEEKDAYS.map((day) => (
            <CheckboxField
              key={day}
              label={t(`settings.weekday_${day}`)}
              checked={draft.closed_weekdays.includes(day)}
              onChange={() => toggleDay(day)}
            />
          ))}
        </fieldset>
      </Card>
      <Card id="reminders">
        <h2>{t("settings.reminders")}</h2>
        <div className="grid-2">
          <TextField
            label={t("settings.reminder_days")}
            hint={t("settings.reminder_days_hint")}
            value={draft.reminder_days}
            onChange={set("reminder_days")}
          />
          <TextField
            label={t("settings.inactive_after_days")}
            hint={t("settings.inactive_after_days_hint")}
            type="number"
            min={1}
            value={draft.inactive_after_days}
            onChange={set("inactive_after_days")}
          />
          <TextField
            label={t("settings.regular_percent")}
            type="number"
            min={1}
            max={100}
            value={draft.regular_percent}
            onChange={set("regular_percent")}
          />
          <TextField
            label={t("settings.irregular_percent")}
            type="number"
            min={0}
            max={100}
            value={draft.irregular_percent}
            onChange={set("irregular_percent")}
          />
        </div>
      </Card>
      <div>
        <Button type="submit" variant="primary" disabled={isBusy}>
          {isBusy ? t("common.saving") : t("settings.save")}
        </Button>
      </div>
    </form>
  );
}

/** ATT-19: the owner stands in the gym and saves its position. Members' positions are
 * never saved; only the gym's own is (rule 6). */
function LocationForm({
  settings,
  onSaved,
}: {
  settings: GymSettings;
  onSaved: (message: string) => void;
}) {
  const [radius, setRadius] = useState(String(settings.checkin_radius_m));
  const [isOn, setIsOn] = useState(settings.is_location_checkin_on);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const hasPlace = settings.latitude !== null && settings.longitude !== null;

  async function save(position: { latitude: number | null; longitude: number | null }) {
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/gym/location", {
          body: { ...position, checkin_radius_m: Number(radius), is_location_checkin_on: isOn },
        }),
      ),
    );
    if (done) onSaved(t("settings.location_saved"));
  }

  function useHere() {
    setNotice(null);
    if (!("geolocation" in navigator)) {
      setNotice(t("settings.location_unavailable"));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (place) => void save({ latitude: place.coords.latitude, longitude: place.coords.longitude }),
      () => setNotice(t("settings.location_denied")),
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  return (
    <Card id="location">
      <h2>{t("settings.location")}</h2>
      <p className="muted">{hasPlace ? t("settings.location_set") : t("settings.location_help")}</p>
      {notice && <Banner tone="warn">{notice}</Banner>}
      <FormError error={error} />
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
        <Button variant="primary" onClick={useHere} disabled={isBusy}>
          {t("settings.use_here")}
        </Button>
        {hasPlace && (
          <Button
            onClick={() =>
              void save({ latitude: settings.latitude, longitude: settings.longitude })
            }
            disabled={isBusy}
          >
            {t("settings.save_radius")}
          </Button>
        )}
      </div>
    </Card>
  );
}
