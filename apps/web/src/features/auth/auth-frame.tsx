import Link from "next/link";
import { t } from "@/lib/i18n";
import { Card } from "@/components/ui/card";
import { LegalLinks } from "@/components/ui/cookie-choice";
import { Logo } from "@/components/ui/logo";
import styles from "./auth.module.css";

export function AuthFrame({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <main className={styles.page} id="main">
      <div className={styles.panel}>
        <Link href="/" className={styles.brand}>
          {/* eslint-disable-next-line @next/next/no-img-element -- a tiny SVG needs no resizing */}
          <img src="/icon.svg" alt="" width={72} height={72} />
          <Logo />
        </Link>
        <p className={styles.tagline}>{t("shell.tagline")}</p>
        <Card>
          <h1>{title}</h1>
          {children}
        </Card>
        <LegalLinks />
      </div>
    </main>
  );
}
