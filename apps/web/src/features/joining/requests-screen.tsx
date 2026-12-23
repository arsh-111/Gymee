"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { JoinCodeCard } from "./join-code-card";

type JoinRequest = components["schemas"]["JoinRequestOut"];
type Plan = components["schemas"]["PlanOut"];

/** USR-4: the owner approves or declines each code request and picks the plan. */
export function RequestsScreen() {
  const requests = useApi(async () => unwrap(await api.GET("/api/v1/join-requests")), []);
  const plans = useApi(async () => unwrap(await api.GET("/api/v1/plans")), []);
  return (
    <>
      <PageHeader title={t("requests.title")} subtitle={t("requests.subtitle")} />
      <div className="stack">
        <StateView
          loadable={requests}
          isEmpty={(list) => list.length === 0}
          empty={<p className="muted">{t("requests.none")}</p>}
        >
          {(list) => (
            <ul className="stack" aria-label={t("requests.title")}>
              {list.map((request) => (
                <li key={request.id}>
                  <RequestCard
                    request={request}
                    plans={(plans.data ?? []).filter((plan) => plan.can_be_chosen)}
                    onDecided={requests.reload}
                  />
                </li>
              ))}
            </ul>
          )}
        </StateView>
        <JoinCodeCard />
      </div>
    </>
  );
}

function RequestCard({
  request,
  plans,
  onDecided,
}: {
  request: JoinRequest;
  plans: Plan[];
  onDecided: () => void;
}) {
  const [planId, setPlanId] = useState("");
  const [startsOn, setStartsOn] = useState(todayIso());
  const { isBusy, error, run } = useFormAction();
  const chosenPlan = planId || plans[0]?.id || "";

  async function approve() {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/join-requests/{request_id}/approve", {
          params: { path: { request_id: request.id } },
          body: { plan_id: chosenPlan, starts_on: startsOn },
        }),
      ),
    );
    if (done) onDecided();
  }

  async function decline() {
    if (!window.confirm(t("requests.confirm_decline", { name: request.name }))) return;
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/join-requests/{request_id}/decline", {
          params: { path: { request_id: request.id } },
        }),
      ),
    );
    if (done) onDecided();
  }

  return (
    <Card className="stack">
      <div className="spread">
        <h2>{request.name}</h2>
        <span className="muted small">
          {t("join.expires", { date: formatDate(request.expires_at.slice(0, 10)) })}
        </span>
      </div>
      <p>
        {request.mobile}
        {request.date_of_birth &&
          ` · ${t("requests.born", { date: formatDate(request.date_of_birth) })}`}
        <br />
        <span className="muted small">{t(`requests.route_${request.route}`)}</span>
      </p>
      {plans.length === 0 ? (
        <Banner tone="warn">{t("add_member.no_plans")}</Banner>
      ) : (
        <div className="grid-2">
          <SelectField
            label={t("add_member.plan")}
            value={chosenPlan}
            onChange={(e) => setPlanId(e.target.value)}
            options={plans.map((plan) => ({ value: plan.id, label: plan.sentence }))}
          />
          <TextField
            label={t("add_member.starts_on")}
            type="date"
            value={startsOn}
            onChange={(e) => setStartsOn(e.target.value)}
            required
          />
        </div>
      )}
      <FormError error={error} />
      <div className="row">
        <Button
          variant="primary"
          onClick={() => void approve()}
          disabled={isBusy || !chosenPlan || !startsOn}
        >
          {t("requests.approve")}
        </Button>
        <Button variant="secondary" onClick={() => void decline()} disabled={isBusy}>
          {t("requests.decline")}
        </Button>
      </div>
    </Card>
  );
}
