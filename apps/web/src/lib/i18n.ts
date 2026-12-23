/**
 * Every visible sentence goes through here (B1), so Hindi and Marathi can be added
 * as new files in src/messages without code changes.
 */
import en from "@/messages/en.json";

type Messages = { [key: string]: string | Messages };

const catalogues: Record<string, Messages> = { en };
let activeLocale = "en";

export function setLocale(locale: string): void {
  if (catalogues[locale]) activeLocale = locale;
}

function lookup(messages: Messages, key: string): string | undefined {
  let node: string | Messages | undefined = messages;
  for (const part of key.split(".")) {
    if (typeof node !== "object" || node === null) return undefined;
    node = node[part];
  }
  return typeof node === "string" ? node : undefined;
}

export function hasMessage(key: string): boolean {
  return lookup(catalogues[activeLocale], key) !== undefined;
}

/** Translate `key`, filling `{name}` placeholders. A missing key shows itself, so it is noticed. */
export function t(key: string, values: Record<string, string | number> = {}): string {
  const template = lookup(catalogues[activeLocale], key) ?? lookup(catalogues.en, key) ?? key;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}
