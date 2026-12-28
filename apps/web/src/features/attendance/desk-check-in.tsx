"use client";

import { useState } from "react";
import { api, newIdempotencyKey, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { notifyMemberChanged } from "@/lib/member-events";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";
import type { components } from "@gymee/api-client";
import styles from "./attendance.module.css";

type Member = components["schemas"]["MemberRow"];
type Notice = { tone: "ok" | "warn"; text: string };

/** The front desk's check-in by name (ATT-4): the fallback when location or the entrance
 * device cannot be used (Part A "Check-in methods"). Searching waits for Enter, so the
 * list is not fetched on every key. An expired member still enters, and the desk is told
 * (Part A edge case "Expired member arrives"). */
export function DeskCheckIn() {
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<Member[] | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function search(event: React.FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    const list = await run(async () =>
      unwrap(await api.GET("/api/v1/members", { params: { query: { q: query.trim() } } })),
    );
    if (list) setFound(list.items);
  }

  async function checkIn(member: Member) {
    const answer = await run(async () =>
      unwrap(
        await api.POST("/api/v1/visits/manual", {
          params: { header: { "Idempotency-Key": newIdempotencyKey() } },
          body: { member_id: member.id },
        }),
      ),
    );
    if (!answer) return;
    notifyMemberChanged(member.id);
    if (answer.visit.member_status === "expired" || answer.visit.member_status === "inactive") {
      setNotice({ tone: "warn", text: t("desk.expired", { name: member.name }) });
    } else {
      const key = answer.is_new_visit ? "desk.checked_in" : "desk.already_in";
      setNotice({ tone: "ok", text: t(key, { name: member.name }) });
    }
  }

  return (
    <div className="stack">
      <PageHeader title={t("desk.title")} subtitle={t("desk.subtitle")} />
      {notice && <Banner tone={notice.tone}>{notice.text}</Banner>}
      <FormError error={error} />
      <Card>
        <form className="field-row" role="search" onSubmit={(e) => void search(e)}>
          <TextField
            label={t("desk.search")}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
          />
          <Button type="submit" variant="primary" disabled={isBusy}>
            {t("desk.find")}
          </Button>
        </form>
      </Card>
      {found && found.length === 0 && <p>{t("desk.none")}</p>}
      {found && found.length > 0 && (
        <ul className={styles.deskList}>
          {found.map((member) => (
            <li key={member.id} className={styles.deskRow}>
              <span className={styles.deskName}>{member.name}</span>
              <StatusBadge status={member.status} />
              <ButtonLink href={`/staff/members/view?id=${member.id}`} variant="ghost">
                {t("desk.open")}
              </ButtonLink>
              <Button variant="primary" disabled={isBusy} onClick={() => void checkIn(member)}>
                {t("desk.check_in")}
                <span className="visually-hidden"> {member.name}</span>
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
