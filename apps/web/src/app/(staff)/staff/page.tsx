import { DashboardView } from "@/features/dashboard/dashboard";
import { StaffHomeScreen } from "@/features/staff/staff-home-screen";

export default function StaffHomePage() {
  return (
    <StaffHomeScreen>
      <DashboardView />
    </StaffHomeScreen>
  );
}
