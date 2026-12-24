"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, newIdempotencyKey, unwrap } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { notifyMemberChanged, useMemberChanged } from "@/lib/member-events";
import { formatRupees, parseRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { CheckboxField, SelectField, TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import { openReceipt } from "./open-receipt";

type Payment = components["schemas"]["PaymentOut"];

/** PAY-6: staff send the member a WhatsApp link to pay what they owe online. */
function SendPaymentLink({
  memberId,
  onSent,
}: {
  memberId: string;
  onSent: (message: string) => void;
}) {
  const { isBusy, error, run } = useFormAction();
  async function send() {
    const link = await run(async () =>
      unwrap(
        await api.POST("/api/v1/members/{member_id}/payment-links", {
          params: { path: { member_id: memberId } },
        }),
      ),
    );
    if (link) onSent(t("billing.link_sent", { amount: formatRupees(link.amount_paise) }));
  }
  return (
    <>
      <Button disabled={isBusy} onClick={() => void send()}>
        {t("billing.send_link")}
      </Button>
      <FormError error={error} />
    </>
  );
}

/** PAY-7: whether the member's UPI AutoPay will pay their renewals. */
function AutopayLine({ memberId }: { memberId: string }) {
  const autopay = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members/{member_id}/autopay", {
          params: { path: { member_id: memberId } },
        }),
      ),
    [memberId],
  );
  useMemberChanged(memberId, autopay.reload);
  const view = autopay.data;
  if (!view || !["active", "pending", "paused"].includes(view.status)) return null;
  const key = view.needs_new_approval ? "autopay.staff_new_fee" : `autopay.staff_${view.status}`;
  return <p className="muted small">{t(key, { amount: formatRupees(view.amount_paise) })}</p>;
}

/** A member's gym fee payments and the "Record payment" action (PAY-1 to PAY-4, PAY-8),
 * with online links and the AutoPay state where the gym takes them (PAY-6, PAY-7). */
export function MemberBilling({ memberId }: { memberId: string }) {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const payments = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members/{member_id}/payments", {
          params: { path: { member_id: memberId } },
        }),
      ),
    [memberId],
  );
  useMemberChanged(memberId, payments.reload);
  const [isRecording, setIsRecording] = useState(false);
  const [adjusting, setAdjusting] = useState<{ payment: Payment; kind: "void" | "refund" } | null>(
    null,
  );
  const [notice, setNotice] = useState<string | null>(null);
  const changed = (message: string) => {
    setNotice(message);
    notifyMemberChanged(memberId);
  };

  return (
    <Card aria-labelledby="payments-title">
      <div className="spread">
        <h2 id="payments-title">{t("billing.payments")}</h2>
        <div className="row">
          {activeGym?.features.online_payments && (
            <SendPaymentLink memberId={memberId} onSent={setNotice} />
          )}
          <Button variant="primary" onClick={() => setIsRecording(true)}>
            {t("billing.record")}
          </Button>
        </div>
      </div>
      {activeGym?.features.autopay && <AutopayLine memberId={memberId} />}
      {notice && <Banner tone="ok">{notice}</Banner>}
      <StateView
        loadable={payments}
        isEmpty={(rows) => rows.length === 0}
        empty={<p className="muted">{t("billing.none_yet")}</p>}
      >
        {(rows) => (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{t("billing.date")}</th>
                  <th>{t("billing.amount")}</th>
                  <th>{t("billing.receipt")}</th>
                  <th>
                    <span className="visually-hidden">{t("platform.actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((payment) => (
                  <PaymentRow
                    key={payment.id}
                    payment={payment}
                    isOwner={isOwner}
                    onAdjust={(kind) => setAdjusting({ payment, kind })}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </StateView>
      {isRecording && (
        <RecordPaymentDialog
          memberId={memberId}
          isOwner={isOwner}
          onClose={() => setIsRecording(false)}
          onSaved={(payment) => {
            setIsRecording(false);
            changed(
              payment.is_flagged
                ? t("billing.recorded_flagged")
                : t("billing.recorded", { number: payment.receipt_number ?? "" }),
            );
          }}
        />
      )}
      {adjusting && (
        <AdjustDialog
          payment={adjusting.payment}
          kind={adjusting.kind}
          onClose={() => setAdjusting(null)}
          onSaved={() => {
            setAdjusting(null);
            changed(t(adjusting.kind === "void" ? "billing.voided" : "billing.refunded"));
          }}
        />
      )}
    </Card>
  );
}

function PaymentRow({
  payment,
  isOwner,
  onAdjust,
}: {
  payment: Payment;
  isOwner: boolean;
  onAdjust: (kind: "void" | "refund") => void;
}) {
  const { error, run } = useFormAction();
  const left = payment.amount_paise - payment.refunded_paise;
  return (
    <tr>
      <td>
        {formatDate(payment.paid_on)}
        <span className="muted small"> · {t(`billing.method_${payment.method}`)}</span>
      </td>
      <td>
        {formatRupees(payment.amount_paise)}
        {payment.status !== "confirmed" && (
          <>
            {" "}
            <StatusBadge status={payment.status} />
          </>
        )}
        {payment.is_flagged && (
          <span className="small"> · {t(`billing.flag_${payment.flag_reason ?? "other"}`)}</span>
        )}
      </td>
      <td>
        {payment.invoice_id && (
          <button
            type="button"
            className="link-button"
            onClick={() => void run(() => openReceipt(payment.invoice_id as string))}
          >
            {payment.receipt_number}
          </button>
        )}
        <FormError error={error} />
      </td>
      <td>
        {isOwner && payment.status !== "voided" && (
          <div className="row">
            {payment.status === "confirmed" && (
              <button type="button" className="link-button" onClick={() => onAdjust("void")}>
                {t("billing.void")}
              </button>
            )}
            {left > 0 && (
              <button type="button" className="link-button" onClick={() => onAdjust("refund")}>
                {t("billing.refund")}
              </button>
            )}
          </div>
        )}
      </td>
    </tr>
  );
}

function RecordPaymentDialog({
  memberId,
  isOwner,
  onClose,
  onSaved,
}: {
  memberId: string;
  isOwner: boolean;
  onClose: () => void;
  onSaved: (payment: Payment) => void;
}) {
  const [planId, setPlanId] = useState<string | null>(null);
  const quote = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/members/{member_id}/payment-quote", {
          params: { path: { member_id: memberId }, query: { plan_id: planId ?? undefined } },
        }),
      ),
    [memberId, planId],
  );
  const plans = useApi(async () => unwrap(await api.GET("/api/v1/plans")), []);
  return (
    <Dialog open onClose={onClose} title={t("billing.record_title")}>
      <StateView loadable={quote}>
        {(data) => (
          <PaymentForm
            key={`${data.kind}-${data.plan_id}-${data.amount_paise}`}
            memberId={memberId}
            quote={data}
            plans={(plans.data ?? []).filter((p) => p.can_be_chosen)}
            onPlan={setPlanId}
            isOwner={isOwner}
            onClose={onClose}
            onSaved={onSaved}
          />
        )}
      </StateView>
    </Dialog>
  );
}

function PaymentForm({
  memberId,
  quote,
  plans,
  onPlan,
  isOwner,
  onClose,
  onSaved,
}: {
  memberId: string;
  quote: components["schemas"]["PaymentQuote"];
  plans: components["schemas"]["PlanOut"][];
  onPlan: (planId: string) => void;
  isOwner: boolean;
  onClose: () => void;
  onSaved: (payment: Payment) => void;
}) {
  const [amount, setAmount] = useState(quote.amount_paise ? String(quote.amount_paise / 100) : "");
  const [method, setMethod] = useState("cash");
  const [reference, setReference] = useState("");
  const [paidOn, setPaidOn] = useState(todayIso());
  const [startsOn, setStartsOn] = useState(quote.suggested_starts_on);
  const [startReason, setStartReason] = useState("");
  const [dueOn, setDueOn] = useState("");
  const [activate, setActivate] = useState(true);
  // One key per form: a double tap or a retry after a network error records it once (B5).
  const [key] = useState(newIdempotencyKey);
  const { isBusy, error, run } = useFormAction();
  const amountPaise = parseRupees(amount);
  const isRenewal = quote.kind === "renewal";
  const isPart = amountPaise !== null && quote.amount_paise > 0 && amountPaise < quote.amount_paise;
  const startChanged = isRenewal && startsOn !== quote.suggested_starts_on;

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (amountPaise === null) return;
    const payment = await run(async () =>
      unwrap(
        await api.POST("/api/v1/payments", {
          params: { header: { "Idempotency-Key": key } },
          body: {
            member_id: memberId,
            amount_paise: amountPaise,
            method: method as "cash",
            paid_on: paidOn,
            reference: reference || null,
            plan_id: isRenewal ? quote.plan_id : null,
            starts_on: isRenewal ? startsOn : null,
            start_reason: startChanged ? startReason : null,
            balance_due_on: isPart ? dueOn || null : null,
            activate,
          },
        }),
      ),
    );
    if (payment) onSaved(payment);
  }

  return (
    <form onSubmit={save} className="stack" noValidate>
      <p>{t(`billing.kind_${quote.kind}`)}</p>
      {quote.kind === "already_renewed" && (
        <Banner tone="warn">
          {t("billing.already_renewed", { date: formatDate(quote.ends_on) })}
        </Banner>
      )}
      <FormError error={error} />
      {isRenewal && (
        <SelectField
          label={t("billing.plan")}
          value={quote.plan_id}
          onChange={(e) => onPlan(e.target.value)}
          options={plans.map((p) => ({ value: p.id, label: p.sentence }))}
        />
      )}
      <div className="grid-2">
        <TextField
          label={t("billing.amount_rupees")}
          hint={
            quote.amount_paise
              ? t("billing.amount_due", { amount: formatRupees(quote.amount_paise) })
              : undefined
          }
          inputMode="decimal"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          error={amount && amountPaise === null ? t("plans.price_invalid") : null}
          required
        />
        <SelectField
          label={t("billing.method")}
          value={method}
          onChange={(e) => setMethod(e.target.value)}
          options={["cash", "upi", "card", "bank_transfer"].map((m) => ({
            value: m,
            label: t(`billing.method_${m}`),
          }))}
        />
        <TextField
          label={t("billing.paid_on")}
          type="date"
          max={todayIso()}
          value={paidOn}
          onChange={(e) => setPaidOn(e.target.value)}
          required
        />
        <TextField
          label={t("billing.reference")}
          hint={method === "cash" ? t("settings.optional") : t("billing.reference_hint")}
          value={reference}
          onChange={(e) => setReference(e.target.value)}
        />
      </div>
      {isRenewal && (
        <>
          <TextField
            label={t("billing.starts_on")}
            hint={t("billing.suggested", { date: formatDate(quote.suggested_starts_on) })}
            type="date"
            value={startsOn}
            onChange={(e) => setStartsOn(e.target.value)}
          />
          {startChanged && (
            <TextField
              label={t("billing.start_reason")}
              value={startReason}
              onChange={(e) => setStartReason(e.target.value)}
              required
            />
          )}
        </>
      )}
      {isPart && (
        <>
          <Banner tone="warn">
            {t("billing.part", {
              balance: formatRupees(quote.amount_paise - (amountPaise ?? 0)),
            })}
          </Banner>
          <TextField
            label={t("billing.due_on")}
            type="date"
            min={todayIso()}
            value={dueOn}
            onChange={(e) => setDueOn(e.target.value)}
            required
          />
          {isOwner && (
            <CheckboxField
              label={t("billing.activate")}
              checked={activate}
              onChange={(e) => setActivate(e.target.checked)}
            />
          )}
        </>
      )}
      <div className="row">
        <Button
          type="submit"
          variant="primary"
          disabled={isBusy || amountPaise === null || amountPaise <= 0 || (isPart && !dueOn)}
        >
          {isBusy
            ? t("common.saving")
            : t("billing.save", { amount: amountPaise ? formatRupees(amountPaise) : "" })}
        </Button>
        <Button onClick={onClose}>{t("common.cancel")}</Button>
      </div>
    </form>
  );
}

function AdjustDialog({
  payment,
  kind,
  onClose,
  onSaved,
}: {
  payment: Payment;
  kind: "void" | "refund";
  onClose: () => void;
  onSaved: () => void;
}) {
  const left = payment.amount_paise - payment.refunded_paise;
  const [reason, setReason] = useState("");
  const [amount, setAmount] = useState(String(left / 100));
  const [method, setMethod] = useState(payment.method === "upi" ? "upi" : "cash");
  const { isBusy, error, run } = useFormAction();
  const amountPaise = parseRupees(amount);
  const path = { params: { path: { payment_id: payment.id } } };

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      kind === "void"
        ? unwrap(
            await api.POST("/api/v1/payments/{payment_id}/void", { ...path, body: { reason } }),
          )
        : unwrap(
            await api.POST("/api/v1/payments/{payment_id}/refund", {
              ...path,
              body: { reason, amount_paise: amountPaise ?? 0, method: method as "cash" },
            }),
          ),
    );
    if (done) onSaved();
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title={t(kind === "void" ? "billing.void_title" : "billing.refund_title", {
        amount: formatRupees(payment.amount_paise),
      })}
    >
      <form onSubmit={save} className="stack" noValidate>
        <p className="muted small">
          {t(kind === "void" ? "billing.void_help" : "billing.refund_help")}
        </p>
        <FormError error={error} />
        {kind === "refund" && (
          <div className="grid-2">
            <TextField
              label={t("billing.amount_rupees")}
              hint={t("billing.refund_left", { amount: formatRupees(left) })}
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
            <SelectField
              label={t("billing.method")}
              value={method}
              onChange={(e) => setMethod(e.target.value)}
              options={["cash", "upi", "card", "bank_transfer"].map((m) => ({
                value: m,
                label: t(`billing.method_${m}`),
              }))}
            />
          </div>
        )}
        <TextField
          label={t("billing.reason")}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          required
        />
        <div className="row">
          <Button
            type="submit"
            variant="danger"
            disabled={isBusy || !reason.trim() || (kind === "refund" && !amountPaise)}
          >
            {t(kind === "void" ? "billing.void" : "billing.refund")}
          </Button>
          <Button onClick={onClose}>{t("common.cancel")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
