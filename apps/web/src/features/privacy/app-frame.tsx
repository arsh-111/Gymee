"use client";

import { ArrowLeft } from "lucide-react";
import { useRouter } from "next/navigation";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { CookieSettings } from "@/components/ui/cookie-choice";
import styles from "./privacy.module.css";

/** The notice in the phone app. Sign-up and the account page both open it, signed in or not,
 * so it has no menu, only the way back to where the person was. */
export function AppFrame({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  return (
    <main id="main" className={styles.appPage}>
      <div className={styles.appBar}>
        <Button variant="ghost" onClick={() => router.back()}>
          <ArrowLeft size={20} aria-hidden="true" />
          {t("common.back")}
        </Button>
      </div>
      {children}
      <div className={styles.appEnd}>
        <CookieSettings />
      </div>
    </main>
  );
}
