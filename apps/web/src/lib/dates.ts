import { t } from "./i18n";

/** Plan dates arrive as YYYY-MM-DD in the gym's time zone and are shown without shifting. */

export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export function formatTime(isoDateTime: string, timeZone = "Asia/Kolkata"): string {
  return new Date(isoDateTime).toLocaleTimeString("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  });
}

/** A moment (with time zone) as date and time in the gym's zone, e.g. "23 Dec 2026, 10:15 am". */
export function formatDateTime(isoDateTime: string, timeZone = "Asia/Kolkata"): string {
  return new Date(isoDateTime).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  });
}

export function todayIso(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

/** Years between a YYYY-MM-DD birth date and today. */
export function ageFrom(birthDate: string, today = new Date()): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birthDate)) return null;
  const [year, month, day] = birthDate.split("-").map(Number);
  let age = today.getFullYear() - year;
  if (today.getMonth() + 1 < month || (today.getMonth() + 1 === month && today.getDate() < day)) {
    age -= 1;
  }
  return age;
}

/** Minutes spent as "1 h 30 min" or "45 min" (proposed ATT-21). */
export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return t("time.minutes", { minutes: rest });
  return rest === 0
    ? t("time.hours", { hours })
    : t("time.hours_minutes", { hours, minutes: rest });
}

/** The seven days, Monday first, of the week holding `isoDate`. */
export function weekOf(isoDate: string): string[] {
  const [year, month, day] = isoDate.split("-").map(Number);
  const weekday = (new Date(Date.UTC(year, month - 1, day)).getUTCDay() + 6) % 7;
  return Array.from({ length: 7 }, (_, index) =>
    new Date(Date.UTC(year, month - 1, day - weekday + index)).toISOString().slice(0, 10),
  );
}
