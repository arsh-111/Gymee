"use client";

import Link from "next/link";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

/** The person's own join requests (USR-3, USR-4): open ones can be cancelled. Nothing
 * about the gym itself shows until the owner approves (USR-7). */
export function OwnRequests({ isCompact = false }: { isCompact?: boolean }) {
  const requests = useApi(async () => unwrap(await api.GET("/api/v1/me/join-requests")), []);
  const { isBusy, error, run } = useFormAction();
  const shown = (requests.data ?? []).filter((request) =>
    isCompact ? request.status === "open" : true,
  );
  if (shown.length === 0) return null;

  async function cancel(requestId: string) {
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/me/join-requests/{request_id}/cancel", {
          params: { path: { request_id: requestId } },
        }),
      ),
    );
    if (done) requests.reload();
  }

  return (
    <Card className="stack">
      <h2>{t("join.your_requests")}</h2>
      <FormError error={error} />
      <ul className="stack" aria-label={t("join.your_requests")}>
        {shown.map((request) => (
          <li key={request.id} className="spread">
            <span>
              <strong>{request.gym_name}</strong>, {request.gym_city}
              <br />
              <span className="muted small">
                {t(`join.state_${request.status}`)}
                {request.status === "open" &&
                  ` · ${t("join.expires", { date: formatDate(request.expires_at.slice(0, 10)) })}`}
              </span>
            </span>
            {request.status === "open" && !isCompact && (
              <Button variant="secondary" onClick={() => void cancel(request.id)} disabled={isBusy}>
                {t("join.cancel")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {isCompact && <Link href="/join">{t("join.see_requests")}</Link>}
    </Card>
  );
}

/** Home for a person without a gym (USR-9): the way in to a gym, and any waiting request. */
export function JoinPrompt() {
  return (
    <>
      <Card className="stack">
        <h2>{t("join.prompt_title")}</h2>
        <p className="muted">{t("join.prompt_body")}</p>
        <div>
          <ButtonLink href="/join" variant="primary">
            {t("join.enter_code")}
          </ButtonLink>
        </div>
      </Card>
      <OwnRequests isCompact />
    </>
  );
}
