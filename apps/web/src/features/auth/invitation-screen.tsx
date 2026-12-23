"use client";

import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button, ButtonLink } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { AuthFrame } from "./auth-frame";
import { goHome } from "./go-home";
import { useFormAction } from "./use-form-action";

/** GYM-4, USR-2, TRN-9: accept an invitation by proving the number; staff set a password. */
export function InvitationScreen({ token }: { token: string }) {
  const invitation = useApi(
    async () =>
      unwrap(await api.GET("/api/v1/invitations/{token}", { params: { path: { token } } })),
    [token],
  );
  const [isCodeSent, setIsCodeSent] = useState(false);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [isDeclined, setIsDeclined] = useState(false);
  const { isBusy, error, run } = useFormAction();

  async function decline() {
    if (!window.confirm(t("invite.confirm_decline"))) return;
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/invitations/{token}/decline", { params: { path: { token } } }),
      ),
    );
    if (done) setIsDeclined(true);
  }

  async function sendCode() {
    const sent = await run(async () =>
      unwrap(
        await api.POST("/api/v1/invitations/{token}/send-code", { params: { path: { token } } }),
      ),
    );
    if (sent) setIsCodeSent(true);
  }

  async function accept(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/invitations/{token}/accept", {
          params: { path: { token } },
          body: { code, password: password || null },
        }),
      ),
    );
    if (done) await goHome();
  }

  return (
    <AuthFrame title={t("invite.title")}>
      <StateView loadable={invitation}>
        {(view) =>
          view.state !== "valid" || isDeclined ? (
            <div className="stack">
              <Banner tone="bad">
                {t(`invite.state_${isDeclined ? "declined" : view.state}`)}
              </Banner>
              <ButtonLink href="/login">{t("invite.go_to_sign_in")}</ButtonLink>
            </div>
          ) : (
            <form className="stack" onSubmit={accept} noValidate>
              <p>
                {t("invite.intro", {
                  name: view.name,
                  gym: view.gym_name,
                  city: view.gym_city,
                  role: t(`roles.${view.role}`),
                })}
              </p>
              <p className="muted">{t("invite.code_to", { mobile: view.mobile_masked })}</p>
              <FormError error={error} />
              {!isCodeSent ? (
                <Button
                  variant="primary"
                  fullWidth
                  onClick={() => void sendCode()}
                  disabled={isBusy}
                >
                  {t("login.send_code")}
                </Button>
              ) : (
                <>
                  <TextField
                    label={t("login.code")}
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    required
                  />
                  {view.needs_password && (
                    <TextField
                      label={t("invite.choose_password")}
                      hint={t("invite.password_hint")}
                      type="password"
                      autoComplete="new-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                    />
                  )}
                  <Button type="submit" variant="primary" fullWidth disabled={isBusy}>
                    {t("invite.accept")}
                  </Button>
                </>
              )}
              {/* USR-2: an existing account can say no; the gym's record stays as staff made it. */}
              <Button variant="ghost" fullWidth onClick={() => void decline()} disabled={isBusy}>
                {t("invite.decline")}
              </Button>
            </form>
          )
        }
      </StateView>
    </AuthFrame>
  );
}
