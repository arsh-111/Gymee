"use client";

import { useState } from "react";
import { LocationCheckIn } from "./location-check-in";
import { OwnVisits } from "./own-visits";

/** Member home, attendance part: check in first, then this month's visits (B1). */
export function MemberAttendance() {
  const [version, setVersion] = useState(0);
  return (
    <>
      <LocationCheckIn onCheckedIn={() => setVersion((v) => v + 1)} />
      <OwnVisits version={version} />
    </>
  );
}
