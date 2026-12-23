"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { todayIso } from "@/lib/dates";
import { notifyMemberChanged, useMemberChanged } from "@/lib/member-events";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { StatusBadge } from "@/components/ui/status-badge";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import { uploadPhoto } from "./upload-photo";
import styles from "./members.module.css";

type Member = components["schemas"]["MemberOut"];

/** One member for staff: details, current period, history and actions (MEM-6, 9, 11).
 * Health answers are never shown here (rule 6). */
export function MemberDetailScreen({
  memberId,
  children,
}: {
  memberId: string;
  /** The visits and billing cards, given by the route so the features stay apart. */
  children?: React.ReactNode;
}) {
  const params = useSearchParams();
  const member = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members/{member_id}", {
          params: { path: { member_id: memberId } },
        }),
      ),
    [memberId],
  );
  const [notice, setNotice] = useState<string | null>(
    params.get("added") ? t("member.added") : null,
  );
  // Another part of the page changed the member: show fresh facts and drop an old message.
  useMemberChanged(memberId, () => {
    setNotice(null);
    member.reload();
  });
  return (
    <StateView loadable={member}>
      {(data) => (
        <MemberView
          member={data}
          billing={children}
          notice={notice}
          onChanged={(message) => {
            setNotice(message);
            member.reload();
          }}
        />
      )}
    </StateView>
  );
}

function MemberView({
  member,
  billing,
  notice,
  onChanged,
}: {
  member: Member;
  billing: React.ReactNode;
  notice: string | null;
  onChanged: (message: string) => void;
}) {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const [isEditing, setIsEditing] = useState(false);
  const [isFreezing, setIsFreezing] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const path = { params: { path: { member_id: member.id } } };
  const period = member.current_period;

  async function act(action: "remove" | "restore" | "mark-left" | "invitation") {
    if (action === "remove" && !window.confirm(t("member.confirm_remove", { name: member.name })))
      return;
    if (action === "mark-left" && !window.confirm(t("member.confirm_left", { name: member.name })))
      return;
    const done = await run(async () => {
      if (action === "remove")
        return unwrap(await api.POST("/api/v1/members/{member_id}/remove", { ...path, body: {} }));
      if (action === "restore")
        return unwrap(await api.POST("/api/v1/members/{member_id}/restore", path));
      if (action === "mark-left")
        return unwrap(await api.POST("/api/v1/members/{member_id}/mark-left", path));
      return unwrap(await api.POST("/api/v1/members/{member_id}/invitation", path));
    });
    if (done) onChanged(t(`member.done_${action.replace("-", "_")}`));
  }

  async function changePhoto(file: File | undefined) {
    if (!file) return;
    const done = await run(() => uploadPhoto(member.id, file));
    if (done) onChanged(t("member.photo_saved"));
  }

  return (
    <>
      <PageHeader
        title={member.name}
        subtitle={member.mobile}
        action={<StatusBadge status={member.status} />}
      />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <FormError error={error} />
        {member.is_removed && <Banner tone="warn">{t("member.is_removed")}</Banner>}
        <Card>
          <div className={styles.profile}>
            {member.photo_url ? (
              // Signed links that expire; next/image would cache them past their life.
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={member.photo_url}
                alt={t("member.photo_of", { name: member.name })}
                className={styles.photo}
              />
            ) : (
              <span className={styles.photo} aria-hidden="true">
                {member.name.slice(0, 1).toUpperCase()}
              </span>
            )}
            <div className="stack">
              <label className="link-button">
                {member.photo_url ? t("member.change_photo") : t("member.add_photo")}
                <input
                  type="file"
                  accept="image/*"
                  capture="environment"
                  className="visually-hidden"
                  onChange={(e) => void changePhoto(e.target.files?.[0])}
                />
              </label>
              {!member.is_profile_complete && (
                <span className="muted small">
                  {member.has_account ? t("member.profile_pending") : t("member.no_account")}
                </span>
              )}
            </div>
          </div>
        </Card>
        <Card aria-labelledby="period-title">
          <h2 id="period-title">{t("member.membership")}</h2>
          {period ? (
            <dl className={styles.facts}>
              <dt>{t("member.plan")}</dt>
              <dd>{period.plan_name}</dd>
              <dt>{t("member.period")}</dt>
              <dd>
                {formatDate(period.starts_on)} – {formatDate(period.ends_on)}
              </dd>
              <dt>{t("member.days_left")}</dt>
              <dd>{period.days_left}</dd>
              <dt>{t("member.fee")}</dt>
              <dd>{formatRupees(period.price_paise)}</dd>
              {period.balance_paise > 0 && (
                <>
                  <dt>{t("member.balance")}</dt>
                  <dd>{formatRupees(period.balance_paise)}</dd>
                </>
              )}
              {!period.is_activated && (
                <>
                  <dt>{t("member.payment")}</dt>
                  <dd>{t("member.awaiting_payment")}</dd>
                </>
              )}
            </dl>
          ) : (
            <p className="muted">{t("member.no_period")}</p>
          )}
        </Card>
        {isOwner && period?.is_activated && ["active", "due_soon"].includes(member.status) && (
          <div>
            <Button onClick={() => setIsFreezing(true)}>{t("member.freeze")}</Button>
          </div>
        )}
        {!member.is_removed && billing}
        <Card aria-labelledby="details-title">
          <div className="spread">
            <h2 id="details-title">{t("member.details")}</h2>
            <Button variant="ghost" onClick={() => setIsEditing(true)}>
              {t("member.edit")}
            </Button>
          </div>
          <dl className={styles.facts}>
            <dt>{t("member.joined")}</dt>
            <dd>{formatDate(member.joined_on)}</dd>
            <dt>{t("member.last_visit")}</dt>
            <dd>{member.last_visit_on ? formatDate(member.last_visit_on) : t("members.never")}</dd>
            <dt>{t("member.birth_date")}</dt>
            <dd>{member.date_of_birth ? formatDate(member.date_of_birth) : "—"}</dd>
            <dt>{t("member.emergency")}</dt>
            <dd>
              {member.emergency_name
                ? `${member.emergency_name} · ${member.emergency_mobile ?? ""}`
                : "—"}
            </dd>
            <dt>{t("member.email")}</dt>
            <dd>{member.email ?? "—"}</dd>
          </dl>
        </Card>
        {member.periods.length > 1 && (
          <Card aria-labelledby="history-title" className="table-wrap">
            <h2 id="history-title">{t("member.history")}</h2>
            <table className="table">
              <thead>
                <tr>
                  <th>{t("member.plan")}</th>
                  <th>{t("member.period")}</th>
                  <th>{t("member.fee")}</th>
                </tr>
              </thead>
              <tbody>
                {member.periods.map((p) => (
                  <tr key={p.id}>
                    <td>{p.plan_name}</td>
                    <td>
                      {formatDate(p.starts_on)} – {formatDate(p.ends_on)}
                    </td>
                    <td>{formatRupees(p.price_paise)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
        <div className="row">
          {!member.has_account && !member.is_removed && (
            <Button onClick={() => void act("invitation")} disabled={isBusy}>
              {t("member.send_link")}
            </Button>
          )}
          {member.status === "expired" && (
            <Button onClick={() => void act("mark-left")} disabled={isBusy}>
              {t("member.mark_left")}
            </Button>
          )}
          {isOwner &&
            (member.is_removed ? (
              <Button onClick={() => void act("restore")} disabled={isBusy}>
                {t("member.restore")}
              </Button>
            ) : (
              <Button variant="danger" onClick={() => void act("remove")} disabled={isBusy}>
                {t("member.remove")}
              </Button>
            ))}
        </div>
      </div>
      {isFreezing && (
        <FreezeDialog
          member={member}
          onClose={() => setIsFreezing(false)}
          onSaved={() => {
            setIsFreezing(false);
            // Tell the billing card first; this page's own message is set after.
            notifyMemberChanged(member.id);
            onChanged(t("member.frozen"));
          }}
        />
      )}
      {isEditing && (
        <EditDialog
          member={member}
          onClose={() => setIsEditing(false)}
          onSaved={() => {
            setIsEditing(false);
            onChanged(t("member.saved"));
          }}
        />
      )}
    </>
  );
}

function EditDialog({
  member,
  onClose,
  onSaved,
}: {
  member: Member;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [draft, setDraft] = useState({
    name: member.name,
    mobile: member.mobile,
    emergency_name: member.emergency_name ?? "",
    emergency_mobile: member.emergency_mobile ?? "",
    email: member.email ?? "",
  });
  const { isBusy, error, run } = useFormAction();
  const set = (key: keyof typeof draft) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setDraft({ ...draft, [key]: e.target.value });

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/members/{member_id}", {
          params: { path: { member_id: member.id } },
          body: {
            version: member.version,
            name: draft.name,
            mobile: draft.mobile,
            emergency_name: draft.emergency_name || null,
            emergency_mobile: draft.emergency_mobile || null,
            email: draft.email || null,
          },
        }),
      ),
    );
    if (done) onSaved();
  }

  return (
    <Dialog open onClose={onClose} title={t("member.edit_title")}>
      <form onSubmit={save} className="stack" noValidate>
        <FormError error={error} />
        <TextField
          label={t("add_member.name")}
          value={draft.name}
          onChange={set("name")}
          required
        />
        <TextField
          label={t("add_member.mobile")}
          value={draft.mobile}
          onChange={set("mobile")}
          inputMode="tel"
          required
        />
        <TextField
          label={t("member.emergency_name")}
          value={draft.emergency_name}
          onChange={set("emergency_name")}
        />
        <TextField
          label={t("member.emergency_mobile")}
          value={draft.emergency_mobile}
          onChange={set("emergency_mobile")}
          inputMode="tel"
        />
        <TextField
          label={t("member.email")}
          type="email"
          value={draft.email}
          onChange={set("email")}
        />
        <div className="row">
          <Button type="submit" variant="primary" disabled={isBusy}>
            {isBusy ? t("common.saving") : t("common.save")}
          </Button>
          <Button onClick={onClose}>{t("common.cancel")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

/** MEM-7: the owner freezes the paid period; the end date moves by the days. */
function FreezeDialog({
  member,
  onClose,
  onSaved,
}: {
  member: Member;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [startsOn, setStartsOn] = useState(todayIso());
  const [days, setDays] = useState("7");
  const [reason, setReason] = useState("");
  const { isBusy, error, run } = useFormAction();
  const dayCount = Number(days);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/members/{member_id}/freeze", {
          params: { path: { member_id: member.id } },
          body: { starts_on: startsOn, days: dayCount, reason: reason || null },
        }),
      ),
    );
    if (done) onSaved();
  }

  return (
    <Dialog open onClose={onClose} title={t("member.freeze_title", { name: member.name })}>
      <form onSubmit={save} className="stack" noValidate>
        <FormError error={error} />
        <div className="grid-2">
          <TextField
            label={t("member.freeze_from")}
            type="date"
            value={startsOn}
            onChange={(e) => setStartsOn(e.target.value)}
            required
          />
          <TextField
            label={t("member.freeze_days")}
            type="number"
            min={1}
            value={days}
            onChange={(e) => setDays(e.target.value)}
            required
          />
        </div>
        <TextField
          label={t("member.freeze_reason")}
          hint={t("settings.optional")}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
        {dayCount > 0 && member.current_period && (
          <p className="muted small">{t("member.freeze_moves", { days: dayCount })}</p>
        )}
        <div className="row">
          <Button type="submit" variant="primary" disabled={isBusy || !(dayCount > 0)}>
            {isBusy ? t("common.saving") : t("member.freeze_save")}
          </Button>
          <Button onClick={onClose}>{t("common.cancel")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
