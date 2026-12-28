import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import styles from "./ui.module.css";

export type TabItem = { href: string; label: string; icon: LucideIcon; isCurrent: boolean };

/** The phone's bottom menu: at most five choices, each an icon with its word. `isPreview`
 * draws the same menu without links, for the phone on the public home page. */
export function TabBar({
  items,
  isPreview = false,
  children,
}: {
  items: TabItem[];
  isPreview?: boolean;
  /** One more choice that is not a link, such as "More". */
  children?: React.ReactNode;
}) {
  return (
    <div className={styles.tabBar}>
      {items.map(({ href, label, icon, isCurrent }) => {
        const shared = {
          className: styles.tab,
          "aria-current": isCurrent ? ("page" as const) : undefined,
        };
        const face = <TabFace icon={icon} label={label} />;
        return isPreview ? (
          <span key={href} {...shared}>
            {face}
          </span>
        ) : (
          <Link key={href} href={href} {...shared}>
            {face}
          </Link>
        );
      })}
      {children}
    </div>
  );
}

function TabFace({ icon: Icon, label }: { icon: LucideIcon; label: string }) {
  return (
    <>
      <span className={styles.tabMark}>
        <Icon size={21} aria-hidden="true" />
      </span>
      {label}
    </>
  );
}

/** A choice in the bottom menu that opens something instead of going somewhere. */
export function TabButton({
  icon,
  label,
  isCurrent,
  onClick,
}: {
  icon: LucideIcon;
  label: string;
  isCurrent: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className={styles.tab}
      aria-haspopup="dialog"
      aria-current={isCurrent ? "page" : undefined}
      onClick={onClick}
    >
      <TabFace icon={icon} label={label} />
    </button>
  );
}
