"use client";

import { useState } from "react";
import Link from "next/link";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Card } from "@/components/ui/card";
import { SelectField } from "@/components/ui/field";
import { ProductivityDial } from "@/components/ui/productivity-dial";
import { StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useSession } from "@/features/session/use-session";
import type { components } from "@gymee/api-client";
import { BusyTimes } from "./busy-times";
import { Figures } from "./figures";
import styles from "./dashboard.module.css";

type Dashboard = components["schemas"]["Dashboard"];
const REFRESH_MS = 60_000; // MEM-12: what changes appears within a minute.

/** DSH-2: paying members who have not come for a while, to call. */
function NotVisited({ data }: { data: Dashboard }) {
  return (
    <Card className="stack">
      <div className="spread">
        <h2>{t("dashboard.not_visited_title", { days: data.not_visited_days })}</h2>
        <span className="muted">{t("dashboard.count", { count: data.not_visited_count })}</span>
      </div>
      {data.not_visited.length === 0 ? (
        <p className="muted">{t("dashboard.not_visited_none")}</p>
      ) : (
        <ul className={styles.list}>
          {data.not_visited.map((m) => (
            <li key={m.id}>
              <span>
                <Link href={`/staff/members/view?id=${m.id}`}>{m.name}</Link>{" "}
                <StatusBadge status={m.status} />
              </span>
              <span className="small muted">
                {m.last_visit_on
                  ? t("dashboard.last_visit", { date: formatDate(m.last_visit_on) })
                  : t("dashboard.never_visited")}
                {" · "}
                <a href={`tel:${m.mobile}`}>{m.mobile}</a>
              </span>
            </li>
          ))}
        </ul>
      )}
      {data.not_visited_count > data.not_visited.length && (
        <Link href="/staff/members?status=not_visited">{t("dashboard.see_all")}</Link>
      )}
    </Card>
  );
}

/** DSH-5: the average productivity rate, for all paying members or one plan length. */
function Productivity({
  data,
  planMonths,
  onPlanMonths,
}: {
  data: Dashboard;
  planMonths: string;
  onPlanMonths: (value: string) => void;
}) {
  const summary = data.productivity;
  if (!summary) return null;
  return (
    <Card className="stack">
      <div className="spread">
        <h2>{t("dashboard.productivity_title")}</h2>
        <SelectField
          label={t("dashboard.plan_filter")}
          value={planMonths}
          onChange={(e) => onPlanMonths(e.target.value)}
          options={[
            { value: "", label: t("dashboard.all_plans") },
            ...data.plan_lengths.map((months) => ({
              value: String(months),
              label: t("dashboard.plan_months", { count: months }),
            })),
          ]}
        />
      </div>
      <div className="spread">
        <ProductivityDial percent={summary.average_percent ?? null} />
        <dl className={styles.groups}>
          <div>
            <dt>{t("visits.group_regular")}</dt>
            <dd>{summary.regular}</dd>
          </div>
          <div>
            <dt>{t("visits.group_irregular")}</dt>
            <dd>{summary.irregular}</dd>
          </div>
          <div>
            <dt>{t("visits.group_rarely")}</dt>
            <dd>{summary.rarely}</dd>
          </div>
          <div>
            <dt>{t("dashboard.too_early")}</dt>
            <dd>{summary.too_early}</dd>
          </div>
        </dl>
      </div>
      <p className="small muted">{t("dashboard.productivity_note", { count: summary.members })}</p>
    </Card>
  );
}

/** Staff home (B6 `/staff`): DSH-1, DSH-2, DSH-3, DSH-5. The server leaves out what the
 * front desk may not see; the screen only follows. */
export function DashboardView() {
  const { activeGym } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  const [planMonths, setPlanMonths] = useState("");
  const dashboard = useApi(
    async () =>
      unwrap(
        await api.GET("/api/v1/dashboard", {
          params: { query: planMonths ? { plan_months: Number(planMonths) } : {} },
        }),
      ),
    [planMonths],
    { refreshMs: REFRESH_MS },
  );
  return (
    <StateView loadable={dashboard}>
      {(data) => (
        <div className="stack">
          <Figures data={data} />
          <Productivity data={data} planMonths={planMonths} onPlanMonths={setPlanMonths} />
          <NotVisited data={data} />
          {isOwner && <BusyTimes />}
        </div>
      )}
    </StateView>
  );
}
