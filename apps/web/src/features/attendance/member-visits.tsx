"use client";

import { useState } from "react";
import { api, newIdempotencyKey, unwrap } from "@/lib/api";
import { formatDateTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { notifyMemberChanged } from "@/lib/member-events";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { ProductivityDial } from "@/components/ui/productivity-dial";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import type { components } from "@gymee/api-client";
import styles from "./attendance.module.css";

type Visit = components["schemas"]["VisitOut"];

/** Staff card on the member page: check in by name (ATT-4), recent visits with who
 * recorded them, the productivity rate, and the owner's corrections (ATT-6). */
export function MemberVisits({ memberId }: { memberId: string }) {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const visits = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members/{member_id}/visits", {
          params: { path: { member_id: memberId } },
        }),
      ),
    [memberId],
  );
  const [notice, setNotice] = useState<string | null>(null);
  const [correcting, setCorrecting] = useState<Visit | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function checkIn() {
    const answer = await run(async () =>
      unwrap(
        await api.POST("/api/v1/visits/manual", {
          params: { header: { "Idempotency-Key": newIdempotencyKey() } },
          body: { member_id: memberId },
        }),
      ),
    );
    if (!answer) return;
    setNotice(answer.is_new_visit ? t("visits.checked_in") : t("visits.already_in"));
    visits.reload();
    notifyMemberChanged(memberId);
  }

  return (
    <Card>
      <div className="spread">
        <h2>{t("visits.title")}</h2>
        <Button variant="primary" disabled={isBusy} onClick={() => void checkIn()}>
          {t("visits.check_in")}
        </Button>
      </div>
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <StateView loadable={visits}>
        {(data) => (
          <div className="stack">
            <div className="row">
              <ProductivityDial percent={data.productivity.percent} />
              {data.productivity.group && (
                <p>
                  {t(`visits.group_${data.productivity.group}`)}
                  <br />
                  <span className="muted small">
                    {t("visits.rate_detail", {
                      visited: data.productivity.visited_days,
                      open: data.productivity.open_days,
                    })}
                  </span>
                </p>
              )}
            </div>
            {data.visits.length === 0 ? (
              <p className="muted">{t("visits.none")}</p>
            ) : (
              <ul className={`stack ${styles.list}`} aria-label={t("visits.title")}>
                {data.visits.map((v) => (
                  <li key={v.id} className="spread">
                    <span className={v.is_counted ? undefined : styles.removed}>
                      {formatDateTime(v.started_at)} · {t(`visits.method_${v.method}`)}
                      {v.recorded_by_name && v.method === "manual"
                        ? ` · ${t("visits.by", { name: v.recorded_by_name })}`
                        : ""}
                      {v.member_status === "expired" && (
                        <>
                          {" "}
                          <StatusBadge status="expired" />
                        </>
                      )}
                      {!v.is_counted && (
                        <span className="small">
                          {" "}
                          · {t(`visits.cancel_${v.cancel_kind ?? "removed"}`)}
                          {v.cancel_reason ? `: ${v.cancel_reason}` : ""}
                        </span>
                      )}
                      {v.original_started_at && (
                        <span className="muted small">
                          {" "}
                          ·{" "}
                          {t("visits.moved_from", { time: formatDateTime(v.original_started_at) })}
                        </span>
                      )}
                    </span>
                    {isOwner && v.is_counted && (
                      <Button variant="ghost" onClick={() => setCorrecting(v)}>
                        {t("visits.correct")}
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </StateView>
      {correcting && (
        <CorrectDialog
          visit={correcting}
          onClose={() => setCorrecting(null)}
          onSaved={() => {
            setCorrecting(null);
            setNotice(t("visits.corrected"));
            visits.reload();
            notifyMemberChanged(memberId);
          }}
        />
      )}
    </Card>
  );
}

/** "2026-12-23T10:15" in the browser's zone, for a datetime-local field. */
function toLocalInput(iso: string): string {
  const moment = new Date(iso);
  return new Date(moment.getTime() - moment.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 16);
}

function CorrectDialog({
  visit,
  onClose,
  onSaved,
}: {
  visit: Visit;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [action, setAction] = useState<"move" | "remove">("move");
  const [startedAt, setStartedAt] = useState(toLocalInput(visit.started_at));
  const [reason, setReason] = useState("");
  const { isBusy, error, run } = useFormAction();

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const isSaved = await run(async () => {
      unwrap(
        await api.POST("/api/v1/visits/{visit_id}/correct", {
          params: { path: { visit_id: visit.id } },
          body: {
            action,
            reason,
            started_at: action === "move" ? new Date(startedAt).toISOString() : null,
          },
        }),
      );
      return true;
    });
    if (isSaved) onSaved();
  }

  return (
    <Dialog open title={t("visits.correct_title")} onClose={onClose}>
      <form className="stack" onSubmit={(e) => void save(e)}>
        <SelectField
          label={t("visits.correct_action")}
          value={action}
          onChange={(e) => setAction(e.target.value as "move" | "remove")}
          options={[
            { value: "move", label: t("visits.action_move") },
            { value: "remove", label: t("visits.action_remove") },
          ]}
        />
        {action === "move" && (
          <TextField
            label={t("visits.new_time")}
            type="datetime-local"
            value={startedAt}
            onChange={(e) => setStartedAt(e.target.value)}
            required
          />
        )}
        <TextField
          label={t("visits.reason")}
          value={reason}
          maxLength={300}
          onChange={(e) => setReason(e.target.value)}
          required
        />
        <p className="muted small">{t("visits.original_kept")}</p>
        <FormError error={error} />
        <div className="row">
          <Button type="submit" variant="primary" disabled={isBusy}>
            {t("visits.save_correction")}
          </Button>
          <Button type="button" onClick={onClose}>
            {t("common.cancel")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
