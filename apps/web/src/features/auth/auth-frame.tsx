import { Card } from "@/components/ui/card";
import styles from "./auth.module.css";

const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME ?? "Gym App";

export function AuthFrame({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <main className={styles.page} id="main">
      <div className={styles.panel}>
        <p className={styles.brand}>{APP_NAME}</p>
        <Card>
          <h1>{title}</h1>
          {children}
        </Card>
      </div>
    </main>
  );
}
