"use client";

import { useEffect, useState } from "react";
import QRCode from "qrcode";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees, parseRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField, TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import { periodText } from "./labels";
import { PERIODS } from "./trainer-profile";
import styles from "./trainers.module.css";

type Fee = components["schemas"]["TrainingFee"];
type Payment = components["schemas"]["TrainerPaymentOut"];
type Method = components["schemas"]["TrainerPaymentIn"]["method"];

/** TRN-5: a UPI QR the member scans to pay the trainer straight. Drawn on the device;
 * the link holds only the trainer's UPI ID, name and amount. */
function UpiQr({ link }: { link: string }) {
  const [image, setImage] = useState<string | null>(null);
  useEffect(() => {
    void QRCode.toDataURL(link, { margin: 2, width: 200 }).then(setImage);
  }, [link]);
  return (
    <div className="stack">
      {/* eslint-disable-next-line @next/next/no-img-element -- a data URL drawn here */}
      {image && <img src={image} alt={t("trainer_fees.qr_alt")} width={200} height={200} />}
      <a href={link} className="small">
        {t("trainer_fees.open_upi")}
      </a>
    </div>
  );
}

function FeeSummary({ fee }: { fee: Fee }) {
  if (!fee.fee_paise || !fee.fee_months) return <p className="muted">{t("trainer_fees.no_fee")}</p>;
  return (
    <p>
      <StatusBadge status={fee.status} />{" "}
      {t("trainer_fees.fee_line", {
        amount: formatRupees(fee.fee_paise),
        period: periodText(fee.fee_months),
      })}
      {fee.next_due_on && ` · ${t("trainer_fees.next_due", { date: formatDate(fee.next_due_on) })}`}
    </p>
  );
}

function PaymentRows({ payments, onVoid }: { payments: Payment[]; onVoid?: (p: Payment) => void }) {
  if (payments.length === 0) return <p className="muted">{t("trainer_fees.no_payments")}</p>;
  return (
    <ul className={styles.list}>
      {payments.map((payment) => (
        <li key={payment.id} className={styles.row}>
          <span className={styles.rowMain}>
            <span>
              {payment.is_voided ? (
                <s>{formatRupees(payment.amount_paise)}</s>
              ) : (
                formatRupees(payment.amount_paise)
              )}{" "}
              · {payment.receipt_number}
            </span>
            <span className="muted small">
              {t("trainer_fees.covers", {
                from: formatDate(payment.period_starts_on),
                to: formatDate(payment.period_ends_on),
              })}{" "}
              · {t(`trainer_fees.method_${payment.method}`)} · {formatDate(payment.paid_on)}
              {payment.is_voided &&
                ` · ${t("trainer_fees.voided", { reason: payment.void_reason ?? "" })}`}
            </span>
          </span>
          {onVoid && !payment.is_voided && (
            <Button variant="ghost" onClick={() => onVoid(payment)}>
              {t("trainer_fees.void")}
            </Button>
          )}
        </li>
      ))}
    </ul>
  );
}

/** Trainer side of one trainee's training fee (TRN-4, TRN-5): set it, record a payment,
 * void a mistake. The server works out the amount and the period. */
export function TrainerFeeCard({
  fee,
  name,
  onChanged,
}: {
  fee: Fee;
  name: string;
  onChanged: () => void;
}) {
  const engagement = { params: { path: { engagement_id: fee.engagement_id } } };
  const hasPayments = fee.payments.length > 0;
  const [amount, setAmount] = useState(fee.fee_paise ? String(fee.fee_paise / 100) : "");
  const [months, setMonths] = useState(String(fee.fee_months ?? 1));
  const [startsOn, setStartsOn] = useState(fee.fee_starts_on ?? todayIso());
  const [periods, setPeriods] = useState("1");
  const [method, setMethod] = useState<Method>("cash");
  const [reference, setReference] = useState("");
  const [paidOn, setPaidOn] = useState(todayIso());
  // One key per attempt: a double tap or a retry after a lost answer records one payment.
  const [paymentKey, setPaymentKey] = useState(() => crypto.randomUUID());
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function saveFee(event: React.FormEvent) {
    event.preventDefault();
    const feePaise = parseRupees(amount);
    if (!feePaise) return;
    const saved = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/engagements/{engagement_id}/fee", {
          ...engagement,
          body: {
            fee_paise: feePaise,
            fee_months: Number(months),
            starts_on: hasPayments ? null : startsOn,
          },
        }),
      ),
    );
    if (saved) {
      setNotice(t("trainer_fees.fee_saved"));
      onChanged();
    }
  }

  async function record(event: React.FormEvent) {
    event.preventDefault();
    const payment = await run(async () =>
      unwrap(
        await api.POST("/api/v1/engagements/{engagement_id}/payments", {
          ...engagement,
          body: {
            periods: Number(periods),
            method,
            reference: reference.trim() || null,
            paid_on: paidOn,
            idempotency_key: paymentKey,
          },
        }),
      ),
    );
    if (payment) {
      setPaymentKey(crypto.randomUUID());
      setReference("");
      setNotice(t("trainer_fees.recorded", { receipt: payment.receipt_number, name }));
      onChanged();
    }
  }

  async function voidPayment(payment: Payment) {
    const reason = window.prompt(t("trainer_fees.void_reason"));
    if (!reason?.trim()) return;
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/trainer-payments/{payment_id}/void", {
          params: { path: { payment_id: payment.id } },
          body: { reason: reason.trim() },
        }),
      ),
    );
    if (done) onChanged();
  }

  const hasFee = Boolean(fee.fee_paise);
  return (
    <Card className="stack">
      <h2>{t("trainer_fees.title")}</h2>
      <FeeSummary fee={fee} />
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <form className="grid-2" onSubmit={saveFee} noValidate>
        <TextField
          label={t("trainer_fees.fee_amount")}
          inputMode="decimal"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          required
        />
        <SelectField
          label={t("trainer_fees.period")}
          value={months}
          onChange={(e) => setMonths(e.target.value)}
          options={PERIODS.map((m) => ({ value: String(m), label: periodText(m) }))}
        />
        {!hasPayments && (
          <TextField
            label={t("trainer_fees.starts_on")}
            type="date"
            value={startsOn}
            onChange={(e) => setStartsOn(e.target.value)}
          />
        )}
        <div>
          <Button type="submit" disabled={isBusy || !parseRupees(amount)}>
            {t("trainer_fees.save_fee")}
          </Button>
        </div>
      </form>
      {hasFee && (
        <form className="grid-2" onSubmit={record} noValidate>
          <h3>{t("trainer_fees.record_title")}</h3>
          <SelectField
            label={t("trainer_fees.periods")}
            value={periods}
            onChange={(e) => setPeriods(e.target.value)}
            options={[1, 2, 3, 6, 12].map((n) => ({
              value: String(n),
              label: t("trainer_fees.periods_option", {
                count: n,
                amount: formatRupees((fee.fee_paise ?? 0) * n),
              }),
            }))}
          />
          <SelectField
            label={t("trainer_fees.method")}
            value={method}
            onChange={(e) => setMethod(e.target.value as Method)}
            options={[
              { value: "cash", label: t("trainer_fees.method_cash") },
              { value: "upi", label: t("trainer_fees.method_upi") },
            ]}
          />
          <TextField
            label={t("trainer_fees.reference")}
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
          <TextField
            label={t("trainer_fees.paid_on")}
            type="date"
            max={todayIso()}
            value={paidOn}
            onChange={(e) => setPaidOn(e.target.value)}
          />
          <div>
            <Button type="submit" variant="primary" disabled={isBusy}>
              {t("trainer_fees.record")}
            </Button>
          </div>
        </form>
      )}
      {fee.upi_link && (
        <div className="stack">
          <h3>{t("trainer_fees.qr_title")}</h3>
          <p className="muted small">{t("trainer_fees.qr_trainer_hint", { name })}</p>
          <UpiQr link={fee.upi_link} />
        </div>
      )}
      <h3>{t("trainer_fees.payments_title")}</h3>
      <PaymentRows payments={fee.payments} onVoid={(p) => void voidPayment(p)} />
    </Card>
  );
}

/** Member side (TRN-4, TRN-5): what they owe their trainer, kept apart from the gym fee. */
export function OwnTrainingFees() {
  const isOn = useSession().activeGym?.features.trainer_fees ?? false;
  const fees = useApi(
    async () => (isOn ? unwrap(await api.GET("/api/v1/me/training-fees")) : []),
    [isOn],
  );
  if (!isOn) return null;
  return (
    <StateView loadable={fees}>
      {(rows) => (
        <>
          {rows.map((fee) => (
            <Card key={fee.engagement_id} className="stack">
              <h2>{t("trainer_fees.member_title", { name: fee.trainer_name })}</h2>
              <p className="muted small">{t("trainer_fees.separate")}</p>
              <FeeSummary fee={fee} />
              {fee.upi_link && fee.status !== "paid_up" && (
                <>
                  <p className="muted small">
                    {t("trainer_fees.qr_member_hint", { name: fee.trainer_name })}
                  </p>
                  <UpiQr link={fee.upi_link} />
                </>
              )}
              <PaymentRows payments={fee.payments} />
            </Card>
          ))}
        </>
      )}
    </StateView>
  );
}
