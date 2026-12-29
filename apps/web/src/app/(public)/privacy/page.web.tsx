import type { Metadata } from "next";
import { SiteFrame } from "@/features/home-page/site-frame";
import { PrivacyNotice } from "@/features/privacy/privacy-notice";
import { APP_NAME } from "@/lib/brand";
import { t } from "@/lib/i18n";

// Google Play checks that the page calls itself a privacy policy.
export const metadata: Metadata = {
  title: `${t("privacy.page_title")} · ${APP_NAME}`,
  description: t("privacy.page_description"),
};

/** The website's page; the phone app's is page.app.tsx. */
export default function PrivacyPage() {
  return (
    <SiteFrame>
      <PrivacyNotice />
    </SiteFrame>
  );
}
