"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees, parseRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import styles from "./plans.module.css";

type Plan = components["schemas"]["PlanOut"];

/** MEM-3, MEM-12 to MEM-14. Only the owner changes fees; everyone else sees offered,
 * priced plans. Re-read every 30 s so a saved fee shows within a minute. */
export function PlansScreen() {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const plans = useApi(async () => unwrap(await api.GET("/api/v1/plans")), [], {
    refreshMs: 30_000,
  });
  const [editing, setEditing] = useState<Plan | "new" | null>(null);
  const [historyOf, setHistoryOf] = useState<Plan | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  return (
    <>
      <PageHeader
        title={t("plans.title")}
        subtitle={isOwner ? t("plans.subtitle_owner") : t("plans.subtitle_staff")}
        action={
          isOwner && (
            <Button variant="primary" onClick={() => setEditing("new")}>
              {t("plans.add")}
            </Button>
          )
        }
      />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <StateView
          loadable={plans}
          isEmpty={(data) => data.length === 0}
          empty={<p>{isOwner ? t("plans.empty_owner") : t("plans.empty_staff")}</p>}
        >
          {(data) => (
            <div className={styles.grid}>
              {data.map((plan) => (
                <PlanCard
                  key={plan.id}
                  plan={plan}
                  isOwner={isOwner}
                  onEdit={() => setEditing(plan)}
                  onHistory={() => setHistoryOf(plan)}
                  onChanged={(message) => {
                    setNotice(message);
                    plans.reload();
                  }}
                />
              ))}
            </div>
          )}
        </StateView>
      </div>
      {editing && (
        <PlanDialog
          plan={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setNotice(t("plans.saved"));
            plans.reload();
          }}
        />
      )}
      {historyOf && <HistoryDialog plan={historyOf} onClose={() => setHistoryOf(null)} />}
    </>
  );
}

function PlanCard({
  plan,
  isOwner,
  onEdit,
  onHistory,
  onChanged,
}: {
  plan: Plan;
  isOwner: boolean;
  onEdit: () => void;
  onHistory: () => void;
  onChanged: (message: string) => void;
}) {
  const { isBusy, error, run } = useFormAction();

  async function toggleOffered() {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/plans/{plan_id}/offer", {
          params: { path: { plan_id: plan.id } },
          body: { is_offered: !plan.is_offered },
        }),
      ),
    );
    if (done) onChanged(plan.is_offered ? t("plans.stopped") : t("plans.offered"));
  }

  return (
    <Card as="article" aria-label={plan.name}>
      <div className="spread">
        <h2 className={styles.name}>{plan.name}</h2>
        {!plan.is_offered && <span className="muted small">{t("plans.not_offered")}</span>}
      </div>
      <p className={styles.price}>
        {plan.price_paise === null ? t("plans.no_fee") : formatRupees(plan.price_paise)}
      </p>
      {plan.price_paise === null ? (
        <p className="muted small">{t("plans.no_fee_help")}</p>
      ) : (
        <p className="muted small">{plan.sentence}</p>
      )}
      {plan.joining_fee_paise > 0 && (
        <p className="small">
          {t("plans.joining_fee", { amount: formatRupees(plan.joining_fee_paise) })}
        </p>
      )}
      <FormError error={error} />
      {isOwner && (
        <div className="row">
          <Button variant="primary" onClick={onEdit}>
            {plan.price_paise === null ? t("plans.set_fee") : t("plans.change")}
          </Button>
          <Button variant="ghost" onClick={toggleOffered} disabled={isBusy}>
            {plan.is_offered ? t("plans.stop") : t("plans.offer")}
          </Button>
          <Button variant="ghost" onClick={onHistory}>
            {t("plans.history")}
          </Button>
        </div>
      )}
    </Card>
  );
}

function PlanDialog({
  plan,
  onClose,
  onSaved,
}: {
  plan: Plan | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [months, setMonths] = useState(String(plan?.length_months ?? 1));
  const [price, setPrice] = useState(
    plan?.price_paise != null ? String(plan.price_paise / 100) : "",
  );
  const [joining, setJoining] = useState(
    plan && plan.joining_fee_paise > 0 ? String(plan.joining_fee_paise / 100) : "",
  );
  const { isBusy, error, run } = useFormAction();
  const pricePaise = parseRupees(price);
  const joiningPaise = joining.trim() === "" ? 0 : parseRupees(joining);
  const monthCount = Number(months);
  const isValid = pricePaise !== null && pricePaise > 0 && joiningPaise !== null && monthCount >= 1;

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!isValid) return;
    const body = {
      name: null,
      length_months: monthCount,
      price_paise: pricePaise,
      joining_fee_paise: joiningPaise ?? 0,
    };
    const done = await run(async () =>
      plan
        ? unwrap(
            await api.PUT("/api/v1/plans/{plan_id}", {
              params: { path: { plan_id: plan.id } },
              body,
            }),
          )
        : unwrap(await api.POST("/api/v1/plans", { body })),
    );
    if (done) onSaved();
  }

  return (
    <Dialog open onClose={onClose} title={plan ? t("plans.change_title") : t("plans.add_title")}>
      <form onSubmit={save} className="stack" noValidate>
        <TextField
          label={t("plans.months")}
          type="number"
          min={1}
          max={36}
          value={months}
          onChange={(e) => setMonths(e.target.value)}
          required
        />
        <TextField
          label={t("plans.price")}
          inputMode="decimal"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
          error={price && pricePaise === null ? t("plans.price_invalid") : null}
          required
        />
        <TextField
          label={t("plans.joining")}
          hint={t("settings.optional")}
          inputMode="decimal"
          value={joining}
          onChange={(e) => setJoining(e.target.value)}
          error={joining && joiningPaise === null ? t("plans.price_invalid") : null}
        />
        {isValid && (
          <Banner tone="ok">
            {/* Same words as the server's sentence, so the check matches what members see. */}
            {monthCount === 1
              ? t("plans.check_sentence_one", { amount: formatRupees(pricePaise) })
              : t("plans.check_sentence", { amount: formatRupees(pricePaise), months: monthCount })}
          </Banner>
        )}
        {plan && <p className="muted small">{t("plans.applies_new_only")}</p>}
        <FormError error={error} />
        <div className="row">
          <Button type="submit" variant="primary" disabled={!isValid || isBusy}>
            {isBusy ? t("common.saving") : t("plans.save")}
          </Button>
          <Button onClick={onClose}>{t("common.cancel")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

function HistoryDialog({ plan, onClose }: { plan: Plan; onClose: () => void }) {
  const history = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/plans/{plan_id}/history", {
          params: { path: { plan_id: plan.id } },
        }),
      ),
    [plan.id],
  );
  const amount = (paise: number | null) =>
    paise === null ? t("plans.no_fee") : formatRupees(paise);
  return (
    <Dialog open onClose={onClose} title={t("plans.history_title", { name: plan.name })}>
      <StateView loadable={history}>
        {(rows) => (
          <div className="table-wrap" role="region" aria-label={t("plans.history")} tabIndex={0}>
            <table className="table">
              <thead>
                <tr>
                  <th>{t("plans.when")}</th>
                  <th>{t("plans.old")}</th>
                  <th>{t("plans.new")}</th>
                  <th>{t("plans.by")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.version_id}>
                    <td>{formatDate(row.changed_at.slice(0, 10))}</td>
                    <td>{row.old_length_months === null ? "—" : amount(row.old_price_paise)}</td>
                    <td>
                      {amount(row.new_price_paise)} ·{" "}
                      {t("plans.months_short", { months: row.new_length_months })}
                    </td>
                    <td>{row.changed_by_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </StateView>
      <Button onClick={onClose}>{t("common.close")}</Button>
    </Dialog>
  );
}
