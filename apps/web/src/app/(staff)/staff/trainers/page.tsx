import { RequireRole } from "@/features/session/require-role";
import { OwnerTrainers } from "@/features/trainers/owner-trainers";

export default function TrainersPage() {
  return (
    <RequireRole roles={["owner"]}>
      <OwnerTrainers />
    </RequireRole>
  );
}
