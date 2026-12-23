"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { gramsToKg, kgToGrams } from "./schedule-math";
import styles from "./training.module.css";

type Measurement = components["schemas"]["MeasurementOut"];
const SIZES = ["waist_mm", "chest_mm", "arm_mm", "hips_mm", "thigh_mm"] as const;
type Size = (typeof SIZES)[number];

const cmToMm = (text: string) => {
  const value = Number(text.replace(",", "."));
  return text.trim() && Number.isFinite(value) && value > 0 ? Math.round(value * 10) : null;
};
const mmToCm = (mm: number | null | undefined) => (mm ? String(mm / 10) : "");

/** APP-4: weight and body measurements, one entry a day, and the weight trend. */
export function Measurements() {
  const list = useApi(async () => unwrap(await api.GET("/api/v1/training/measurements")), []);
  const { isBusy, error, run } = useFormAction();
  const [day, setDay] = useState(todayIso());
  const [weight, setWeight] = useState("");
  const [sizes, setSizes] = useState<Record<Size, string>>({
    waist_mm: "",
    chest_mm: "",
    arm_mm: "",
    hips_mm: "",
    thigh_mm: "",
  });
  const [isSaved, setIsSaved] = useState(false);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setIsSaved(false);
    const body = {
      weight_g: kgToGrams(weight),
      ...Object.fromEntries(SIZES.map((size) => [size, cmToMm(sizes[size])])),
    };
    const saved = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/training/measurements/{measured_on}", {
          params: { path: { measured_on: day } },
          body,
        }),
      ),
    );
    if (saved) {
      setIsSaved(true);
      list.reload();
    }
  }

  return (
    <Card className="stack">
      <h2>{t("measure.title")}</h2>
      <StateView loadable={list}>{(entries) => <WeightTrend entries={entries} />}</StateView>
      <form className="stack" onSubmit={(event) => void save(event)}>
        <div className="grid-2">
          <TextField
            label={t("measure.date")}
            type="date"
            max={todayIso()}
            value={day}
            onChange={(event) => setDay(event.target.value)}
          />
          <TextField
            label={t("measure.weight")}
            inputMode="decimal"
            value={weight}
            onChange={(event) => setWeight(event.target.value)}
          />
          {SIZES.map((size) => (
            <TextField
              key={size}
              label={t(`measure.${size}`)}
              inputMode="decimal"
              value={sizes[size]}
              onChange={(event) => setSizes((all) => ({ ...all, [size]: event.target.value }))}
            />
          ))}
        </div>
        <FormError error={error} />
        {isSaved && <Banner tone="ok">{t("measure.saved")}</Banner>}
        <div>
          <Button type="submit" variant="primary" disabled={isBusy}>
            {t("measure.save")}
          </Button>
        </div>
      </form>
    </Card>
  );
}

const WIDTH = 320;
const HEIGHT = 120;
const PAD = 12;

/** The weight trend as a line, with every value also in a table for screen readers. */
function WeightTrend({ entries }: { entries: Measurement[] }) {
  const weights = entries.filter((entry) => entry.weight_g);
  if (!weights.length) return <p className="muted">{t("measure.none")}</p>;
  const values = weights.map((entry) => entry.weight_g ?? 0);
  const low = Math.min(...values);
  const span = Math.max(Math.max(...values) - low, 1000);
  const points = weights.map((entry, i) => ({
    x: weights.length === 1 ? WIDTH / 2 : PAD + (i / (weights.length - 1)) * (WIDTH - 2 * PAD),
    y: HEIGHT - PAD - (((entry.weight_g ?? 0) - low) / span) * (HEIGHT - 2 * PAD),
    entry,
  }));
  const latest = weights[weights.length - 1];
  return (
    <div className="stack">
      <p>
        {t("measure.latest", {
          kg: gramsToKg(latest.weight_g),
          date: formatDate(latest.measured_on),
        })}
        {weights.length > 1 &&
          ` · ${t("measure.change", { kg: gramsToKg(Math.abs((latest.weight_g ?? 0) - values[0])) || "0", sign: (latest.weight_g ?? 0) >= values[0] ? "+" : "−" })}`}
      </p>
      <svg className={styles.trend} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} aria-hidden="true">
        <polyline
          fill="none"
          stroke="var(--primary)"
          strokeWidth="2"
          strokeLinejoin="round"
          points={points.map((p) => `${p.x},${p.y}`).join(" ")}
        />
        {points.map((p) => (
          <circle
            key={p.entry.measured_on}
            cx={p.x}
            cy={p.y}
            r="5"
            fill="var(--primary)"
            stroke="var(--surface)"
            strokeWidth="2"
          >
            <title>{`${formatDate(p.entry.measured_on)}: ${gramsToKg(p.entry.weight_g)} kg`}</title>
          </circle>
        ))}
      </svg>
      <details>
        <summary>{t("measure.all_entries")}</summary>
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("measure.date")}</th>
              <th scope="col">{t("measure.weight")}</th>
              {SIZES.map((size) => (
                <th key={size} scope="col">
                  {t(`measure.${size}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.measured_on}>
                <td>{formatDate(entry.measured_on)}</td>
                <td>{gramsToKg(entry.weight_g)}</td>
                {SIZES.map((size) => (
                  <td key={size}>{mmToCm(entry[size])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}
