import { t } from "@/lib/i18n";
import styles from "./ui.module.css";

const SIZE = 168;
const CENTER = SIZE / 2;
const RADIUS = 68;
const STROKE = 18;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/** Arc length for a percentage, clamped to 0–100. */
export function dialArc(percent: number): number {
  return (Math.min(100, Math.max(0, percent)) / 100) * CIRCUMFERENCE;
}

/**
 * The "weight plate" dial (B7): the product's signature. A plate with a centre hole,
 * filled clockwise by the productivity rate. `null` means too early to say (B9).
 */
export function ProductivityDial({
  percent,
  caption,
}: {
  percent: number | null;
  caption?: string;
}) {
  const label =
    percent === null ? t("productivity.too_early") : t("productivity.rate", { percent });
  return (
    <figure className={styles.dial} style={{ margin: 0 }}>
      <svg width={SIZE} height={SIZE} viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={label}>
        <circle cx={CENTER} cy={CENTER} r={CENTER - 2} fill="var(--sage)" />
        <circle
          cx={CENTER}
          cy={CENTER}
          r={RADIUS}
          fill="none"
          stroke="var(--idle-bg)"
          strokeWidth={STROKE}
        />
        {percent !== null && (
          <circle
            cx={CENTER}
            cy={CENTER}
            r={RADIUS}
            fill="none"
            stroke="var(--primary)"
            strokeWidth={STROKE}
            strokeLinecap={percent > 0 ? "round" : "butt"}
            strokeDasharray={`${dialArc(percent)} ${CIRCUMFERENCE}`}
            transform={`rotate(-90 ${CENTER} ${CENTER})`}
          />
        )}
        <circle cx={CENTER} cy={CENTER} r={RADIUS - STROKE / 2 - 4} fill="var(--surface)" />
        <text x={CENTER} y={CENTER + 4} textAnchor="middle" className={styles.dialValue}>
          {percent === null ? "–" : `${percent}%`}
        </text>
        <text x={CENTER} y={CENTER + 24} textAnchor="middle" className={styles.dialCaption}>
          {percent === null ? t("productivity.too_early_short") : t("productivity.short")}
        </text>
      </svg>
      {caption && <figcaption className="muted small">{caption}</figcaption>}
    </figure>
  );
}
