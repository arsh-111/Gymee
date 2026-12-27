import Link from "next/link";
import { APP_NAME } from "@/lib/brand";
import { Card } from "@/components/ui/card";
import styles from "./auth.module.css";

export function AuthFrame({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <main className={styles.page} id="main">
      <div className={styles.panel}>
        <Link href="/" className={styles.brand}>
          {APP_NAME}
        </Link>
        <Card>
          <h1>{title}</h1>
          {children}
        </Card>
      </div>
    </main>
  );
}
