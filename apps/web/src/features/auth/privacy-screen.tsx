import { t } from "@/lib/i18n";
import { Banner } from "@/components/ui/state-view";
import { AuthFrame } from "./auth-frame";

const SECTIONS = [
  "collect",
  "health",
  "location",
  "gyms",
  "trainers",
  "notifications",
  "keep",
  "rights",
] as const;

/** B11: the privacy notice people agree to at sign-up. A draft until a lawyer checks it
 * (B14 "What this repository cannot do by itself"). */
export function PrivacyScreen() {
  return (
    <AuthFrame title={t("privacy.title")}>
      <div className="stack">
        <Banner tone="warn">{t("privacy.draft")}</Banner>
        {SECTIONS.map((section) => (
          <section key={section} className="stack">
            <h2>{t(`privacy.${section}_title`)}</h2>
            <p>{t(`privacy.${section}_body`)}</p>
          </section>
        ))}
      </div>
    </AuthFrame>
  );
}
