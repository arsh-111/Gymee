"use client";

import { ScheduleEditor } from "@/features/training/schedule-editor";
import { FromAddress } from "@/lib/from-address";

/** `/plan/edit` (USR-11). `?new=1` starts an empty schedule of the person's own. */
export default function EditPlanPage() {
  return (
    <FromAddress name="new">{(isNew) => <ScheduleEditor isNew={isNew === "1"} />}</FromAddress>
  );
}
