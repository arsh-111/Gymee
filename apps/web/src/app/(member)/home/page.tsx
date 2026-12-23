import { MemberAttendance } from "@/features/attendance/member-attendance";
import { PlanSummary } from "@/features/billing/own-fees";
import { MemberHomeScreen } from "@/features/member-home/member-home-screen";

export default function MemberHomePage() {
  return (
    <MemberHomeScreen>
      <PlanSummary />
      <MemberAttendance />
    </MemberHomeScreen>
  );
}
