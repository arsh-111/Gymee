import { SUPPORT_EMAIL } from "@/lib/brand";
import { t } from "@/lib/i18n";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SiteFrame } from "./site-frame";
import styles from "./home-page.module.css";

const ABILITIES = ["members", "check_in", "fees", "reminders", "trainers", "figures"] as const;
const STEPS = ["register", "plans", "members"] as const;

/** `/for-gyms`: what an owner gets and how a gym starts. Gyms are registered by the platform
 * administrator (GYM-1), so this asks the owner to write to us; there is no form that would
 * promise more. */
export function ForGymsPage() {
  return (
    <SiteFrame>
      <div className={styles.details}>
        <header>
          <h1>{t("for_gyms.title")}</h1>
          <p>{t("for_gyms.lead")}</p>
        </header>
        <section aria-labelledby="start-title">
          <h2 id="start-title">{t("for_gyms.start_title")}</h2>
          <ol className={styles.steps}>
            {STEPS.map((step, index) => (
              <li key={step}>
                <span className={styles.number} aria-hidden="true">
                  {index + 1}
                </span>
                <div>
                  <h3>{t(`for_gyms.step_${step}_title`)}</h3>
                  <p>{t(`for_gyms.step_${step}_body`)}</p>
                </div>
              </li>
            ))}
          </ol>
          <Card dark className={styles.contact}>
            <p>{t(SUPPORT_EMAIL ? "for_gyms.contact" : "for_gyms.contact_later")}</p>
            {SUPPORT_EMAIL && (
              <ButtonLink href={`mailto:${SUPPORT_EMAIL}`} variant="accent">
                {SUPPORT_EMAIL}
              </ButtonLink>
            )}
          </Card>
        </section>
        <section aria-labelledby="abilities-title">
          <h2 id="abilities-title">{t("for_gyms.abilities_title")}</h2>
          <ul className={styles.abilityGrid}>
            {ABILITIES.map((ability) => (
              <li key={ability}>
                <h3>{t(`for_gyms.${ability}_title`)}</h3>
                <p>{t(`for_gyms.${ability}_body`)}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </SiteFrame>
  );
}
