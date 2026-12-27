import { BellRing, IndianRupee, Users } from "lucide-react";
import { t } from "@/lib/i18n";
import { ButtonLink } from "@/components/ui/button";
import { Phone } from "./phone";
import { Showcase } from "./showcase";
import { SiteFrame } from "./site-frame";
import styles from "./home-page.module.css";

const FOR_GYMS = [
  { id: "members", icon: Users },
  { id: "payments", icon: IndianRupee },
  { id: "reminders", icon: BellRing },
] as const;

/** The public page at `/`: what the app does, shown in a phone, and the way in. The screens
 * come from the route, which builds them from the app's own components, so the features
 * stay apart and the pictures never drift from the product. */
export function HomePage({
  hero,
  workouts,
  checkIn,
  memberships,
  gymFigures,
}: {
  hero: React.ReactNode;
  workouts: React.ReactNode;
  checkIn: React.ReactNode;
  memberships: React.ReactNode;
  gymFigures: React.ReactNode;
}) {
  return (
    <SiteFrame>
      <section className={styles.hero}>
        <div className={styles.heroText}>
          <h1>{t("home.hero_title")}</h1>
          <p>{t("home.hero_lead")}</p>
          <div className={styles.actions}>
            <ButtonLink href="/signup" variant="primary">
              {t("home.start")}
            </ButtonLink>
            <ButtonLink href="#gyms">{t("home.for_owners")}</ButtonLink>
          </div>
        </div>
        <div className={styles.stage}>
          <Shapes />
          <Phone label={t("home.phone_home")} tilt="left">
            {hero}
          </Phone>
        </div>
      </section>

      <section id="members" className={styles.members} aria-labelledby="members-title">
        <h2 id="members-title" className={styles.sectionTitle}>
          {t("home.showcase_title")}
        </h2>
        <Showcase screens={{ workouts, check_in: checkIn, memberships }} />
      </section>

      <section id="gyms" className={styles.gyms} aria-labelledby="gyms-title">
        <div className={styles.gymsText}>
          <h2 id="gyms-title" className={styles.sectionTitle}>
            {t("home.gyms_title")}
          </h2>
          <ul className={styles.abilities}>
            {FOR_GYMS.map(({ id, icon: Icon }) => (
              <li key={id}>
                <span className={styles.abilityIcon}>
                  <Icon size={22} aria-hidden="true" />
                </span>
                {t(`home.gyms_${id}`)}
              </li>
            ))}
          </ul>
          <ButtonLink href="/for-gyms" variant="accent">
            {t("home.gyms_action")}
          </ButtonLink>
        </div>
        <div className={styles.board} role="img" aria-label={t("home.gyms_picture")}>
          <div inert>
            <span className={styles.sample}>{t("home.sample")}</span>
            {gymFigures}
          </div>
        </div>
      </section>
    </SiteFrame>
  );
}

/** Soft shapes behind the phone. */
function Shapes() {
  return (
    <div className={styles.shapes} aria-hidden="true">
      <span className={styles.disc} />
      <span className={styles.ring} />
      <span className={styles.tile} />
      <span className={styles.dots} />
    </div>
  );
}
