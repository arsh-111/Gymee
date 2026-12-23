import styles from "./ui.module.css";

export function Card({
  children,
  dark = false,
  className = "",
  as: Tag = "section",
  ...rest
}: {
  children: React.ReactNode;
  dark?: boolean;
  className?: string;
  as?: "section" | "div" | "article";
} & React.HTMLAttributes<HTMLElement>) {
  return (
    <Tag className={`${styles.card} ${dark ? styles.cardDark : ""} ${className}`} {...rest}>
      {children}
    </Tag>
  );
}

/** A big number with a label under it, for home screens. */
export function Stat({ value, label }: { value: React.ReactNode; label: string }) {
  return (
    <div className={styles.stat}>
      <span className={styles.statValue}>{value}</span>
      <span className={styles.statLabel}>{label}</span>
    </div>
  );
}
