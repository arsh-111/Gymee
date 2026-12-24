import { Suspense } from "react";
import { OwnFeesScreen } from "@/features/billing/own-fees";
import { RequireMember } from "@/features/session/require-member";
import { OwnTrainingFees } from "@/features/trainers/training-fee";

/** `/fees`: the gym fee, then any training fee, kept apart (TRN-4). */
export default function FeesPage() {
  return (
    <RequireMember>
      <div className="stack">
        <Suspense>
          <OwnFeesScreen />
        </Suspense>
        <OwnTrainingFees />
      </div>
    </RequireMember>
  );
}
