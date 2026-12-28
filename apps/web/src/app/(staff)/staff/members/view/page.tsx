"use client";

import { MemberVisits } from "@/features/attendance/member-visits";
import { PrintCard } from "@/features/attendance/print-card";
import { RfidCard } from "@/features/attendance/rfid-card";
import { MemberBilling } from "@/features/billing/member-billing";
import { MemberDetailScreen } from "@/features/members/member-detail-screen";
import { FromAddress } from "@/lib/from-address";

/** `/staff/members/view?id=` */
export default function MemberPage() {
  return (
    <FromAddress name="id">
      {(id) => (
        <MemberDetailScreen memberId={id}>
          <MemberVisits memberId={id} />
          <PrintCard memberId={id} />
          <RfidCard memberId={id} />
          <MemberBilling memberId={id} />
        </MemberDetailScreen>
      )}
    </FromAddress>
  );
}
