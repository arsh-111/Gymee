"use client";

import Link from "next/link";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { saveFile } from "@/lib/files";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card, Stat } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import { openReceipt } from "./open-receipt";

function monthStart(): string {
  return `${todayIso().slice(0, 8)}01`;
}

/** Payments by date. The owner picks any range and exports it (PAY-9); the front desk
 * sees today's collection only (Part A permissions). */
export function PaymentsScreen() {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const [from, setFrom] = useState(isOwner ? monthStart() : todayIso());
  const [to, setTo] = useState(todayIso());
  const { isBusy, error, run } = useFormAction();
  const payments = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/payments", {
          params: { query: isOwner ? { from, to } : {} },
        }),
      ),
    [from, to, isOwner],
  );

  async function exportSheet() {
    await run(async () => {
      const blob = unwrap(
        await api.GET("/api/v1/payments/export", {
          params: { query: { from, to } },
          parseAs: "blob",
        }),
      ) as unknown as Blob;
      await saveFile(blob, `payments-${from}-to-${to}.xlsx`);
    });
  }

  return (
    <>
      <PageHeader
        title={t("billing.title")}
        subtitle={isOwner ? t("billing.subtitle_owner") : t("billing.subtitle_desk")}
      />
      <div className="stack">
        {isOwner && (
          <Card>
            <div className="grid-2">
              <TextField
                label={t("billing.from")}
                type="date"
                value={from}
                max={to}
                onChange={(e) => setFrom(e.target.value)}
              />
              <TextField
                label={t("billing.to")}
                type="date"
                value={to}
                min={from}
                max={todayIso()}
                onChange={(e) => setTo(e.target.value)}
              />
            </div>
            <Button onClick={() => void exportSheet()} disabled={isBusy}>
              {t("billing.export")}
            </Button>
          </Card>
        )}
        <FormError error={error} />
        <StateView loadable={payments}>
          {(data) => (
            <>
              <div className="row">
                <Stat value={formatRupees(data.collected_paise)} label={t("billing.collected")} />
                <Stat value={data.count} label={t("billing.count")} />
              </div>
              {data.items.length === 0 ? (
                <p className="muted">{t("billing.none_in_range")}</p>
              ) : (
                <Card className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>{t("billing.date")}</th>
                        <th>{t("billing.member")}</th>
                        <th>{t("billing.amount")}</th>
                        <th>{t("billing.receipt")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.items.map((p) => (
                        <tr key={p.id}>
                          <td>
                            {formatDate(p.paid_on)}
                            <span className="muted small">
                              {" "}
                              · {t(`billing.method_${p.method}`)}
                            </span>
                          </td>
                          <td>
                            <Link href={`/staff/members/view?id=${p.member_id}`}>
                              {p.member_name}
                            </Link>
                          </td>
                          <td>
                            {formatRupees(p.amount_paise)}{" "}
                            {p.status !== "confirmed" && <StatusBadge status={p.status} />}
                            {p.is_flagged && (
                              <span className="small">
                                {" "}
                                · {t(`billing.flag_${p.flag_reason ?? "other"}`)}
                              </span>
                            )}
                          </td>
                          <td>
                            {p.invoice_id && (
                              <button
                                type="button"
                                className="link-button"
                                onClick={() => void run(() => openReceipt(p))}
                              >
                                {p.receipt_number}
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </Card>
              )}
            </>
          )}
        </StateView>
      </div>
    </>
  );
}
