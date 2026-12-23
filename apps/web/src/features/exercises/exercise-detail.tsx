"use client";

import dynamic from "next/dynamic";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { bodyPartLabel, equipmentLabel, levelLabel, muscleLabel } from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { StateView } from "@/components/ui/state-view";
import { ExerciseEntry } from "./exercise-list";
import type { MuscleId, WatchPart } from "./player/figure";
import type { Movement } from "./player/movement";
import styles from "./exercises.module.css";

type Content = components["schemas"]["ExerciseContent"];

// B10: the 3D code loads only on screens that show the figure.
const ExercisePlayer = dynamic(() => import("./player/exercise-player"), {
  ssr: false,
  loading: () => (
    <p role="status" className="muted">
      {t("exercise.loading_3d")}
    </p>
  ),
});

/** `/exercises/[slug]` (EXL-2 to EXL-6, EXL-11 to EXL-13): the figure performs the
 * exercise; the written steps work on their own when a phone cannot show 3D. */
export function ExerciseDetail({ slug }: { slug: string }) {
  const exercise = useApi(
    async () => unwrap(await api.GET("/api/v1/exercises/{slug}", { params: { path: { slug } } })),
    [slug],
  );
  return (
    <StateView loadable={exercise}>
      {(data) => (
        <>
          <PageHeader
            title={data.content.name}
            subtitle={`${bodyPartLabel(data.content.body_part)} · ${levelLabel(data.content.level)}`}
          />
          <div className={styles.layout}>
            <div className="stack">
              <ExercisePlayer
                // The API checks movements against the schema the player reads (content.py).
                movement={data.content.movement as unknown as Movement}
                mainMuscles={data.content.muscles_main as MuscleId[]}
                helperMuscles={data.content.muscles_helper as MuscleId[]}
                watchPart={data.content.watch_part as WatchPart}
                watchText={data.content.watch_text}
                mainLabel={muscleLabel(data.content.muscles_main[0])}
              />
              <p className={styles.credit}>{t("exercise.credit")}</p>
            </div>
            <ExerciseText content={data.content} />
          </div>
          {data.similar.length > 0 && (
            <section className="stack" aria-labelledby="similar-heading">
              <h2 id="similar-heading">{t("exercise.similar")}</h2>
              <ul className={styles.list}>
                {data.similar.map((entry) => (
                  <li key={entry.slug}>
                    <ExerciseEntry entry={entry} />
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </StateView>
  );
}

function ExerciseText({ content }: { content: Content }) {
  return (
    <div className="stack">
      <Card className="stack">
        <h2>{t("exercise.muscles")}</h2>
        <p>
          <strong>{t("exercise.main_muscles")}</strong>{" "}
          {content.muscles_main.map(muscleLabel).join(", ")}
        </p>
        {content.muscles_helper.length > 0 && (
          <p>
            <strong>{t("exercise.helper_muscles")}</strong>{" "}
            {content.muscles_helper.map(muscleLabel).join(", ")}
          </p>
        )}
        <p>
          <strong>{t("exercise.equipment")}</strong>{" "}
          {content.equipment.map(equipmentLabel).join(", ")}
        </p>
      </Card>
      <Card className="stack">
        <h2>{t("exercise.steps")}</h2>
        <ol className={styles.steps}>
          {content.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p>
          <strong>{t("exercise.feel")}</strong> {content.feel}
        </p>
        <p className={styles.watch}>
          <strong>{t("exercise.watch")}</strong> {content.watch_text}
        </p>
        <h3>{t("exercise.avoid")}</h3>
        <ul className="stack">
          {content.avoid.map((mistake) => (
            <li key={mistake}>{mistake}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
