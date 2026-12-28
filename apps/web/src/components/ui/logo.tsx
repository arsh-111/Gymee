import { APP_NAME } from "@/lib/brand";
import styles from "./ui.module.css";

/** The product's name as its logo: ink letters and an apricot full stop. The full stop is
 * drawn, not typed, so screen readers say only the name. Its size follows the text around it. */
export function Logo() {
  return <span className={styles.logo}>{APP_NAME}</span>;
}
