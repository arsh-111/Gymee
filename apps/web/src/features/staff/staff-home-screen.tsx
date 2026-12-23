"use client";

import { t } from "@/lib/i18n";
import { PageHeader } from "@/components/ui/page-header";
import { useSession } from "@/features/session/use-session";
import { SetupChecklist } from "@/features/setup/setup-checklist";

/** Staff home: greeting, the owner's setup checklist, then the dashboard given by the route. */
export function StaffHomeScreen({ children }: { children?: React.ReactNode }) {
  const { activeGym, me } = useSession();
  const isOwner = activeGym?.roles.includes("owner") ?? false;
  return (
    <>
      <PageHeader
        title={t("staff_home.greeting", { name: me.data?.name ?? "" })}
        subtitle={activeGym?.name}
      />
      <div className="stack">
        {isOwner && <SetupChecklist />}
        {children}
      </div>
    </>
  );
}
