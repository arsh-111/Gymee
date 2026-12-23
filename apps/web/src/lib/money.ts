/** Money is whole paise (CLAUDE.md rule 3). These only format and parse for screens. */

export function formatRupees(paise: number): string {
  const sign = paise < 0 ? "-" : "";
  const abs = Math.abs(paise);
  const rupees = Math.floor(abs / 100);
  const rest = abs % 100;
  const grouped = rupees.toLocaleString("en-IN");
  return `${sign}₹${grouped}${rest ? `.${String(rest).padStart(2, "0")}` : ""}`;
}

/** "2,500" or "2500.50" typed by staff → paise. Returns null when it is not a valid amount. */
export function parseRupees(text: string): number | null {
  const cleaned = text.replace(/[₹,\s]/g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null;
  const [whole, fraction = ""] = cleaned.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}
