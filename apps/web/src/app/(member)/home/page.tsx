import { MemberAttendance } from "@/features/attendance/member-attendance";
import { MemberHomeScreen } from "@/features/member-home/member-home-screen";

export default function MemberHomePage() {
  return (
    <MemberHomeScreen>
      <MemberAttendance />
    </MemberHomeScreen>
  );
}
