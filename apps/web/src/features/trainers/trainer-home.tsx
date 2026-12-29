"use client";

import { useState } from "react";
import Link from "next/link";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { StatusBadge } from "@/components/ui/status-badge";
import { progressText } from "./labels";
import { missingText } from "./trainer-profile";
import styles from "./trainers.module.css";

/** `/trainer` (TRN-3, TRN-12): trainees with done and missed, requests waiting for an
 * answer, and the member list by name to ask someone new. */
export function TrainerHome() {
  const profile = useApi(async () => unwrap(await api.GET("/api/v1/me/trainer-profile")), []);
  const engagements = useApi(async () => unwrap(await api.GET("/api/v1/engagements")), []);
  const { error, run } = useFormAction();

  async function withdraw(engagementId: string) {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/engagements/{engagement_id}/end", {
          params: { path: { engagement_id: engagementId } },
        }),
      ),
    );
    if (done) engagements.reload();
  }

  const isReady = profile.data?.status === "active";
  return (
    <>
      <PageHeader title={t("trainer.home_title")} subtitle={t("trainer.home_subtitle")} />
      <div className="stack">
        {profile.data && !isReady && (
          <Banner tone="warn">
            {t("trainer.finish_profile")} {missingText(profile.data.missing)}{" "}
            <Link href="/trainer/profile">{t("trainer.finish_link")}</Link>
          </Banner>
        )}
        <FormError error={error} />
        <StateView loadable={engagements}>
          {(rows) => {
            const trainees = rows.filter((row) => row.status === "active");
            const waiting = rows.filter((row) => row.status === "proposed");
            return (
              <>
                <Card className="stack">
                  <h2>{t("trainer.trainees_title")}</h2>
                  {trainees.length === 0 ? (
                    <p className="muted">{t("trainer.no_trainees")}</p>
                  ) : (
                    <ul className={styles.list}>
                      {trainees.map((row) => (
                        <li key={row.id} className={styles.row}>
                          <span className={styles.rowMain}>
                            <Link href={`/trainer/trainees/view?id=${row.id}`}>
                              {row.member_name}
                            </Link>
                            {row.progress && (
                              <span className="muted small">{progressText(row.progress)}</span>
                            )}
                            {/* TRN-4: the training fee only; the gym fee is never shown here. */}
                            {row.fee_status && (
                              <span>
                                <StatusBadge status={row.fee_status} />
                              </span>
                            )}
                          </span>
                          <ButtonLink href={`/trainer/trainees/view?id=${row.id}`}>
                            {t("trainer.open")}
                          </ButtonLink>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
                {waiting.length > 0 && (
                  <Card className="stack">
                    <h2>{t("trainer.requests_title")}</h2>
                    <ul className={styles.list}>
                      {waiting.map((row) => (
                        <li key={row.id} className={styles.row}>
                          <span>{row.member_name}</span>
                          <Button variant="ghost" onClick={() => void withdraw(row.id)}>
                            {t("trainer.withdraw")}
                          </Button>
                        </li>
                      ))}
                    </ul>
                  </Card>
                )}
              </>
            );
          }}
        </StateView>
        {isReady && <FindMember onAsked={engagements.reload} />}
      </div>
    </>
  );
}

/** TRN-3: names only, so the trainer learns nothing more before a member accepts. */
function FindMember({ onAsked }: { onAsked: () => void }) {
  const [query, setQuery] = useState("");
  const people = useApi(
    async () => unwrap(await api.GET("/api/v1/trainer/members", { params: { query: { query } } })),
    [query],
  );
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function ask(memberId: string, name: string) {
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/engagements", { body: { member_id: memberId } })),
    );
    if (!done) return;
    setNotice(t("trainer.asked_notice", { name }));
    people.reload();
    onAsked();
  }

  return (
    <Card className="stack">
      <h2>{t("trainer.find_title")}</h2>
      <p className="muted small">{t("trainer.find_hint")}</p>
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <TextField
        label={t("trainer.search")}
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <StateView
        loadable={people}
        isEmpty={(rows) => rows.length === 0}
        empty={<p className="muted">{t("trainer.no_matches")}</p>}
      >
        {(rows) => (
          <ul className={styles.list}>
            {rows.map((person) => (
              <li key={person.member_id} className={styles.row}>
                <span>{person.name}</span>
                {person.state === "active" ? (
                  <span className="muted small">{t("trainer.training")}</span>
                ) : person.state === "proposed" ? (
                  <span className="muted small">{t("trainer.asked")}</span>
                ) : !person.has_account ? (
                  <span className="muted small">{t("trainer.no_account")}</span>
                ) : (
                  <Button disabled={isBusy} onClick={() => void ask(person.member_id, person.name)}>
                    {t("trainer.ask")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </StateView>
    </Card>
  );
}
