import { AnalyticsScreen } from "@/features/analytics/analytics-screen";
import { RequireRole } from "@/features/session/require-role";

export default function AnalyticsPage() {
  return (
    <RequireRole roles={["owner"]}>
      <AnalyticsScreen />
    </RequireRole>
  );
}
