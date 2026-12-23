import { RequestsScreen } from "@/features/joining/requests-screen";
import { RequireRole } from "@/features/session/require-role";

/** `/staff/requests`: code requests and the gym code (USR-4, USR-5). Owner only. */
export default function RequestsPage() {
  return (
    <RequireRole roles={["owner"]}>
      <RequestsScreen />
    </RequireRole>
  );
}
