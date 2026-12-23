"use client";

import { t } from "@/lib/i18n";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useSession } from "./use-session";

/** USR-7: gym pages show only to a member of the chosen gym. The server refuses the
 * calls anyway; this shows the way in instead of an error. */
export function RequireMember({
  children,
  fallback,
}: {
  children: React.ReactNode;
  /** Shown instead of the way in, for pages that have more than the gym part. */
  fallback?: React.ReactNode;
}) {
  const { activeGym } = useSession();
  if (activeGym?.roles.includes("member")) return <>{children}</>;
  if (fallback !== undefined) return <>{fallback}</>;
  return (
    <Card className="stack">
      <h2>{t("join.members_only")}</h2>
      <p className="muted">{t("join.prompt_body")}</p>
      <div>
        <ButtonLink href="/join" variant="primary">
          {t("join.enter_code")}
        </ButtonLink>
      </div>
    </Card>
  );
}
