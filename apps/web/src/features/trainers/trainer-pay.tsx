"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees, parseRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

type Trainer = components["schemas"]["TrainerOut"];
type Arrangement = components["schemas"]["ArrangementIn"]["arrangement"];

const ARRANGEMENTS: Arrangement[] = ["none", "fixed", "share", "both"];

/** TRN-3: how the gym pays a trainer. With a share, the gym collects the training fees. */
export function ArrangementDialog({
  trainer,
  onClose,
  onSaved,
}: {
  trainer: Trainer;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [arrangement, setArrangement] = useState<Arrangement>(trainer.pay_arrangement);
  const [fixed, setFixed] = useState(
    trainer.fixed_monthly_paise ? String(trainer.fixed_monthly_paise / 100) : "",
  );
  const [share, setShare] = useState(trainer.share_percent?.toString() ?? "");
  const { isBusy, error, run } = useFormAction();
  const hasFixed = arrangement === "fixed" || arrangement === "both";
  const hasShare = arrangement === "share" || arrangement === "both";

  async function save() {
    const saved = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/trainers/{trainer_id}/arrangement", {
          params: { path: { trainer_id: trainer.id } },
          body: {
            arrangement,
            fixed_monthly_paise: hasFixed ? parseRupees(fixed) : null,
            share_percent: hasShare && share ? Number(share) : null,
          },
        }),
      ),
    );
    if (saved) onSaved();
  }

  return (
    <Dialog open onClose={onClose} title={t("trainer_pay.title", { name: trainer.name })}>
      <div className="stack">
        <FormError error={error} />
        <SelectField
          label={t("trainer_pay.arrangement")}
          value={arrangement}
          onChange={(e) => setArrangement(e.target.value as Arrangement)}
          options={ARRANGEMENTS.map((a) => ({
            value: a,
            label: t(`trainer_pay.arrangement_${a}`),
          }))}
        />
        {hasFixed && (
          <TextField
            label={t("trainer_pay.fixed")}
            inputMode="decimal"
            value={fixed}
            onChange={(e) => setFixed(e.target.value)}
          />
        )}
        {hasShare && (
          <TextField
            label={t("trainer_pay.share")}
            type="number"
            min={1}
            max={100}
            inputMode="numeric"
            value={share}
            onChange={(e) => setShare(e.target.value)}
          />
        )}
        <p className="muted small">{t(`trainer_pay.receiver_${hasShare ? "gym" : "trainer"}`)}</p>
        <div className="row">
          <Button variant="primary" onClick={() => void save()} disabled={isBusy}>
            {t("trainer_pay.save")}
          </Button>
          <Button variant="ghost" onClick={onClose}>
            {t("trainers.cancel")}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

/** DSH-4: training fees collected this month per trainer, and what the gym owes each. */
export function TrainerCollections() {
  const [month, setMonth] = useState(() => todayIso().slice(0, 7));
  const collections = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/trainer-collections", {
          params: { query: { month: `${month}-01` } },
        }),
      ),
    [month],
  );
  return (
    <Card className="stack">
      <div className="spread">
        <h2>{t("trainer_pay.collections_title")}</h2>
        <TextField
          label={t("trainer_pay.month")}
          type="month"
          value={month}
          onChange={(e) => setMonth(e.target.value)}
        />
      </div>
      <StateView
        loadable={collections}
        isEmpty={(data) => data.trainers.length === 0}
        empty={<p className="muted">{t("trainer_pay.no_collections")}</p>}
      >
        {(data) => (
          <div
            className="table-wrap"
            role="region"
            aria-label={t("trainer_pay.collections_title")}
            tabIndex={0}
          >
            <table className="table">
              <thead>
                <tr>
                  <th>{t("trainers.name")}</th>
                  <th>{t("trainer_pay.collected")}</th>
                  <th>{t("trainer_pay.received_by")}</th>
                  <th>{t("trainer_pay.gym_pays")}</th>
                </tr>
              </thead>
              <tbody>
                {data.trainers.map((row) => (
                  <tr key={row.trainer_id}>
                    <td>
                      {row.name}
                      <div className="muted small">
                        {t(`trainer_pay.arrangement_${row.arrangement}`)}
                      </div>
                    </td>
                    <td>
                      {formatRupees(row.collected_paise)}
                      <div className="muted small">
                        {t("trainer_pay.payments", { count: row.payments })}
                      </div>
                    </td>
                    <td>{t(`trainer_pay.receiver_short_${row.receiver}`)}</td>
                    <td>{formatRupees(row.gym_pays_paise)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th>{t("trainer_pay.total")}</th>
                  <th>{formatRupees(data.collected_paise)}</th>
                  <th />
                  <th>{formatRupees(data.gym_pays_paise)}</th>
                </tr>
              </tfoot>
            </table>
          </div>
        )}
      </StateView>
    </Card>
  );
}
