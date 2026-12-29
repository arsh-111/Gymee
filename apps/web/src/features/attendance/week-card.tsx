import { t } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { ProductivityDial } from "@/components/ui/productivity-dial";
import { WeekStrip } from "@/components/ui/week-strip";
import styles from "./attendance.module.css";

export type VisitFigures = {
  visits_this_month: number;
  weekly_average?: number | null;
  streak_weeks: number;
};

/** This week's visits, the productivity rate and the figures (APP-1, APP-3). Only draws
 * what it is given, so the public home page can show it. */
export function WeekCard({
  today,
  visited,
  percent,
  figures,
  children,
}: {
  today: string;
  visited: ReadonlySet<string>;
  percent: number | null;
  figures: VisitFigures;
  children?: React.ReactNode;
}) {
  return (
    <Card className="stack">
      <h2 className={styles.title}>{t("visits.this_week")}</h2>
      <div className={styles.weekParts}>
        <div className="stack">
          <WeekStrip today={today} visited={visited} />
          {children}
        </div>
        <div className={styles.rate}>
          <ProductivityDial percent={percent} />
          <Figures figures={figures} />
        </div>
      </div>
    </Card>
  );
}

export function Figures({ figures }: { figures: VisitFigures }) {
  return (
    <dl className={styles.figures}>
      <div>
        <dt>{t("visits.this_month_count")}</dt>
        <dd>{figures.visits_this_month}</dd>
      </div>
      <div>
        <dt>{t("visits.per_week")}</dt>
        <dd>{figures.weekly_average ?? t("visits.not_yet")}</dd>
      </div>
      <div>
        <dt>{t("visits.streak")}</dt>
        <dd>{t("visits.streak_weeks", { count: figures.streak_weeks })}</dd>
      </div>
    </dl>
  );
}
