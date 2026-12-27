import Link from "next/link";
import { ANATOMY_CREDIT } from "@gymee/exercise-3d";
import { t } from "@/lib/i18n";
import { ButtonLink } from "@/components/ui/button";
import { ProductivityDial } from "@/components/ui/productivity-dial";
import styles from "./home-page.module.css";

const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME ?? "Gym App";
// Shown only when set: an address nobody reads is worse than none.
const SUPPORT_EMAIL = process.env.NEXT_PUBLIC_SUPPORT_EMAIL ?? "";

const FEATURES = ["ledger", "reminders", "check_in", "fees", "training", "exercises"] as const;
const STEPS = ["one", "two", "three"] as const;
// Pictures made from our own exercise library (make stills), so we own them.
const STILLS = ["barbell-back-squat", "deadlift", "lat-pulldown"] as const;

/** The public page at `/`: what the app does, for gym owners and members, with the way
 * in. No sign-in, no cookies and no outside scripts. Claims are product facts only. */
export function HomePage() {
  return (
    <>
      <a href="#main" className={styles.skip}>
        {t("shell.skip_to_content")}
      </a>
      <header className={styles.header}>
        <div className={styles.bar}>
          <Link href="/" className={styles.brand}>
            {APP_NAME}
          </Link>
          <nav aria-label={t("home.nav_label")} className={styles.nav}>
            <a href="#features">{t("home.nav_features")}</a>
            <a href="#how">{t("home.nav_how")}</a>
            <a href="#exercises">{t("home.nav_exercises")}</a>
          </nav>
          <div className={styles.actions}>
            <Link href="/login" className={styles.signIn}>
              {t("home.sign_in")}
            </Link>
            <ButtonLink href="/signup" variant="primary">
              {t("home.start")}
            </ButtonLink>
          </div>
        </div>
      </header>

      <main id="main">
        <section className={styles.hero}>
          <div className={styles.heroText}>
            <h1 className={styles.title}>{t("home.hero_title")}</h1>
            <p className={styles.lead}>{t("home.hero_lead")}</p>
            <div className={styles.ctaRow}>
              <ButtonLink href="/signup" variant="primary">
                {t("home.start")}
              </ButtonLink>
              <ButtonLink href="/login">{t("home.sign_in")}</ButtonLink>
            </div>
            <dl className={styles.facts}>
              {(["free", "offline", "whatsapp"] as const).map((fact) => (
                <div key={fact}>
                  <dt>{t(`home.fact_${fact}_title`)}</dt>
                  <dd>{t(`home.fact_${fact}_body`)}</dd>
                </div>
              ))}
            </dl>
          </div>
          <figure className={styles.preview}>
            <p className={styles.example}>{t("home.preview_example")}</p>
            <ProductivityDial percent={83} caption={t("home.preview_caption")} />
            <figcaption>{t("home.preview_body")}</figcaption>
          </figure>
        </section>

        <section id="features" className={styles.section} aria-labelledby="features-title">
          <h2 id="features-title" className={styles.sectionTitle}>
            {t("home.features_title")}
          </h2>
          <p className={styles.sectionLead}>{t("home.features_lead")}</p>
          <ul className={styles.grid}>
            {FEATURES.map((feature) => (
              <li key={feature} className={styles.card}>
                <h3>{t(`home.feature_${feature}_title`)}</h3>
                <p>{t(`home.feature_${feature}_body`)}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="how" className={styles.section} aria-labelledby="how-title">
          <h2 id="how-title" className={styles.sectionTitle}>
            {t("home.how_title")}
          </h2>
          <ol className={styles.steps}>
            {STEPS.map((step, index) => (
              <li key={step} className={styles.step}>
                <span className={styles.number} aria-hidden="true">
                  {index + 1}
                </span>
                <h3>{t(`home.step_${step}_title`)}</h3>
                <p>{t(`home.step_${step}_body`)}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="exercises" className={styles.section} aria-labelledby="exercises-title">
          <h2 id="exercises-title" className={styles.sectionTitle}>
            {t("home.exercises_title")}
          </h2>
          <p className={styles.sectionLead}>{t("home.exercises_lead")}</p>
          <ul className={styles.stills}>
            {STILLS.map((slug) => (
              <li key={slug}>
                <figure>
                  {/* Plain img: small, already-sized stills served as they are. */}
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`/exercise-stills/${slug}.jpg`}
                    alt={t(`home.still_${slug.replaceAll("-", "_")}`)}
                    loading="lazy"
                    width={320}
                    height={320}
                  />
                  <figcaption>{t(`home.still_${slug.replaceAll("-", "_")}`)}</figcaption>
                </figure>
              </li>
            ))}
          </ul>
          <p className={styles.note}>{t("home.guidance_note")}</p>
          <p className={styles.note}>{ANATOMY_CREDIT}</p>
        </section>

        <section className={styles.closing} aria-labelledby="closing-title">
          <h2 id="closing-title">{t("home.closing_title")}</h2>
          <p>{t("home.closing_body")}</p>
          <ButtonLink href="/signup">{t("home.start")}</ButtonLink>
          <p className={styles.gyms}>
            {SUPPORT_EMAIL ? (
              <>
                {t("home.gyms_contact")} <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>
              </>
            ) : (
              t("home.gyms_no_contact")
            )}
          </p>
        </section>
      </main>

      <footer className={styles.footer}>
        <div className={styles.footerGrid}>
          <div>
            <p className={styles.footerBrand}>{APP_NAME}</p>
            <p>{t("home.footer_about")}</p>
          </div>
          <nav aria-label={t("home.footer_pages")}>
            <h2 className={styles.footerHeading}>{t("home.footer_pages")}</h2>
            <ul>
              <li>
                <a href="#features">{t("home.nav_features")}</a>
              </li>
              <li>
                <a href="#how">{t("home.nav_how")}</a>
              </li>
              <li>
                <Link href="/login">{t("home.sign_in")}</Link>
              </li>
              <li>
                <Link href="/signup">{t("home.start")}</Link>
              </li>
            </ul>
          </nav>
          <nav aria-label={t("home.footer_legal")}>
            <h2 className={styles.footerHeading}>{t("home.footer_legal")}</h2>
            <ul>
              <li>
                <Link href="/privacy">{t("home.footer_privacy")}</Link>
              </li>
            </ul>
          </nav>
          {SUPPORT_EMAIL && (
            <div>
              <h2 className={styles.footerHeading}>{t("home.footer_contact")}</h2>
              <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>
            </div>
          )}
        </div>
        <p className={styles.copyright}>© {APP_NAME}</p>
      </footer>
    </>
  );
}
