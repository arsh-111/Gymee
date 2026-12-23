"use client";

import { formatTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { StateView } from "@/components/ui/state-view";

type InboxMessage = {
  id: string;
  channel: string;
  to: string;
  template: string;
  text: string;
  sent_at: string;
  document_url: string | null;
};

/** Development only: what the fake WhatsApp and SMS providers would have sent. */
export function DevInboxScreen() {
  const inbox = useApi(
    async () => {
      const response = await fetch("/api/v1/dev/inbox", { credentials: "include" });
      if (!response.ok) throw new Error("inbox unavailable");
      return (await response.json()) as InboxMessage[];
    },
    [],
    { refreshMs: 3000 },
  );
  return (
    <main id="main" style={{ maxWidth: 760, margin: "0 auto", padding: 24 }}>
      <PageHeader
        title={t("dev.inbox_title")}
        subtitle={t("dev.inbox_subtitle")}
        action={<Button onClick={inbox.reload}>{t("dev.refresh")}</Button>}
      />
      <StateView
        loadable={inbox}
        isEmpty={(list) => list.length === 0}
        empty={<p>{t("dev.empty")}</p>}
      >
        {(list) => (
          <div className="stack">
            {list.map((message) => (
              <Card key={message.id} as="article">
                <p className="muted small">
                  {message.channel} · {message.to} · {message.template} ·{" "}
                  {formatTime(message.sent_at)}
                </p>
                <p style={{ margin: 0 }}>{message.text}</p>
                {message.document_url && (
                  <a href={message.document_url} target="_blank" rel="noreferrer">
                    {t("dev.open_document")}
                  </a>
                )}
              </Card>
            ))}
          </div>
        )}
      </StateView>
    </main>
  );
}
