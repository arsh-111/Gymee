"use client";

import Link from "next/link";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { formatDateTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";

/** MSG-5: every message the gym sent, with sent, delivered or failed. Owner only. */
export function MessagesScreen() {
  const [before, setBefore] = useState<string | undefined>(undefined);
  const messages = useApi(
    async () =>
      unwrap(await api.GET("/api/v1/messages", { params: { query: before ? { before } : {} } })),
    [before],
  );
  return (
    <>
      <PageHeader title={t("messages.title")} subtitle={t("messages.subtitle")} />
      <StateView loadable={messages}>
        {(data) =>
          data.items.length === 0 ? (
            <p className="muted">{t("messages.none")}</p>
          ) : (
            <div className="stack">
              <Card className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>{t("messages.when")}</th>
                      <th>{t("messages.to")}</th>
                      <th>{t("messages.kind")}</th>
                      <th>{t("messages.status")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((m) => (
                      <tr key={m.id}>
                        <td>{formatDateTime(m.created_at)}</td>
                        <td>
                          {m.member_id ? (
                            <Link href={`/staff/members/view?id=${m.member_id}`}>
                              {m.member_name}
                            </Link>
                          ) : (
                            m.to_mobile
                          )}
                        </td>
                        <td>{t(`messages.template_${m.template}`)}</td>
                        <td>
                          <StatusBadge status={m.status} />
                          {m.error && <span className="muted small"> · {m.error}</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
              {data.next_before && (
                <Button onClick={() => setBefore(data.next_before ?? undefined)}>
                  {t("messages.older")}
                </Button>
              )}
            </div>
          )
        }
      </StateView>
    </>
  );
}
