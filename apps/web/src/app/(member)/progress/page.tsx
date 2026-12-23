import { PageHeader } from "@/components/ui/page-header";
import { OwnVisits } from "@/features/attendance/own-visits";
import { RequireMember } from "@/features/session/require-member";
import { t } from "@/lib/i18n";

/** `/progress` (APP-1, APP-3). Measurements (APP-4) join in phase 9. */
export default function ProgressPage() {
  return (
    <>
      <PageHeader title={t("shell.progress")} />
      <RequireMember>
        <OwnVisits />
      </RequireMember>
    </>
  );
}
