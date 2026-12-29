"use client";

import { useState } from "react";
import Link from "next/link";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, TextField } from "@/components/ui/field";
import { FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { type Assignment, targetsText } from "./labels";
import styles from "./trainers.module.css";

/** `/plan` (APP-5, TRN-12, EXL-7): items from trainers, first, with a tick and a comment.
 * Exercises open their animation. Kept after an engagement ends; nothing shows if there
 * were never any. */
export function TrainerItems() {
  const items = useApi(async () => unwrap(await api.GET("/api/v1/me/assignments")), []);
  if (!items.data?.items.length) return null;
  return (
    <Card className="stack">
      <div className="spread">
        <h2>{t("coaching.items_title")}</h2>
        <span className="muted small">{t("coaching.items_progress", items.data.progress)}</span>
      </div>
      <ul className={styles.list}>
        {items.data.items.map((item) => (
          <ItemRow key={item.id} item={item} onChanged={items.reload} />
        ))}
      </ul>
    </Card>
  );
}

function ItemRow({ item, onChanged }: { item: Assignment; onChanged: () => void }) {
  const [comment, setComment] = useState(item.comment ?? "");
  // Shown at once on a phone; put back if the server refuses.
  const [isDone, setIsDone] = useState(item.state === "done");
  const [isSent, setIsSent] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const label = item.exercise_name ?? item.title ?? "";

  async function check(nextDone: boolean, withComment: boolean) {
    setIsDone(nextDone);
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/assignments/{assignment_id}/check", {
          params: { path: { assignment_id: item.id } },
          body: { is_done: nextDone, comment: withComment ? comment : null },
        }),
      ),
    );
    if (!done) {
      setIsDone(item.state === "done");
      return;
    }
    setIsSent(withComment);
    onChanged();
  }

  return (
    <li className={styles.row}>
      <span className={styles.rowMain}>
        <span>
          <span className={`${styles.chip} ${styles[item.state]}`}>
            {t(`coaching.state_${item.state}`)}
          </span>{" "}
          {item.exercise ? (
            <Link
              href={`/exercises/view?slug=${item.exercise}`}
              aria-label={`${label}: ${t("coaching.watch")}`}
            >
              {label}
            </Link>
          ) : (
            label
          )}
        </span>
        <span className="muted small">
          {t("coaching.due", { date: formatDate(item.due_on) })}
          {item.exercise && ` · ${targetsText(item)}`}
          {` · ${item.trainer_name}`}
          {item.note && ` · ${item.note}`}
        </span>
        <FormError error={error} />
        <div className="field-row">
          <TextField
            label={t("coaching.comment")}
            value={comment}
            onChange={(e) => {
              setComment(e.target.value);
              setIsSent(false);
            }}
          />
          <Button
            variant="ghost"
            disabled={isBusy || !comment.trim() || comment === (item.comment ?? "")}
            onClick={() => void check(isDone, true)}
          >
            {isSent ? t("coaching.comment_saved") : t("coaching.save_comment")}
          </Button>
        </div>
      </span>
      <CheckboxField
        label={t("coaching.mark_done")}
        checked={isDone}
        disabled={isBusy}
        onChange={(e) => void check(e.target.checked, false)}
      />
    </li>
  );
}
