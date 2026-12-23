import { RequireRole } from "@/features/session/require-role";
import { DevicesScreen } from "@/features/devices/devices-screen";

export default function DevicesPage() {
  return (
    <RequireRole roles={["owner"]}>
      <DevicesScreen />
    </RequireRole>
  );
}
