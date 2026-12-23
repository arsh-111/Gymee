import { Suspense } from "react";
import { MemberBilling } from "@/features/billing/member-billing";
import { MemberDetailScreen } from "@/features/members/member-detail-screen";

export default async function MemberPage({ params }: PageProps<"/staff/members/[id]">) {
  const { id } = await params;
  return (
    <Suspense>
      <MemberDetailScreen memberId={id}>
        <MemberBilling memberId={id} />
      </MemberDetailScreen>
    </Suspense>
  );
}
