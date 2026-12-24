"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import type { Share } from "./labels";
import { ShareChoices } from "./share-choices";
import { TrainerFacts } from "./trainer-requests";

type OwnEngagement = components["schemas"]["OwnEngagement"];

/** Account (USR-14): the current trainer, what they see, changed at any time, and a way
 * to stop. Shows only to a member of the chosen gym. */
export function MyTrainer() {
  const { activeGym } = useSession();
  const isMember = activeGym?.roles.includes("member") ?? false;
  const engagements = useApi(
    async () => unwrap(await api.GET("/api/v1/me/engagements")),
    [activeGym?.gym_id],
    { enabled: isMember },
  );
  if (!isMember || !engagements.data) return null;
  const current = engagements.data.find((row) => row.status === "active");
  return (
    <Card className="stack">
      <h2>{t("coaching.my_trainer")}</h2>
      {current ? (
        <CurrentTrainer key={current.version} engagement={current} onChanged={engagements.reload} />
      ) : (
        <p className="muted">{t("coaching.no_trainer")}</p>
      )}
    </Card>
  );
}

function CurrentTrainer({
  engagement,
  onChanged,
}: {
  engagement: OwnEngagement;
  onChanged: () => void;
}) {
  const [shares, setShares] = useState<Share[]>(engagement.shares);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const path = { params: { path: { engagement_id: engagement.id } } };
  const name = engagement.trainer.name;

  async function save() {
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/engagements/{engagement_id}/shares", { ...path, body: { shares } }),
      ),
    );
    if (done) setNotice(t("coaching.shares_saved"));
  }

  async function stop() {
    if (!window.confirm(t("coaching.confirm_stop", { name }))) return;
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/engagements/{engagement_id}/end", path)),
    );
    if (done) onChanged();
  }

  return (
    <>
      <TrainerFacts trainer={engagement.trainer} />
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <ShareChoices trainerName={name} value={shares} onChange={setShares} />
      <div className="row">
        <Button variant="primary" disabled={isBusy} onClick={() => void save()}>
          {t("coaching.save_shares")}
        </Button>
        <Button variant="danger" disabled={isBusy} onClick={() => void stop()}>
          {t("coaching.stop", { name })}
        </Button>
      </div>
    </>
  );
}
