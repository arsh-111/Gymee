import { Suspense } from "react";
import { MemberVisits } from "@/features/attendance/member-visits";
import { PrintCard } from "@/features/attendance/print-card";
import { RfidCard } from "@/features/attendance/rfid-card";
import { MemberBilling } from "@/features/billing/member-billing";
import { MemberDetailScreen } from "@/features/members/member-detail-screen";

export default async function MemberPage({ params }: PageProps<"/staff/members/[id]">) {
  const { id } = await params;
  return (
    <Suspense>
      <MemberDetailScreen memberId={id}>
        <MemberVisits memberId={id} />
        <PrintCard memberId={id} />
        <RfidCard memberId={id} />
        <MemberBilling memberId={id} />
      </MemberDetailScreen>
    </Suspense>
  );
}
