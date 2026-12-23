"use client";

import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

/** USR-9: until the five questions are answered, home asks for them. */
export function TrainingPrompt() {
  const profile = useApi(async () => unwrap(await api.GET("/api/v1/training/profile")), []);
  if (profile.data !== null) return null;
  return (
    <Card className="stack">
      <h2>{t("questions.prompt_title")}</h2>
      <p className="muted">{t("questions.prompt_body")}</p>
      <div>
        <ButtonLink href="/start" variant="primary">
          {t("questions.prompt_start")}
        </ButtonLink>
      </div>
    </Card>
  );
}
