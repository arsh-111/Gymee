import { Check } from "lucide-react";
import { weekOf } from "@/lib/dates";
import { t } from "@/lib/i18n";
import styles from "./ui.module.css";

/** Monday to Sunday of the week holding `today`, with a tick on each day visited (APP-1). */
export function WeekStrip({ today, visited }: { today: string; visited: ReadonlySet<string> }) {
  return (
    <ul className={styles.week} aria-label={t("visits.week")}>
      {weekOf(today).map((day) => {
        const isVisited = visited.has(day);
        const name = (weekday: "narrow" | "long") =>
          new Date(`${day}T00:00:00Z`).toLocaleDateString("en-IN", { weekday, timeZone: "UTC" });
        return (
          <li key={day}>
            <span aria-hidden="true">{name("narrow")}</span>
            <span
              aria-hidden="true"
              className={[
                styles.weekDay,
                isVisited ? styles.weekVisited : "",
                day === today ? styles.weekToday : "",
              ].join(" ")}
            >
              {isVisited ? <Check size={18} strokeWidth={3} /> : Number(day.slice(8))}
            </span>
            <span className="visually-hidden">
              {name("long")} {isVisited ? t("visits.visited") : t("visits.not_visited")}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
