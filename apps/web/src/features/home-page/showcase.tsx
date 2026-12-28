"use client";

import { Dumbbell, ScanLine, Wallet } from "lucide-react";
import { useRef, useState } from "react";
import { t } from "@/lib/i18n";
import { Phone } from "./phone";
import styles from "./home-page.module.css";

const FEATURES = [
  { id: "workouts", icon: Dumbbell },
  { id: "check_in", icon: ScanLine },
  { id: "memberships", icon: Wallet },
] as const;
type FeatureId = (typeof FEATURES)[number]["id"];

/** Three features as tabs; the phone shows the chosen one. Only that screen is on the page,
 * so the pictures of the others load when they are first chosen. */
export function Showcase({ screens }: { screens: Record<FeatureId, React.ReactNode> }) {
  const [chosen, setChosen] = useState<FeatureId>("workouts");
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);

  function onKeyDown(event: React.KeyboardEvent) {
    const last = FEATURES.length - 1;
    const now = FEATURES.findIndex((feature) => feature.id === chosen);
    const next = {
      ArrowRight: now === last ? 0 : now + 1,
      ArrowDown: now === last ? 0 : now + 1,
      ArrowLeft: now === 0 ? last : now - 1,
      ArrowUp: now === 0 ? last : now - 1,
      Home: 0,
      End: last,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setChosen(FEATURES[next].id);
    tabs.current[next]?.focus();
  }

  return (
    <div className={styles.showcase}>
      <div
        role="tablist"
        aria-label={t("home.showcase_title")}
        className={styles.tabs}
        onKeyDown={onKeyDown}
      >
        {FEATURES.map(({ id, icon: Icon }, index) => (
          <button
            key={id}
            ref={(element) => {
              tabs.current[index] = element;
            }}
            type="button"
            role="tab"
            id={`tab-${id}`}
            aria-selected={id === chosen}
            aria-controls="showcase-panel"
            tabIndex={id === chosen ? 0 : -1}
            className={styles.tab}
            onClick={() => setChosen(id)}
          >
            <span className={styles.tabIcon}>
              <Icon size={22} aria-hidden="true" />
            </span>
            <span className={styles.tabName}>{t(`home.tab_${id}`)}</span>
          </button>
        ))}
      </div>
      <div
        role="tabpanel"
        id="showcase-panel"
        aria-labelledby={`tab-${chosen}`}
        className={styles.panel}
      >
        <p className={styles.panelLine}>{t(`home.tab_${chosen}_line`)}</p>
        <Phone label={t(`home.phone_${chosen}`)} tilt="right">
          <div key={chosen} className={styles.arriving}>
            {screens[chosen]}
          </div>
        </Phone>
      </div>
    </div>
  );
}
