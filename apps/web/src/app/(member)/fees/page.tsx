import { Suspense } from "react";
import { OwnFeesScreen } from "@/features/billing/own-fees";
import { RequireMember } from "@/features/session/require-member";

export default function FeesPage() {
  return (
    <RequireMember>
      <Suspense>
        <OwnFeesScreen />
      </Suspense>
    </RequireMember>
  );
}
