import { ImportScreen } from "@/features/members/import-screen";
import { RequireRole } from "@/features/session/require-role";

export default function ImportPage() {
  return (
    <RequireRole roles={["owner"]}>
      <ImportScreen />
    </RequireRole>
  );
}
