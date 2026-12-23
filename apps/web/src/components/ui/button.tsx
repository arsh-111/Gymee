import type { ButtonHTMLAttributes } from "react";
import Link from "next/link";
import styles from "./ui.module.css";

type Variant = "primary" | "secondary" | "accent" | "ghost" | "danger";

/** A 48 px button. Use `primary` for the one main action on a screen (B7). */
export function Button({
  variant = "secondary",
  fullWidth = false,
  className = "",
  type = "button",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; fullWidth?: boolean }) {
  const classes = [styles.button, styles[variant], fullWidth ? styles.full : "", className];
  return <button type={type} className={classes.join(" ")} {...rest} />;
}

/** A link that looks like a button. */
export function ButtonLink({
  href,
  variant = "secondary",
  fullWidth = false,
  children,
}: {
  href: string;
  variant?: Variant;
  fullWidth?: boolean;
  children: React.ReactNode;
}) {
  const classes = [styles.button, styles[variant], fullWidth ? styles.full : ""];
  return (
    <Link href={href} className={classes.join(" ")}>
      {children}
    </Link>
  );
}
