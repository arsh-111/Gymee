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
import type { Share, TrainerPublic } from "./labels";
import { ShareChoices } from "./share-choices";
import styles from "./trainers.module.css";

type OwnEngagement = components["schemas"]["OwnEngagement"];

/** Member home (TRN-3, USR-14): a trainer's request, with who they are and what the
 * member lets them see. Nothing shows when there is no request. */
export function TrainerRequests() {
  const { activeGym } = useSession();
  const engagements = useApi(
    async () => unwrap(await api.GET("/api/v1/me/engagements")),
    [activeGym?.gym_id],
  );
  const [notice, setNotice] = useState<string | null>(null);
  const requests = (engagements.data ?? []).filter((row) => row.status === "proposed");
  if (!requests.length) return notice ? <Banner tone="ok">{notice}</Banner> : null;
  return (
    <>
      {notice && <Banner tone="ok">{notice}</Banner>}
      {requests.map((request) => (
        <RequestCard
          key={request.id}
          request={request}
          onDecided={(message) => {
            setNotice(message);
            engagements.reload();
          }}
        />
      ))}
    </>
  );
}

export function TrainerFacts({ trainer }: { trainer: TrainerPublic }) {
  return (
    <div className={styles.person}>
      {trainer.photo_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- a short-lived signed link
        <img className={styles.photo} src={trainer.photo_url} alt={trainer.name} />
      ) : (
        <span className={styles.photo} aria-hidden />
      )}
      <div>
        <strong>{trainer.name}</strong> · {trainer.speciality}
        <ul className={styles.facts}>
          {trainer.experience_years !== null && (
            <li>{t("coaching.experience", { years: trainer.experience_years })}</li>
          )}
          {trainer.languages.length > 0 && (
            <li>{t("coaching.languages", { languages: trainer.languages.join(", ") })}</li>
          )}
          {trainer.available_hours && (
            <li>{t("coaching.hours", { hours: trainer.available_hours })}</li>
          )}
        </ul>
        {trainer.introduction && <p>{trainer.introduction}</p>}
      </div>
    </div>
  );
}

function RequestCard({
  request,
  onDecided,
}: {
  request: OwnEngagement;
  onDecided: (message: string | null) => void;
}) {
  // USR-14: nothing is ticked beforehand, because consent is the person's own act.
  const [shares, setShares] = useState<Share[]>([]);
  const { isBusy, error, run } = useFormAction();
  const path = { params: { path: { engagement_id: request.id } } };
  const name = request.trainer.name;

  async function accept() {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/engagements/{engagement_id}/accept", { ...path, body: { shares } }),
      ),
    );
    if (done) onDecided(t("coaching.accepted", { name }));
  }

  async function decline() {
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/engagements/{engagement_id}/decline", path)),
    );
    if (done) onDecided(null);
  }

  return (
    <Card className="stack">
      <h2>{t("coaching.request_title", { name })}</h2>
      <TrainerFacts trainer={request.trainer} />
      <FormError error={error} />
      <ShareChoices trainerName={name} value={shares} onChange={setShares} />
      <div className="row">
        <Button disabled={isBusy} onClick={() => void accept()}>
          {t("coaching.accept")}
        </Button>
        <Button disabled={isBusy} onClick={() => void decline()}>
          {t("coaching.decline")}
        </Button>
      </div>
    </Card>
  );
}
