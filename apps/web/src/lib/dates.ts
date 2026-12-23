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

export function todayIso(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}
