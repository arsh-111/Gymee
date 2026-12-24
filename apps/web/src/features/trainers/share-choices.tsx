"use client";

import { t } from "@/lib/i18n";
import { CheckboxField } from "@/components/ui/field";
import { useSession } from "@/features/session/use-session";
import { SHARES, type Share } from "./labels";
import styles from "./trainers.module.css";

/** USR-14: what a trainer may see, chosen by the person. Attendance is gym data and
 * always visible to an accepted trainer (Part A roles), so it is not a choice here. */
export function ShareChoices({
  trainerName,
  value,
  onChange,
}: {
  trainerName: string;
  value: Share[];
  onChange: (shares: Share[]) => void;
}) {
  // APP-6: the diet choice shows only while diet plans are on.
  const hasDiet = useSession().activeGym?.features.diet_plans ?? false;
  return (
    <fieldset className={styles.choices}>
      <legend className={styles.legend}>{t("coaching.share_title", { name: trainerName })}</legend>
      {SHARES.filter((share) => share !== "diet" || hasDiet).map((share) => (
        <CheckboxField
          key={share}
          label={t(`coaching.share_${share}`)}
          checked={value.includes(share)}
          onChange={(e) =>
            onChange(e.target.checked ? [...value, share] : value.filter((s) => s !== share))
          }
        />
      ))}
      <p className="muted small">{t("coaching.share_hint")}</p>
    </fieldset>
  );
}
