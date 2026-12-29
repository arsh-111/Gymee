"use client";

import Link from "next/link";
import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { StatusBadge } from "@/components/ui/status-badge";
import { FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import styles from "./members.module.css";

type MemberRow = components["schemas"]["MemberRow"];

const FILTERS = [
  "",
  "active",
  "due_soon",
  "expired",
  "inactive",
  "frozen",
  "not_visited",
  "pending_payment",
  "removed",
] as const;

/** MEM-5: search by name or mobile, filter by status, 50 at a time. */
export function MembersListScreen({ initialStatus = "" }: { initialStatus?: string }) {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<string>(initialStatus);
  const [extra, setExtra] = useState<{ items: MemberRow[]; cursor: string | null } | null>(null);
  const { isBusy, error, run } = useFormAction();
  const firstPage = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members", {
          params: { query: { q: query || undefined, status: status || undefined } },
        }),
      ),
    [query, status],
  );

  async function loadMore(cursor: string) {
    const page = await run(async () =>
      unwrap(
        await api.GET("/api/v1/members", {
          params: { query: { q: query || undefined, status: status || undefined, cursor } },
        }),
      ),
    );
    if (page)
      setExtra({ items: [...(extra?.items ?? []), ...page.items], cursor: page.next_cursor });
  }

  function choose(next: { query?: string; status?: string }) {
    setExtra(null);
    if (next.query !== undefined) setQuery(next.query);
    if (next.status !== undefined) setStatus(next.status);
  }

  return (
    <>
      <PageHeader
        title={t("members.title")}
        action={
          isOwner && <ButtonLink href="/staff/members/import">{t("members.import")}</ButtonLink>
        }
      />
      <div className="stack">
        <form role="search" onSubmit={(e) => e.preventDefault()}>
          <TextField
            label={t("members.search")}
            type="search"
            placeholder={t("members.search_placeholder")}
            value={query}
            onChange={(e) => choose({ query: e.target.value })}
          />
        </form>
        <div className={styles.filters} role="group" aria-label={t("members.filter")}>
          {FILTERS.map((value) => (
            <button
              key={value || "all"}
              type="button"
              className={styles.chip}
              aria-pressed={status === value}
              onClick={() => choose({ status: value })}
            >
              {value ? t(`members.filter_${value}`) : t("members.filter_all")}
            </button>
          ))}
        </div>
        <StateView
          loadable={firstPage}
          isEmpty={(data) => data.items.length === 0}
          empty={
            <div className="stack">
              <p>{query || status ? t("members.none_found") : t("members.empty")}</p>
              {!query && !status && (
                <ButtonLink href="/staff/members/new" variant="accent">
                  {t("shell.add_member")}
                </ButtonLink>
              )}
            </div>
          }
        >
          {(data) => {
            const rows = [...data.items, ...(extra?.items ?? [])];
            const cursor = extra ? extra.cursor : data.next_cursor;
            return (
              <>
                <Card className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>{t("members.name")}</th>
                        <th>{t("members.status")}</th>
                        <th>{t("members.ends_on")}</th>
                        <th className={styles.wide}>{t("members.last_visit")}</th>
                        <th className={styles.wide}>{t("members.balance")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((member) => (
                        <tr key={member.id}>
                          <td>
                            <Link
                              href={`/staff/members/view?id=${member.id}`}
                              className={styles.person}
                            >
                              <span>{member.name}</span>
                              <span className="muted small">{member.mobile}</span>
                            </Link>
                            {!member.is_profile_complete && (
                              <span className="muted small">{t("members.profile_pending")}</span>
                            )}
                          </td>
                          <td>
                            <StatusBadge status={member.status} />
                          </td>
                          <td>{member.ends_on ? formatDate(member.ends_on) : "—"}</td>
                          <td className={styles.wide}>
                            {member.last_visit_on
                              ? formatDate(member.last_visit_on)
                              : t("members.never")}
                          </td>
                          <td className={styles.wide}>
                            {member.balance_paise ? formatRupees(member.balance_paise) : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </Card>
                <FormError error={error} />
                {cursor && (
                  <Button onClick={() => void loadMore(cursor)} disabled={isBusy}>
                    {t("members.more")}
                  </Button>
                )}
              </>
            );
          }}
        </StateView>
      </div>
    </>
  );
}
