"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import type { components } from "@gymee/api-client";
import { api, setActiveGymId, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { reloadTo } from "@/lib/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { OwnRequests } from "./own-requests";

type CodedGym = components["schemas"]["CodedGymOut"];
type JoinResult = components["schemas"]["JoinResult"];

/** USR-3: find the gym by its code, confirm its name and city, then ask to join.
 * A code from the gym's link or poster arrives as ?code= and is sent as route 'link'. */
export function JoinScreen() {
  const params = useSearchParams();
  const linkCode = params.get("code") ?? "";
  const [code, setCode] = useState(linkCode);
  const [gym, setGym] = useState<CodedGym | null>(null);
  const [shareBirthDate, setShareBirthDate] = useState(false);
  const [result, setResult] = useState<JoinResult | null>(null);
  const [requestsVersion, setRequestsVersion] = useState(0);
  const { isBusy, error, run } = useFormAction();

  async function find(event: React.FormEvent) {
    event.preventDefault();
    const found = await run(async () =>
      unwrap(await api.POST("/api/v1/gyms/lookup-code", { body: { code } })),
    );
    if (found) setGym(found);
  }

  async function send() {
    const sent = await run(async () =>
      unwrap(
        await api.POST("/api/v1/join-requests", {
          body: {
            code,
            route: linkCode && code === linkCode ? "link" : "code",
            share_date_of_birth: shareBirthDate,
          },
        }),
      ),
    );
    if (!sent) return;
    setResult(sent);
    setRequestsVersion((version) => version + 1);
  }

  function openGym() {
    // The new gym shows up in /me; the session picks it on the full reload.
    setActiveGymId(null);
    reloadTo("/home");
  }

  return (
    <>
      <PageHeader title={t("join.title")} subtitle={t("join.subtitle")} />
      <div className="stack">
        {result ? (
          <Card className="stack">
            {result.status === "joined" ? (
              <>
                <Banner tone="ok">{t("join.joined", { gym: result.gym_name })}</Banner>
                <div>
                  <Button variant="primary" onClick={openGym}>
                    {t("join.open_gym")}
                  </Button>
                </div>
              </>
            ) : (
              <Banner tone="ok">
                {t("join.waiting", { gym: result.gym_name, city: result.gym_city })}
              </Banner>
            )}
          </Card>
        ) : gym ? (
          <Card className="stack">
            <h2>{t("join.confirm_title")}</h2>
            <p>
              <strong>{gym.name}</strong>
              <br />
              {t("join.place", { city: gym.city, state: gym.state })}
            </p>
            <p className="muted">{t("join.shared_always")}</p>
            <CheckboxField
              label={t("join.share_birth_date")}
              checked={shareBirthDate}
              onChange={(e) => setShareBirthDate(e.target.checked)}
            />
            <FormError error={error} />
            <div className="row">
              <Button variant="primary" onClick={() => void send()} disabled={isBusy}>
                {isBusy ? t("common.saving") : t("join.send")}
              </Button>
              <Button variant="secondary" onClick={() => setGym(null)} disabled={isBusy}>
                {t("join.not_my_gym")}
              </Button>
            </div>
          </Card>
        ) : (
          <Card>
            <form className="stack" onSubmit={find} noValidate>
              <TextField
                label={t("join.code")}
                hint={t("join.code_hint")}
                value={code}
                onChange={(e) => setCode(e.target.value)}
                autoComplete="off"
                autoCapitalize="characters"
                required
              />
              <FormError error={error} />
              <div>
                <Button type="submit" variant="primary" disabled={isBusy || !code.trim()}>
                  {t("join.find")}
                </Button>
              </div>
            </form>
          </Card>
        )}
        <OwnRequests key={requestsVersion} />
      </div>
    </>
  );
}
