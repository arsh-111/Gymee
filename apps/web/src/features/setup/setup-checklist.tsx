"use client";

import Link from "next/link";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { StateView } from "@/components/ui/state-view";
import styles from "./setup.module.css";

const STEPS = [
  { key: "profile", href: "/staff/settings#profile" },
  { key: "billing", href: "/staff/settings#billing" },
  { key: "plan", href: "/staff/plans" },
  { key: "location", href: "/staff/settings#location" },
] as const;

/** GYM-5: profile, billing and a first plan before members can be added. Location is
 * optional and only needed for location check-in. Hidden once every step is done. */
export function SetupChecklist() {
  const checklist = useApi(async () => unwrap(await api.GET("/api/v1/gym/setup-checklist")), []);
  return (
    <StateView loadable={checklist}>
      {(data) =>
        data.is_complete ? null : (
          <Card aria-labelledby="setup-title">
            <h2 id="setup-title">{t("setup.title")}</h2>
            <p className="muted">{data.can_add_members ? t("setup.ready") : t("setup.needed")}</p>
            <ol className={styles.steps}>
              {STEPS.map((step) => {
                const isDone = data.steps[step.key];
                return (
                  <li key={step.key} className={isDone ? styles.done : undefined}>
                    <span aria-hidden="true" className={styles.mark}>
                      {isDone ? "✓" : ""}
                    </span>
                    <Link href={step.href}>{t(`setup.step_${step.key}`)}</Link>
                    <span className="visually-hidden">
                      {isDone ? t("setup.done") : t("setup.to_do")}
                    </span>
                  </li>
                );
              })}
            </ol>
          </Card>
        )
      }
    </StateView>
  );
}
