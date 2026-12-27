"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { t } from "@/lib/i18n";
import { reloadTo } from "@/lib/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";

const CALLBACK_PATH = "/api/v1/auth/google/callback";

/** The code the fake Google provider expects; keep in step with fake_code in
 * apps/api/app/integrations/google/fake.py. */
function fakeCode(email: string, name: string, nonce: string): string {
  const bytes = new TextEncoder().encode(JSON.stringify({ email, name, nonce }));
  const base64 = btoa(String.fromCharCode(...bytes));
  return base64.replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

/**
 * Development only (AUTH-7): stands in for Google's account chooser. The API sends the
 * browser here only when GOOGLE_SIGN_IN_PROVIDER is fake, which production refuses, and
 * the code it sends back is accepted only by the fake provider.
 */
export function FakeGoogle() {
  const params = useSearchParams();
  const [email, setEmail] = useState("asha@example.com");
  const [name, setName] = useState("Asha Rao");
  const state = params.get("state") ?? "";
  const nonce = params.get("nonce") ?? "";

  function answer(query: Record<string, string>) {
    // Only ever back to our own callback, whatever redirect_uri says.
    reloadTo(`${CALLBACK_PATH}?${new URLSearchParams({ ...query, state })}`);
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    answer({ code: fakeCode(email.trim(), name.trim(), nonce) });
  }

  return (
    <>
      <PageHeader title={t("google.dev_title")} subtitle={t("google.dev_body")} />
      <Card>
        <form className="stack" onSubmit={submit}>
          <TextField
            label={t("google.dev_email")}
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <TextField
            label={t("google.dev_name")}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <div className="row">
            <Button type="submit" variant="primary" disabled={!email.trim()}>
              {t("google.dev_continue")}
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => answer({ error: "access_denied" })}
            >
              {t("google.dev_cancel")}
            </Button>
          </div>
        </form>
      </Card>
    </>
  );
}
