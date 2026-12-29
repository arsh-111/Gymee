import Link from "next/link";
import { SUPPORT_EMAIL } from "@/lib/brand";
import { hasMessage, t } from "@/lib/i18n";
import { CookieSettings } from "@/components/ui/cookie-choice";
import { Banner } from "@/components/ui/state-view";
import styles from "./privacy.module.css";

const SECTIONS = [
  "who",
  "collect",
  "health",
  "location",
  "reasons",
  "sharing",
  "providers",
  "retention",
  "rights",
  "children",
  "usa",
  "security",
  "cookies",
  "changes",
  "contact",
] as const;

/** The numbered entries under `key` (`key.1`, `key.2`, ...), as many as the translation has. */
function entriesOf(key: string, ending = ""): string[] {
  const entries: string[] = [];
  while (hasMessage(`${key}.${entries.length + 1}${ending}`))
    entries.push(`${key}.${entries.length + 1}`);
  return entries;
}

/** B11: the privacy notice people agree to at sign-up, which is also the privacy policy Google
 * Play asks for. A draft until a lawyer checks it (B14 "What this repository cannot do by
 * itself"). It may only say what the system really does: change both together, and
 * NOTICE_VERSION in the API with them. */
export function PrivacyNotice() {
  return (
    <div className={styles.layout}>
      <nav aria-label={t("privacy.contents")} className={styles.contents}>
        <p>{t("privacy.contents")}</p>
        <Contents />
      </nav>
      <article className={styles.sheet}>
        <h1>{t("privacy.title")}</h1>
        <p className={styles.lead}>{t("privacy.lead")}</p>
        <p className="muted">{t("privacy.updated")}</p>
        <Banner tone="warn">{t("privacy.draft")}</Banner>
        <details className={styles.foldedContents}>
          <summary>{t("privacy.contents")}</summary>
          <Contents />
        </details>
        <section className={styles.short} aria-labelledby="short-title">
          <h2 id="short-title">{t("privacy.short.title")}</h2>
          <ul>
            {entriesOf("privacy.short.points").map((point) => (
              <li key={point}>{t(point)}</li>
            ))}
          </ul>
        </section>
        {SECTIONS.map((section, index) => (
          <section key={section} id={section} aria-labelledby={`${section}-title`}>
            <h2 id={`${section}-title`}>
              {index + 1}. {t(`privacy.${section}.title`)}
            </h2>
            <Paragraphs of={`privacy.${section}.text`} />
            <Rows of={`privacy.${section}.rows`} />
            {section === "rights" && (
              <p>
                <Link href="/account">{t("privacy.open_account")}</Link>
              </p>
            )}
            {section === "cookies" && <CookieSettings />}
            {section === "contact" && SUPPORT_EMAIL && (
              <p>
                <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>
              </p>
            )}
            <Paragraphs of={`privacy.${section}.after`} />
          </section>
        ))}
      </article>
    </div>
  );
}

/** `replace`: one step back leaves the notice, however many parts were opened from here. */
function Contents() {
  return (
    <ol>
      {SECTIONS.map((section) => (
        <li key={section}>
          <Link href={`#${section}`} replace>
            {t(`privacy.${section}.title`)}
          </Link>
        </li>
      ))}
    </ol>
  );
}

function Paragraphs({ of }: { of: string }) {
  return entriesOf(of).map((paragraph) => <p key={paragraph}>{t(paragraph)}</p>);
}

/** Named entries: name beside text on a wide screen, above it on a phone. */
function Rows({ of }: { of: string }) {
  const rows = entriesOf(of, ".label");
  if (rows.length === 0) return null;
  return (
    <dl className={styles.rows}>
      {rows.map((row) => (
        <div key={row}>
          <dt>{t(`${row}.label`)}</dt>
          <dd>
            <p>{t(`${row}.text`)}</p>
            {hasMessage(`${row}.use`) && <p className="muted">{t(`${row}.use`)}</p>}
          </dd>
        </div>
      ))}
    </dl>
  );
}
