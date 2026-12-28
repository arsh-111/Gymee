"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import {
  BODY_PARTS,
  LIBRARY_EQUIPMENT,
  bodyPartLabel,
  equipmentLabel,
  levelLabel,
  muscleLabel,
} from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { StateView } from "@/components/ui/state-view";
import { stillUrl } from "@/lib/still-url";
import styles from "./exercises.module.css";

type Summary = components["schemas"]["ExerciseSummary"];

function matches(entry: Summary, words: string, part: string, muscle: string, kit: string) {
  return (
    (!words || entry.name.toLowerCase().includes(words)) &&
    (!part || entry.body_part === part) &&
    (!muscle || [...entry.muscles_main, ...entry.muscles_helper].includes(muscle as never)) &&
    (!kit || entry.equipment.includes(kit as never))
  );
}

/** `/exercises` (EXL-1, EXL-6): the reviewed library, searched and filtered by body part,
 * muscle and equipment. The whole list is small, so it loads once and filters here. */
export function ExerciseList() {
  const library = useApi(async () => unwrap(await api.GET("/api/v1/exercises")), []);
  const [query, setQuery] = useState("");
  const [part, setPart] = useState("");
  const [muscle, setMuscle] = useState("");
  const [kit, setKit] = useState("");
  const muscles = useMemo(
    () => [...new Set((library.data ?? []).flatMap((e) => e.muscles_main))].sort(),
    [library.data],
  );

  return (
    <>
      <PageHeader title={t("exercise.title")} subtitle={t("exercise.subtitle")} />
      <div className="stack">
        <TextField
          label={t("exercise.search")}
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <div className={styles.filters} role="group" aria-label={t("exercise.body_part")}>
          {["", ...BODY_PARTS].map((value) => (
            <button
              key={value || "all"}
              type="button"
              className={styles.chip}
              aria-pressed={part === value}
              onClick={() => setPart(value)}
            >
              {value ? bodyPartLabel(value) : t("exercise.all")}
            </button>
          ))}
        </div>
        <div className="grid-tight">
          <SelectField
            label={t("exercise.muscle")}
            value={muscle}
            onChange={(event) => setMuscle(event.target.value)}
            options={[
              { value: "", label: t("exercise.any") },
              ...muscles.map((m) => ({ value: m, label: muscleLabel(m) })),
            ]}
          />
          <SelectField
            label={t("exercise.equipment")}
            value={kit}
            onChange={(event) => setKit(event.target.value)}
            options={[
              { value: "", label: t("exercise.any") },
              ...LIBRARY_EQUIPMENT.map((k) => ({ value: k, label: equipmentLabel(k) })),
            ]}
          />
        </div>
        <StateView
          loadable={library}
          isEmpty={(list) => list.length === 0}
          empty={<p className="muted">{t("exercise.none_yet")}</p>}
        >
          {(list) => {
            const shown = list.filter((e) =>
              matches(e, query.trim().toLowerCase(), part, muscle, kit),
            );
            if (!shown.length) return <p className="muted">{t("exercise.no_match")}</p>;
            return (
              <ul className={styles.list} aria-label={t("exercise.count", { count: shown.length })}>
                {shown.map((entry) => (
                  <li key={entry.slug}>
                    <ExerciseEntry entry={entry} />
                  </li>
                ))}
              </ul>
            );
          }}
        </StateView>
      </div>
    </>
  );
}

export function ExerciseEntry({ entry }: { entry: Summary }) {
  return (
    <Link href={`/exercises/view?slug=${entry.slug}`} className={styles.entry}>
      {/* Decorative: the name beside it says what it shows. A plain img: small files in /public. */}
      {/* eslint-disable-next-line @next/next/no-img-element -- see above */}
      <img
        className={styles.entryStill}
        src={stillUrl(entry.slug)}
        alt=""
        width={64}
        height={80}
        loading="lazy"
        onError={(event) => (event.currentTarget.style.visibility = "hidden")}
      />
      <span className={styles.entryName}>{entry.name}</span>
      <span className="muted small">{entry.muscles_main.map(muscleLabel).join(", ")}</span>
      <ul className={styles.facts}>
        <li className={styles.fact}>{bodyPartLabel(entry.body_part)}</li>
        <li className={styles.fact}>{levelLabel(entry.level)}</li>
        {entry.equipment.map((kind) => (
          <li key={kind} className={styles.fact}>
            {equipmentLabel(kind)}
          </li>
        ))}
      </ul>
    </Link>
  );
}
