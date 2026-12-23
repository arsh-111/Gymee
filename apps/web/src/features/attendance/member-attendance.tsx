"use client";

import { useState } from "react";
import { LocationCheckIn } from "./location-check-in";
import { MemberQrCode } from "./member-qr-code";
import { OwnVisits } from "./own-visits";

/** Member home, attendance part (B1, B6): check in first, then this month's visits. The
 * QR code shows first until a location check-in succeeds, then one tap away. */
export function MemberAttendance() {
  const [version, setVersion] = useState(0);
  const [isQrOpen, setIsQrOpen] = useState(true);
  return (
    <>
      <LocationCheckIn
        onCheckedIn={() => {
          setVersion((v) => v + 1);
          setIsQrOpen(false);
        }}
      />
      <MemberQrCode isOpen={isQrOpen} onToggle={() => setIsQrOpen((open) => !open)} />
      <OwnVisits version={version} />
    </>
  );
}
