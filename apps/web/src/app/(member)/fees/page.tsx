import { OwnFeesScreen } from "@/features/billing/own-fees";
import { RequireMember } from "@/features/session/require-member";

export default function FeesPage() {
  return (
    <RequireMember>
      <OwnFeesScreen />
    </RequireMember>
  );
}
