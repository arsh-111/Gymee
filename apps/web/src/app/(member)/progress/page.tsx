import { PageHeader } from "@/components/ui/page-header";
import { OwnVisits } from "@/features/attendance/own-visits";
import { RequireMember } from "@/features/session/require-member";
import { Measurements } from "@/features/training/measurements";
import { TrainingStats } from "@/features/training/training-stats";
import { t } from "@/lib/i18n";

/** `/progress` (APP-1, APP-3, APP-4, USR-13): training stats and measurements for everyone;
 * visits only for gym members. */
export default function ProgressPage() {
  return (
    <>
      <PageHeader title={t("shell.progress")} />
      <div className="stack">
        <TrainingStats />
        <Measurements />
        <RequireMember fallback={null}>
          <OwnVisits detailed />
        </RequireMember>
      </div>
    </>
  );
}
