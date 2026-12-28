"use client";

import Link from "next/link";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";

const OUTCOMES = ["will_pay", "no_answer", "not_coming_back", "other"] as const;
type Outcome = (typeof OUTCOMES)[number];
type Calling = { memberId: string; name: string };

/** MSG-2: members to phone after the overdue message, with what happened last time. */
export function CallListScreen() {
  const list = useApi(async () => unwrap(await api.GET("/api/v1/call-list")), []);
  const [calling, setCalling] = useState<Calling | null>(null);
  return (
    <>
      <PageHeader title={t("calls.title")} subtitle={t("calls.subtitle")} />
      <StateView loadable={list}>
        {(data) =>
          data.items.length === 0 ? (
            <p className="muted">{t("calls.none")}</p>
          ) : (
            <div className="stack">
              {data.items.map((row) => (
                <Card key={row.member_id}>
                  <div className="stack">
                    <div>
                      <Link href={`/staff/members/view?id=${row.member_id}`}>
                        <strong>{row.name}</strong>
                      </Link>
                      <p className="muted small">
                        {t("calls.ended", {
                          date: formatDate(row.ended_on),
                          days: row.days_overdue,
                        })}
                      </p>
                      {row.overdue_message_status && (
                        <p className="small">
                          {t("calls.overdue_message")}{" "}
                          <StatusBadge status={row.overdue_message_status} />
                        </p>
                      )}
                      {row.last_call && (
                        <p className="small">
                          {t("calls.last_call", {
                            outcome: t(`calls.outcome_${row.last_call.outcome}`),
                            name: row.last_call.called_by_name,
                            date: formatDateTime(row.last_call.created_at),
                          })}
                          {row.last_call.note && ` · ${row.last_call.note}`}
                        </p>
                      )}
                    </div>
                    <div className="row">
                      <ButtonLink href={`tel:${row.mobile}`}>
                        {t("calls.call", { mobile: row.mobile })}
                      </ButtonLink>
                      <Button
                        variant="primary"
                        onClick={() => setCalling({ memberId: row.member_id, name: row.name })}
                      >
                        {t("calls.note")}
                      </Button>
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )
        }
      </StateView>
      {calling && (
        <CallNoteDialog
          calling={calling}
          onClose={() => setCalling(null)}
          onSaved={() => {
            setCalling(null);
            list.reload();
          }}
        />
      )}
    </>
  );
}

function CallNoteDialog({
  calling,
  onClose,
  onSaved,
}: {
  calling: Calling;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [outcome, setOutcome] = useState<Outcome>("will_pay");
  const [note, setNote] = useState("");
  const { isBusy, error, run } = useFormAction();

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const isSaved = await run(async () => {
      unwrap(
        await api.POST("/api/v1/members/{member_id}/calls", {
          params: { path: { member_id: calling.memberId } },
          body: { outcome, note: note || null },
        }),
      );
      return true;
    });
    if (isSaved) onSaved();
  }

  return (
    <Dialog open title={t("calls.note_title", { name: calling.name })} onClose={onClose}>
      <form className="stack" onSubmit={(e) => void save(e)}>
        <SelectField
          label={t("calls.outcome")}
          value={outcome}
          onChange={(e) => setOutcome(e.target.value as Outcome)}
          options={OUTCOMES.map((o) => ({ value: o, label: t(`calls.outcome_${o}`) }))}
        />
        <TextField
          label={t("calls.note_text")}
          value={note}
          maxLength={500}
          onChange={(e) => setNote(e.target.value)}
        />
        <FormError error={error} />
        <div className="row">
          <Button type="submit" variant="primary" disabled={isBusy}>
            {t("calls.save")}
          </Button>
          <Button type="button" onClick={onClose}>
            {t("common.cancel")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
