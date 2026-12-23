"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { t } from "@/lib/i18n";
import { ErrorState } from "@/components/ui/state-view";
import { homeFor, useSession } from "./use-session";

/**
 * Shows children only to the allowed roles. The server checks again on every call
 * (AUTH-3); this only avoids showing a screen that would fail.
 */
export function RequireRole({
  roles,
  platform = false,
  children,
}: {
  roles?: string[];
  platform?: boolean;
  children: React.ReactNode;
}) {
  const { me, activeGym } = useSession();
  const router = useRouter();
  const isSignedOut = me.error?.status === 401;
  const isAllowed = platform
    ? Boolean(me.data?.is_platform_admin)
    : !roles || Boolean(activeGym?.roles.some((role) => roles.includes(role)));

  useEffect(() => {
    if (isSignedOut) {
      // Back here after signing in, e.g. a gym's join link opened before having an account.
      const here = `${window.location.pathname}${window.location.search}`;
      router.replace(`/login?next=${encodeURIComponent(here)}`);
    } else if (me.data && !isAllowed) router.replace(homeFor(me.data, activeGym?.gym_id));
  }, [isSignedOut, isAllowed, me.data, activeGym, router]);

  if (me.error && !isSignedOut) return <ErrorState error={me.error} onRetry={me.reload} />;
  if (!me.data || !isAllowed) {
    return (
      <p role="status" style={{ padding: 24 }}>
        {t("common.loading")}
      </p>
    );
  }
  return <>{children}</>;
}
