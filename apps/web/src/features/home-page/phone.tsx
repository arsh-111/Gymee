import { t } from "@/lib/i18n";
import { Logo } from "@/components/ui/logo";
import styles from "./phone.module.css";

/** A phone drawn in CSS holding real app screens. The screen is `inert`: it shows the app
 * and is read out as one picture described by `label`, not as controls to use. */
export function Phone({
  label,
  tilt,
  children,
}: {
  label: string;
  tilt: "left" | "right";
  children: React.ReactNode;
}) {
  return (
    <div className={`${styles.scene} ${tilt === "left" ? styles.left : styles.right}`}>
      <div className={styles.phone} role="img" aria-label={label}>
        <div className={styles.glass} inert>
          <span className={styles.camera} />
          {children}
        </div>
      </div>
    </div>
  );
}

/** One app screen inside the phone: its top bar, content that runs off the bottom edge as
 * it does on a real phone, and the bottom menu. */
export function PhoneScreen({
  menu,
  children,
}: {
  menu: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className={styles.screen}>
      <div className={styles.top}>
        <span className={styles.brand}>
          <Logo />
        </span>
        <span className={styles.sample}>{t("home.sample")}</span>
      </div>
      <div className={styles.content}>{children}</div>
      <div className={styles.menu}>{menu}</div>
    </div>
  );
}
