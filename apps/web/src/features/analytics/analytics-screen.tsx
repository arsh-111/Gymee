"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { api, unwrap } from "@/lib/api";
import { formatDate, formatDuration, todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { formatRupees } from "@/lib/money";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@gymee/api-client";
import styles from "./analytics.module.css";

type Analytics = components["schemas"]["Analytics"];

function monthName(isoDate: string, style: "long" | "short" | "label" = "long"): string {
  return new Date(`${isoDate.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-IN", {
    month: style === "long" ? "long" : "short",
    year: style === "label" ? undefined : "numeric",
    timeZone: "UTC",
  });
}

function Tile({ figure, label, detail }: { figure: string; label: string; detail?: string }) {
  return (
    <div className={styles.tile}>
      <span className={styles.label}>{label}</span>
      <span className={styles.figure}>{figure}</span>
      {detail && <span className="small muted">{detail}</span>}
    </div>
  );
}

function percentText(percent: number | null): string {
  return percent === null ? t("analytics.no_data") : `${percent}%`;
}

/** What is true today, whichever month is chosen. */
function RightNow({ data }: { data: Analytics }) {
  return (
    <section className="stack" aria-labelledby="analytics-now">
      <h2 id="analytics-now">{t("analytics.now")}</h2>
      <div className={styles.tiles}>
        <Tile figure={String(data.paying_members)} label={t("analytics.paying")} />
        <Tile
          figure={String(data.due.members)}
          label={t("analytics.due", { days: data.due_soon_days })}
          detail={formatRupees(data.due.amount_paise)}
        />
        <Tile
          figure={String(data.overdue.members)}
          label={t("analytics.overdue")}
          detail={formatRupees(data.overdue.amount_paise)}
        />
        <Tile
          figure={String(data.part_paid.members)}
          label={t("analytics.part_paid")}
          detail={t("analytics.balance_left", {
            amount: formatRupees(data.part_paid.amount_paise),
          })}
        />
      </div>
      <div className={styles.columns}>
        <Card className="stack">
          <h3>{t("analytics.statuses")}</h3>
          <dl className={styles.pairs}>
            {data.statuses.map((s) => (
              <div key={s.status}>
                <dt>
                  <StatusBadge status={s.status} />
                </dt>
                <dd>{s.members}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Card className="stack">
          <h3>{t("analytics.plans")}</h3>
          {data.plans.length === 0 ? (
            <p className="muted">{t("analytics.none")}</p>
          ) : (
            <Bars
              label={t("analytics.plans")}
              rows={data.plans.map((p) => ({
                key: p.plan_id,
                name: p.name,
                value: p.members,
                text: String(p.members),
              }))}
            />
          )}
        </Card>
      </div>
    </section>
  );
}

type BarRow = { key: string; name: ReactNode; value: number; text: string; rank?: number };

/**
 * Horizontal bars in one hue; the numbers are text beside them. Bars are measured
 * against `of` (the whole, for parts of a whole) or else against the largest row.
 */
function Bars({ label, rows, of }: { label: string; rows: BarRow[]; of?: number }) {
  const scale = Math.max(1, of ?? Math.max(...rows.map((r) => r.value)));
  const isRanked = rows.some((r) => r.rank !== undefined);
  return (
    <ul className={isRanked ? styles.barsRanked : styles.bars} aria-label={label}>
      {rows.map((r) => (
        <li key={r.key}>
          {isRanked && <span className={styles.barRank}>{r.rank}.</span>}
          <span className={styles.barName}>{r.name}</span>
          <span className={styles.barValue}>{r.text}</span>
          <span className={styles.barTrack} aria-hidden="true">
            <span className={styles.barFill} style={{ width: `${(r.value / scale) * 100}%` }} />
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Ranks in order, sharing a rank on a tie (1, 2, 2, 4) so equals never look ranked. */
export function tiedRanks(values: number[]): number[] {
  const ranks: number[] = [];
  values.forEach((value, i) => ranks.push(i > 0 && value === values[i - 1] ? ranks[i - 1] : i + 1));
  return ranks;
}

/** Money kept per month, one series in one hue; the table holds every number. */
function RevenueChart({ data }: { data: Analytics }) {
  const max = Math.max(1, ...data.months.map((m) => m.collected_paise));
  return (
    <Card className="stack">
      <h3>{t("analytics.revenue_title", { count: data.months.length })}</h3>
      <div
        className={styles.columnsChart}
        role="img"
        aria-label={t("analytics.revenue_title", { count: data.months.length })}
      >
        {data.months.map((m, index) => {
          const isChosen = index === data.months.length - 1;
          const text = `${monthName(m.month)}: ${formatRupees(m.collected_paise)}`;
          return (
            <div key={m.month} className={styles.column} title={text}>
              <span className={styles.columnValue}>
                {isChosen ? formatRupees(m.collected_paise) : ""}
              </span>
              <span className={styles.columnTrack}>
                {/* Nothing collected draws no bar: a stub would read as a small amount. */}
                {m.collected_paise > 0 && (
                  <span
                    className={isChosen ? styles.columnFillChosen : styles.columnFill}
                    style={{ height: `${(m.collected_paise / max) * 100}%` }}
                  />
                )}
              </span>
              <span className={styles.columnLabel}>{monthName(m.month, "label")}</span>
            </div>
          );
        })}
      </div>
      <details>
        <summary>{t("analytics.as_table")}</summary>
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">{t("analytics.month")}</th>
                <th scope="col">{t("analytics.collected")}</th>
                <th scope="col">{t("analytics.paid_up")}</th>
                <th scope="col">{t("analytics.new")}</th>
              </tr>
            </thead>
            <tbody>
              {data.months.map((m) => (
                <tr key={m.month}>
                  <th scope="row">{monthName(m.month, "short")}</th>
                  <td>{formatRupees(m.collected_paise)}</td>
                  <td>{m.active_members}</td>
                  <td>{m.new_members}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </Card>
  );
}

function TopList({
  title,
  rows,
  show,
}: {
  title: string;
  rows: Analytics["top_by_time"];
  show: "time" | "visits";
}) {
  const values = rows.map((p) => (show === "time" ? p.total_minutes : p.visits));
  const ranks = tiedRanks(values);
  return (
    <Card className="stack">
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p className="muted">{show === "time" ? t("analytics.no_times") : t("analytics.none")}</p>
      ) : (
        <Bars
          label={title}
          rows={rows.map((p, i) => ({
            key: p.member_id,
            rank: ranks[i],
            name: <Link href={`/staff/members/view?id=${p.member_id}`}>{p.name}</Link>,
            value: values[i],
            text:
              show === "time"
                ? formatDuration(p.total_minutes)
                : t("analytics.visits_count", { count: p.visits }),
          }))}
        />
      )}
    </Card>
  );
}

/** The chosen month: people, money, visits and time. */
function MonthFigures({ data }: { data: Analytics }) {
  const visits = data.visits;
  const methodsTotal = data.methods.reduce((sum, m) => sum + m.amount_paise, 0);
  return (
    <section className="stack" aria-labelledby="analytics-month">
      <h2 id="analytics-month">
        {t("analytics.in_month", { month: monthName(data.month) })}
        {data.through !== monthEnd(data.month) && (
          <span className="muted small">
            {" "}
            · {t("analytics.through", { date: formatDate(data.through) })}
          </span>
        )}
      </h2>
      <div className={styles.tiles}>
        <Tile
          figure={formatRupees(data.paid.amount_paise)}
          label={t("analytics.collected")}
          detail={t("analytics.payers", {
            count: data.paid.members,
            average: formatRupees(data.average_paid_paise ?? 0),
          })}
        />
        <Tile figure={String(data.new_members)} label={t("analytics.new_members")} />
        <Tile
          figure={percentText(data.renewal.percent)}
          label={t("analytics.renewal")}
          detail={t("analytics.renewal_detail", {
            renewed: data.renewal.renewed,
            ended: data.renewal.ended,
            waiting: data.renewal.waiting,
            days: data.renewal_grace_days,
          })}
        />
        <Tile
          figure={percentText(data.retention.percent)}
          label={t("analytics.retention")}
          detail={t("analytics.retention_detail", {
            kept: data.retention.kept,
            start: data.retention.at_start,
          })}
        />
        <Tile
          figure={String(visits.visits)}
          label={t("analytics.visits")}
          detail={t("analytics.visits_detail", {
            members: visits.visiting_members,
            average: visits.average_visits ?? 0,
          })}
        />
        <Tile
          figure={formatDuration(visits.total_minutes)}
          label={t("analytics.time")}
          detail={
            visits.average_minutes === null
              ? t("analytics.no_times")
              : t("analytics.time_detail", {
                  average: formatDuration(visits.average_minutes),
                  timed: visits.timed_visits,
                  visits: visits.visits,
                })
          }
        />
      </div>
      <RevenueChart data={data} />
      <div className={styles.columns}>
        <Card className="stack">
          <h3>{t("analytics.methods")}</h3>
          {data.methods.length === 0 ? (
            <p className="muted">{t("analytics.none")}</p>
          ) : (
            <Bars
              label={t("analytics.methods")}
              of={methodsTotal}
              rows={data.methods.map((m) => ({
                key: m.method,
                name: t(`billing.method_${m.method}`),
                value: m.amount_paise,
                text: t("analytics.share", {
                  amount: formatRupees(m.amount_paise),
                  percent: Math.round((m.amount_paise / methodsTotal) * 100),
                }),
              }))}
            />
          )}
        </Card>
        <TopList title={t("analytics.top_time")} rows={data.top_by_time} show="time" />
        <TopList title={t("analytics.top_visits")} rows={data.top_by_visits} show="visits" />
      </div>
    </section>
  );
}

function monthEnd(isoMonth: string): string {
  const [year, month] = isoMonth.split("-").map(Number);
  return new Date(Date.UTC(year, month, 0)).toISOString().slice(0, 10);
}

/** Proposed DSH-6 to DSH-9 (with DSH-4): how the gym is doing, for the owner. */
export function AnalyticsScreen() {
  const thisMonth = todayIso().slice(0, 7);
  const [month, setMonth] = useState(thisMonth);
  const analytics = useApi(
    async () =>
      unwrap(await api.GET("/api/v1/analytics", { params: { query: { month: `${month}-01` } } })),
    [month],
  );
  return (
    <>
      <PageHeader
        title={t("analytics.title")}
        subtitle={t("analytics.subtitle")}
        action={
          <TextField
            label={t("analytics.month")}
            type="month"
            value={month}
            max={thisMonth}
            onChange={(event) => event.target.value && setMonth(event.target.value)}
          />
        }
      />
      <StateView loadable={analytics}>
        {(data) => (
          <div className="stack">
            <MonthFigures data={data} />
            <RightNow data={data} />
          </div>
        )}
      </StateView>
    </>
  );
}
