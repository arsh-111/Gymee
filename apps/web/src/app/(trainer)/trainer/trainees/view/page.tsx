"use client";

import { TraineeDetail } from "@/features/trainers/trainee-detail";
import { FromAddress } from "@/lib/from-address";

/** `/trainer/trainees/view?id=` */
export default function TraineePage() {
  return <FromAddress name="id">{(id) => <TraineeDetail engagementId={id} />}</FromAddress>;
}
