import { ANATOMY_CREDIT } from "@gymee/exercise-3d";
import Link from "next/link";
import { SUPPORT_EMAIL } from "@/lib/brand";
import { t } from "@/lib/i18n";
import { ButtonLink } from "@/components/ui/button";
import { CookieSettings } from "@/components/ui/cookie-choice";
import { Logo } from "@/components/ui/logo";
import styles from "./home-page.module.css";

/** The header and footer of the public pages. No sign-in, tracking or outside scripts. */
export function SiteFrame({ children }: { children: React.ReactNode }) {
  return (
    <div className={styles.site}>
      <a href="#main" className={styles.skip}>
        {t("shell.skip_to_content")}
      </a>
      <header className={styles.header}>
        <Link href="/" className={styles.brand}>
          <Logo />
        </Link>
        <nav aria-label={t("home.nav_label")} className={styles.nav}>
          <Link href="/#members" className={styles.section}>
            {t("home.nav_members")}
          </Link>
          <Link href="/#gyms" className={styles.section}>
            {t("home.nav_gyms")}
          </Link>
          <Link href="/login">{t("home.sign_in")}</Link>
        </nav>
        <ButtonLink href="/signup" variant="primary">
          {t("home.get_started")}
        </ButtonLink>
      </header>
      <main id="main">{children}</main>
      <footer className={styles.footer}>
        <div className={styles.footerRow}>
          <Link href="/" className={styles.brand}>
            <Logo />
          </Link>
          <nav aria-label={t("home.footer_label")} className={styles.footerLinks}>
            <Link href="/login">{t("home.sign_in")}</Link>
            <Link href="/signup">{t("home.create_account")}</Link>
            <Link href="/for-gyms">{t("home.nav_gyms")}</Link>
            <Link href="/privacy">{t("home.footer_privacy")}</Link>
            <CookieSettings />
            {SUPPORT_EMAIL && <a href={`mailto:${SUPPORT_EMAIL}`}>{t("home.footer_support")}</a>}
          </nav>
        </div>
        <p>{t("home.guidance_note")}</p>
        <p>{ANATOMY_CREDIT}</p>
      </footer>
    </div>
  );
}
