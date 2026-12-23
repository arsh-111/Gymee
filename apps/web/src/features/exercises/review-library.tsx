"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { bodyPartLabel, levelLabel, muscleLabel } from "@/lib/exercise-labels";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import type { MuscleId, WatchPart } from "./player/figure";
import type { Movement } from "./player/movement";
import styles from "./exercises.module.css";

type Waiting = components["schemas"]["ReviewExercise"];
type Template = components["schemas"]["TemplateOut"];

const ExercisePlayer = dynamic(() => import("./player/exercise-player"), { ssr: false });

/** EXL-8: what waits for a qualified trainer. Reviewers approve; the platform
 * administrator sees the same list and corrects content (EXL-9) but cannot approve.
 * The server checks both roles again. */
export function ReviewLibrary() {
  const { me } = useSession();
  const library = useApi(async () => unwrap(await api.GET("/api/v1/review/library")), []);
  const canApprove = Boolean(me.data?.is_exercise_reviewer);
  const canCorrect = Boolean(me.data?.is_platform_admin);
  return (
    <>
      <PageHeader
        title={t("review.title")}
        subtitle={canApprove ? t("review.subtitle_reviewer") : t("review.subtitle_admin")}
      />
      <StateView loadable={library}>
        {(data) => (
          <div className="stack">
            {canCorrect && (
              <p>
                <Link href="/platform/exercises/new">{t("review.add_exercise")}</Link>
              </p>
            )}
            <h2>{t("review.exercises", { count: data.exercises.length })}</h2>
            {data.exercises.length === 0 && <p className="muted">{t("review.nothing")}</p>}
            {data.exercises.map((entry) => (
              <WaitingExercise
                key={entry.slug}
                entry={entry}
                canApprove={canApprove}
                canCorrect={canCorrect}
                onApproved={library.reload}
              />
            ))}
            <h2>{t("review.templates", { count: data.templates.length })}</h2>
            {data.templates.length === 0 && <p className="muted">{t("review.nothing")}</p>}
            {data.templates.map((template) => (
              <WaitingTemplate
                key={template.slug}
                template={template}
                canApprove={canApprove}
                onApproved={library.reload}
              />
            ))}
          </div>
        )}
      </StateView>
    </>
  );
}

function WaitingExercise({
  entry,
  canApprove,
  canCorrect,
  onApproved,
}: {
  entry: Waiting;
  canApprove: boolean;
  canCorrect: boolean;
  onApproved: () => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const { content } = entry;

  async function approve() {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/review/exercises/{slug}/approve", {
          params: { path: { slug: entry.slug } },
        }),
      ),
    );
    if (done) onApproved();
  }

  return (
    <Card className="stack">
      <div className="spread">
        <h3>{content.name}</h3>
        <span className="muted small">
          {entry.is_correction ? t("review.correction") : t("review.new")} ·{" "}
          {bodyPartLabel(content.body_part)} · {levelLabel(content.level)}
        </span>
      </div>
      <p className="small">
        {t("exercise.main_muscles")} {content.muscles_main.map(muscleLabel).join(", ")}
      </p>
      {isOpen && (
        <>
          <ExercisePlayer
            movement={content.movement as unknown as Movement}
            mainMuscles={content.muscles_main as MuscleId[]}
            helperMuscles={content.muscles_helper as MuscleId[]}
            watchPart={content.watch_part as WatchPart}
            watchText={content.watch_text}
            mainLabel={muscleLabel(content.muscles_main[0])}
          />
          <ol className={styles.steps}>
            {content.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <p>
            <strong>{t("exercise.feel")}</strong> {content.feel}
          </p>
          <p className={styles.watch}>{content.watch_text}</p>
          <ul>
            {content.avoid.map((mistake) => (
              <li key={mistake}>{mistake}</li>
            ))}
          </ul>
        </>
      )}
      <FormError error={error} />
      <div className="row">
        <Button onClick={() => setIsOpen((open) => !open)}>
          {isOpen ? t("review.hide") : t("review.check")}
        </Button>
        {canApprove && (
          <Button variant="primary" disabled={isBusy} onClick={() => void approve()}>
            {t("review.approve")}
          </Button>
        )}
        {canCorrect && (
          <Link href={`/platform/exercises/${entry.slug}`}>{t("review.correct")}</Link>
        )}
      </div>
    </Card>
  );
}

function WaitingTemplate({
  template,
  canApprove,
  onApproved,
}: {
  template: Template;
  canApprove: boolean;
  onApproved: () => void;
}) {
  const { isBusy, error, run } = useFormAction();
  async function approve() {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/review/templates/{slug}/approve", {
          params: { path: { slug: template.slug } },
        }),
      ),
    );
    if (done) onApproved();
  }
  return (
    <Card className="stack">
      <h3>{template.name}</h3>
      <p className="muted">{template.description}</p>
      <ul className="stack">
        {template.days.map((day) => (
          <li key={day.name}>
            <strong>{day.name}:</strong>{" "}
            {day.slots.map((slot) => t(`library.pattern_${slot}`)).join(", ")}
          </li>
        ))}
      </ul>
      <FormError error={error} />
      {canApprove && (
        <div>
          <Button variant="primary" disabled={isBusy} onClick={() => void approve()}>
            {t("review.approve")}
          </Button>
        </div>
      )}
    </Card>
  );
}

/** EXL-9: the platform administrator adds or corrects an exercise as data, checked by
 * the server against the library schema. An approved exercise keeps its approved
 * version until a trainer approves the correction. */
export function CorrectExercise({ slug }: { slug: string }) {
  const isNew = slug === "new";
  const current = useApi(async () => {
    if (isNew) return null;
    const waiting = unwrap(await api.GET("/api/v1/review/library")).exercises.find(
      (e) => e.slug === slug,
    );
    if (waiting) return waiting.content;
    return unwrap(await api.GET("/api/v1/exercises/{slug}", { params: { path: { slug } } }))
      .content;
  }, [slug]);
  return (
    <>
      <PageHeader title={isNew ? t("review.add_exercise") : t("review.correct_title", { slug })} />
      <StateView loadable={current}>
        {(content) => <CorrectionForm initialSlug={isNew ? "" : slug} initial={content} />}
      </StateView>
    </>
  );
}

function CorrectionForm({ initialSlug, initial }: { initialSlug: string; initial: unknown }) {
  const [slug, setSlug] = useState(initialSlug);
  const [text, setText] = useState(initial ? JSON.stringify(initial, null, 2) : "{}");
  const [problem, setProblem] = useState("");
  const [result, setResult] = useState("");
  const { isBusy, error, run } = useFormAction();

  async function save() {
    setProblem("");
    setResult("");
    let content: components["schemas"]["ExerciseContent"];
    try {
      content = JSON.parse(text) as components["schemas"]["ExerciseContent"];
    } catch {
      setProblem(t("review.bad_json"));
      return;
    }
    const saved = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/platform/exercises/{slug}", {
          params: { path: { slug } },
          body: { content },
        }),
      ),
    );
    if (saved)
      setResult(saved.is_correction ? t("review.saved_correction") : t("review.saved_waiting"));
  }

  return (
    <Card className="stack">
      <label className="stack">
        <span>{t("review.slug")}</span>
        <input
          className={styles.slug}
          value={slug}
          pattern="[a-z0-9-]+"
          onChange={(event) => setSlug(event.target.value.trim())}
        />
      </label>
      <label className="stack">
        <span>{t("review.content")}</span>
        <textarea
          className={styles.json}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      {problem && <p role="alert">{problem}</p>}
      <FormError error={error} />
      {result && <p role="status">{result}</p>}
      <div>
        <Button variant="primary" disabled={isBusy || !slug} onClick={() => void save()}>
          {t("review.save")}
        </Button>
      </div>
    </Card>
  );
}
