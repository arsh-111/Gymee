"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { isPhoneApp } from "@/lib/phone-app";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { FormError } from "@/components/ui/state-view";
import { AuthFrame } from "./auth-frame";
import { BackToAppNotice } from "./back-to-app-notice";
import { GoogleButton, GoogleNotice, useGoogleStatus } from "./google-sign-in";
import { goHome } from "./go-home";
import { useFormAction } from "./use-form-action";
import styles from "./auth.module.css";

type Step = "mobile" | "code" | "password" | "second_factor";

/**
 * AUTH-1, AUTH-2. Members and trainers get a code; owners and front desk use a password,
 * plus a code on a new device. B1: "New here? Create a free account". AUTH-7: or continue
 * with Google; the first time, the person then confirms their number here with a code.
 */
export function LoginScreen() {
  const params = useSearchParams();
  const next = params.get("next");
  const googleOutcome = params.get("google");
  const google = useGoogleStatus();
  const nextQuery = next ? `&next=${encodeURIComponent(next)}` : "";
  const [step, setStep] = useState<Step>("mobile");
  const [mobile, setMobile] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const { isBusy, error, setError, run } = useFormAction();

  // AUTH-7: Google signed the person in; send them on as after any other sign-in.
  useEffect(() => {
    if (googleOutcome === "signed_in") void goHome(next);
  }, [googleOutcome, next]);

  async function sendCode() {
    const sent = await run(async () =>
      unwrap(await api.POST("/api/v1/auth/otp/request", { body: { mobile, purpose: "login" } })),
    );
    if (sent) setStep("code");
  }

  async function verifyCode() {
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/auth/otp/verify", { body: { mobile, code } })),
    );
    if (done?.signed_in) await goHome(next);
  }

  async function passwordLogin() {
    const result = await run(async () =>
      unwrap(await api.POST("/api/v1/auth/login", { body: { mobile, password } })),
    );
    if (result?.signed_in) await goHome(next);
    else if (result?.second_factor_required) {
      setCode("");
      setStep("second_factor");
    }
  }

  async function secondFactor() {
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/auth/login/second-factor", { body: { mobile, code } })),
    );
    if (done?.signed_in) await goHome(next);
  }

  const isPasswordNeeded = error?.code === "password_required";
  const isNewNumber = error?.code === "account_not_found";

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (step === "mobile") void sendCode();
    if (step === "code") void verifyCode();
    if (step === "password") void passwordLogin();
    if (step === "second_factor") void secondFactor();
  }

  return (
    <AuthFrame title={t("login.title")}>
      <form className="stack" onSubmit={submit} noValidate>
        <GoogleNotice outcome={googleOutcome} status={google} />
        {next && <BackToAppNotice next={next} />}
        {!isNewNumber && !isPasswordNeeded && <FormError error={error} />}
        {isNewNumber && (
          <p role="alert">
            {t("login.no_account")}{" "}
            <Link href={`/signup?mobile=${encodeURIComponent(mobile)}${nextQuery}`}>
              {t("login.create_account")}
            </Link>
          </p>
        )}
        {isPasswordNeeded && <p role="alert">{t("login.use_password")}</p>}

        <TextField
          label={t("login.mobile")}
          type="tel"
          inputMode="numeric"
          autoComplete="tel"
          value={mobile}
          onChange={(e) => setMobile(e.target.value)}
          disabled={step === "code" || step === "second_factor"}
          required
        />
        {step === "password" && (
          <TextField
            label={t("login.password")}
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        )}
        {(step === "code" || step === "second_factor") && (
          <TextField
            label={t("login.code")}
            hint={t(step === "code" ? "login.code_hint" : "login.second_factor_hint")}
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            required
          />
        )}
        <Button type="submit" variant="primary" fullWidth disabled={isBusy}>
          {step === "mobile" ? t("login.send_code") : t("login.sign_in")}
        </Button>
      </form>

      {/* Google refuses to sign people in inside an app's own screens. */}
      {step === "mobile" && !isPhoneApp && !google?.is_waiting && (
        <>
          <p className={styles.or}>{t("google.or")}</p>
          <GoogleButton next={next} status={google} />
        </>
      )}

      <div className={styles.links}>
        {step === "code" && (
          <button type="button" className="link-button" onClick={() => void sendCode()}>
            {t("login.send_again")}
          </button>
        )}
        {step === "mobile" || step === "code" ? (
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setError(null);
              setStep("password");
            }}
          >
            {t("login.staff_password")}
          </button>
        ) : (
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setError(null);
              setStep("mobile");
            }}
          >
            {t("login.use_code_instead")}
          </button>
        )}
        {step === "password" && <Link href="/forgot-password">{t("login.forgot_password")}</Link>}
        <Link href={`/signup?${nextQuery.slice(1)}`}>{t("login.new_here")}</Link>
      </div>
    </AuthFrame>
  );
}
