"use client";

import Link from "next/link";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { Banner, FormError } from "@/components/ui/state-view";
import { AuthFrame } from "./auth-frame";
import { useFormAction } from "./use-form-action";

export function ForgotPasswordScreen() {
  const [mobile, setMobile] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [isCodeSent, setIsCodeSent] = useState(false);
  const [isDone, setIsDone] = useState(false);
  const { isBusy, error, run } = useFormAction();

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!isCodeSent) {
      const sent = await run(async () =>
        unwrap(
          await api.POST("/api/v1/auth/otp/request", {
            body: { mobile, purpose: "password_reset" },
          }),
        ),
      );
      if (sent) setIsCodeSent(true);
      return;
    }
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/auth/password/reset", {
          body: { mobile, code, new_password: password },
        }),
      ),
    );
    if (done) setIsDone(true);
  }

  if (isDone) {
    return (
      <AuthFrame title={t("forgot.title")}>
        <Banner tone="ok">{t("forgot.done")}</Banner>
        <p style={{ marginTop: 16 }}>
          <Link href="/login">{t("invite.go_to_sign_in")}</Link>
        </p>
      </AuthFrame>
    );
  }

  return (
    <AuthFrame title={t("forgot.title")}>
      <form className="stack" onSubmit={submit} noValidate>
        <FormError error={error} />
        <TextField
          label={t("login.mobile")}
          type="tel"
          value={mobile}
          onChange={(e) => setMobile(e.target.value)}
          disabled={isCodeSent}
          required
        />
        {isCodeSent && (
          <>
            <TextField
              label={t("login.code")}
              inputMode="numeric"
              autoComplete="one-time-code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              required
            />
            <TextField
              label={t("forgot.new_password")}
              hint={t("invite.password_hint")}
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </>
        )}
        <Button type="submit" variant="primary" fullWidth disabled={isBusy}>
          {isCodeSent ? t("forgot.save") : t("login.send_code")}
        </Button>
      </form>
    </AuthFrame>
  );
}
