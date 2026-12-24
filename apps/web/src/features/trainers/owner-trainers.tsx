"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import { ArrangementDialog, TrainerCollections } from "./trainer-pay";

type Trainer = components["schemas"]["TrainerOut"];

const EMPTY = { name: "", mobile: "", speciality: "", joined_on: todayIso() };

/** `/staff/trainers` (TRN-1, TRN-7, TRN-9): the owner adds trainers, who join from a
 * WhatsApp invitation, and marks one as left, asking trainees to move. */
export function OwnerTrainers() {
  const trainers = useApi(async () => unwrap(await api.GET("/api/v1/trainers")), []);
  const [form, setForm] = useState(EMPTY);
  const [notice, setNotice] = useState<string | null>(null);
  const [leaving, setLeaving] = useState<Trainer | null>(null);
  const [paying, setPaying] = useState<Trainer | null>(null);
  // Bumped after a pay change, so the month's figures are fetched again.
  const [payChanges, setPayChanges] = useState(0);
  const hasFees = useSession().activeGym?.features.trainer_fees ?? false;
  const { isBusy, error, run } = useFormAction();

  async function add(event: React.FormEvent) {
    event.preventDefault();
    const added = await run(async () => unwrap(await api.POST("/api/v1/trainers", { body: form })));
    if (!added) return;
    setNotice(t("trainers.added", { name: added.trainer.name }));
    setForm(EMPTY);
    trainers.reload();
  }

  async function resend(trainer: Trainer) {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/trainers/{trainer_id}/invite", {
          params: { path: { trainer_id: trainer.id } },
        }),
      ),
    );
    if (done) setNotice(t("trainers.resent"));
  }

  const field = (key: keyof typeof EMPTY) => ({
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) =>
      setForm({ ...form, [key]: e.target.value }),
  });

  return (
    <>
      <PageHeader title={t("trainers.title")} subtitle={t("trainers.subtitle")} />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <FormError error={error} />
        <StateView
          loadable={trainers}
          isEmpty={(data) => data.length === 0}
          empty={<p>{t("trainers.none")}</p>}
        >
          {(data) => (
            <Card className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>{t("trainers.name")}</th>
                    <th>{t("trainers.status")}</th>
                    <th>{t("trainers.trainees")}</th>
                    <th>{t("trainers.mobile")}</th>
                    <th>{t("trainers.joined_on")}</th>
                    <th>
                      <span className="visually-hidden">{t("platform.actions")}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((trainer) => (
                    <tr key={trainer.id}>
                      <td>
                        {trainer.name}
                        <div className="muted small">{trainer.speciality}</div>
                      </td>
                      <td>{t(`trainers.status_${trainer.status}`)}</td>
                      <td>{trainer.trainees}</td>
                      <td>{trainer.mobile}</td>
                      <td>{formatDate(trainer.joined_on)}</td>
                      <td className="row">
                        {trainer.status === "invited" && (
                          <Button variant="ghost" onClick={() => void resend(trainer)}>
                            {t("trainers.resend")}
                          </Button>
                        )}
                        {hasFees && trainer.status !== "left" && (
                          <Button variant="ghost" onClick={() => setPaying(trainer)}>
                            {t("trainer_pay.open")}
                          </Button>
                        )}
                        {trainer.status !== "left" && (
                          <Button variant="danger" onClick={() => setLeaving(trainer)}>
                            {t("trainers.leave")}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </StateView>
        {hasFees && <TrainerCollections key={payChanges} />}
        <Card>
          <h2>{t("trainers.add_title")}</h2>
          <form className="grid-2" onSubmit={add} noValidate>
            <TextField label={t("trainers.name")} required {...field("name")} />
            <TextField label={t("trainers.mobile")} type="tel" required {...field("mobile")} />
            <TextField label={t("trainers.speciality")} required {...field("speciality")} />
            <TextField
              label={t("trainers.joined_on")}
              type="date"
              required
              {...field("joined_on")}
            />
            <div>
              <Button
                type="submit"
                variant="primary"
                disabled={isBusy || !form.name || !form.mobile || !form.speciality}
              >
                {t("trainers.add")}
              </Button>
            </div>
          </form>
        </Card>
      </div>
      {paying && (
        <ArrangementDialog
          trainer={paying}
          onClose={() => setPaying(null)}
          onSaved={() => {
            setNotice(t("trainer_pay.saved", { name: paying.name }));
            setPaying(null);
            setPayChanges((n) => n + 1);
            trainers.reload();
          }}
        />
      )}
      {leaving && (
        <LeaveDialog
          trainer={leaving}
          others={(trainers.data ?? []).filter((o) => o.id !== leaving.id && o.status === "active")}
          onClose={() => setLeaving(null)}
          onLeft={(message) => {
            setLeaving(null);
            setNotice(message);
            trainers.reload();
          }}
        />
      )}
    </>
  );
}

/** TRN-7: the trainer's access ends at once; each trainee may be asked to move. */
function LeaveDialog({
  trainer,
  others,
  onClose,
  onLeft,
}: {
  trainer: Trainer;
  others: Trainer[];
  onClose: () => void;
  onLeft: (message: string) => void;
}) {
  const [moveTo, setMoveTo] = useState("");
  const { isBusy, error, run } = useFormAction();

  async function confirm() {
    const result = await run(async () =>
      unwrap(
        await api.POST("/api/v1/trainers/{trainer_id}/leave", {
          params: { path: { trainer_id: trainer.id } },
          body: { move_to: moveTo || null },
        }),
      ),
    );
    if (result) onLeft(t("trainers.left_result", { name: trainer.name, ...result }));
  }

  return (
    <Dialog open onClose={onClose} title={t("trainers.leave_title", { name: trainer.name })}>
      <div className="stack">
        <p>{t("trainers.leave_body")}</p>
        <FormError error={error} />
        <SelectField
          label={t("trainers.move_to")}
          value={moveTo}
          onChange={(e) => setMoveTo(e.target.value)}
          options={[
            { value: "", label: t("trainers.no_move") },
            ...others.map((o) => ({ value: o.id, label: `${o.name} · ${o.speciality}` })),
          ]}
        />
        <div className="row">
          <Button variant="danger" onClick={() => void confirm()} disabled={isBusy}>
            {t("trainers.confirm_leave")}
          </Button>
          <Button variant="ghost" onClick={onClose}>
            {t("trainers.cancel")}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
