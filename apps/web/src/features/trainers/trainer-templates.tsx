"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { targetsText, weekdayLabel } from "./labels";
import styles from "./trainers.module.css";

type Template = components["schemas"]["AssignmentTemplateOut"];
type Trainee = components["schemas"]["TraineeRow"];

/** `/trainer/templates` (TRN-13): a saved set of exercises, given to several trainees
 * at once. Templates are saved from the assign form. */
export function TrainerTemplates() {
  const templates = useApi(async () => unwrap(await api.GET("/api/v1/assignment-templates")), []);
  const engagements = useApi(async () => unwrap(await api.GET("/api/v1/engagements")), []);
  const trainees = (engagements.data ?? []).filter((row) => row.status === "active");
  return (
    <>
      <PageHeader title={t("trainer.templates_title")} subtitle={t("trainer.templates_subtitle")} />
      <StateView
        loadable={templates}
        isEmpty={(rows) => rows.length === 0}
        empty={<p>{t("trainer.no_templates")}</p>}
      >
        {(rows) => (
          <div className="stack">
            {rows.map((template) => (
              <TemplateCard
                key={template.id}
                template={template}
                trainees={trainees}
                onDeleted={templates.reload}
              />
            ))}
          </div>
        )}
      </StateView>
    </>
  );
}

function TemplateCard({
  template,
  trainees,
  onDeleted,
}: {
  template: Template;
  trainees: Trainee[];
  onDeleted: () => void;
}) {
  const [chosen, setChosen] = useState<string[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const path = { params: { path: { template_id: template.id } } };

  async function give() {
    const result = await run(async () =>
      unwrap(
        await api.POST("/api/v1/assignment-templates/{template_id}/assign", {
          ...path,
          body: { engagement_ids: chosen },
        }),
      ),
    );
    if (!result) return;
    setNotice(t("trainer.template_assigned", result));
    setChosen([]);
  }

  async function remove() {
    if (!window.confirm(t("trainer.confirm_delete", { name: template.name }))) return;
    const done = await run(async () =>
      unwrap(await api.DELETE("/api/v1/assignment-templates/{template_id}", path)),
    );
    if (done !== undefined) onDeleted();
  }

  return (
    <Card className="stack">
      <div className="spread">
        <h2>{template.name}</h2>
        <Button variant="ghost" onClick={() => void remove()}>
          {t("trainer.delete")}
        </Button>
      </div>
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <ul className={styles.list}>
        {template.items.map((item, index) => (
          <li key={`${item.exercise}-${index}`} className={styles.row}>
            <span>{item.exercise_name}</span>
            <span className="muted small">
              {weekdayLabel(item.weekday)} · {targetsText(item)}
            </span>
          </li>
        ))}
      </ul>
      {trainees.length === 0 ? (
        <p className="muted small">{t("trainer.no_active_trainees")}</p>
      ) : (
        <fieldset className={styles.choices}>
          <legend className={styles.legend}>{t("trainer.assign_to")}</legend>
          {trainees.map((row) => (
            <CheckboxField
              key={row.id}
              label={row.member_name}
              checked={chosen.includes(row.id)}
              onChange={(e) =>
                setChosen(
                  e.target.checked ? [...chosen, row.id] : chosen.filter((id) => id !== row.id),
                )
              }
            />
          ))}
          <div>
            <Button
              variant="primary"
              disabled={isBusy || chosen.length === 0}
              onClick={() => void give()}
            >
              {t("trainer.assign_template")}
            </Button>
          </div>
        </fieldset>
      )}
    </Card>
  );
}
