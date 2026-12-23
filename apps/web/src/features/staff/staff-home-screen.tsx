"use client";

import { t } from "@/lib/i18n";
import { PageHeader } from "@/components/ui/page-header";
import { useSession } from "@/features/session/use-session";

/** Staff home. The owner dashboard (DSH-1, 2, 3, 5) replaces this body in phase 7. */
export function StaffHomeScreen() {
  const { activeGym, me } = useSession();
  return (
    <PageHeader
      title={t("staff_home.greeting", { name: me.data?.name ?? "" })}
      subtitle={activeGym?.name}
    />
  );
}
