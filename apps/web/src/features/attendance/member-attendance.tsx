"use client";

import { useState } from "react";
import { LocationCheckIn } from "./location-check-in";
import { MemberQrCode } from "./member-qr-code";
import { OwnVisits } from "./own-visits";
import styles from "./attendance.module.css";

/** Member home (B1): this week first, which also shows a new check-in, then the check-in
 * with the QR code, then the home's other parts (`children`), beside them on wide screens.
 * The QR code is open until a location check-in succeeds, then one tap away. */
export function MemberAttendance({ children }: { children: React.ReactNode }) {
  const [version, setVersion] = useState(0);
  const [isQrOpen, setIsQrOpen] = useState(true);
  return (
    <>
      <OwnVisits version={version} />
      <div className={styles.homeParts}>
        <div className="stack">
          <LocationCheckIn
            onCheckedIn={() => {
              setVersion((v) => v + 1);
              setIsQrOpen(false);
            }}
          />
          <MemberQrCode isOpen={isQrOpen} onToggle={() => setIsQrOpen((open) => !open)} />
        </div>
        <div className="stack">{children}</div>
      </div>
    </>
  );
}
