import { RequireRole } from "@/features/session/require-role";
import { GymSettingsScreen } from "@/features/setup/gym-settings-screen";

export default function GymSettingsPage() {
  return (
    <RequireRole roles={["owner"]}>
      <GymSettingsScreen />
    </RequireRole>
  );
}
