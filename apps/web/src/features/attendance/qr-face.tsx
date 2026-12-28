import { t } from "@/lib/i18n";
import styles from "./attendance.module.css";

/** The entrance code and how to use it; a quiet square while the phone makes it. */
export function QrFace({ image }: { image: string | null }) {
  return (
    <div className={styles.qr}>
      {image ? (
        // A data URL made on this phone; next/image cannot optimise it.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={image} width={280} height={280} alt={t("qr.alt")} data-code-ready="true" />
      ) : (
        <div className={styles.qrPlaceholder} aria-busy="true" />
      )}
      <p className="muted">{t("qr.hint")}</p>
    </div>
  );
}
