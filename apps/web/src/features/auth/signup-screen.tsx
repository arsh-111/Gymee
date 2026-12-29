"use client";

import { reloadTo, safeNext } from "@/lib/navigation";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useKeptState } from "@/lib/use-kept-state";
import { Button, ButtonLink } from "@/components/ui/button";
import { CheckboxField, TextField } from "@/components/ui/field";
import { FormError } from "@/components/ui/state-view";
import { ageFrom } from "@/lib/dates";
import { AuthFrame } from "./auth-frame";
import { GoogleNotice, useGoogleStatus } from "./google-sign-in";
import { useFormAction } from "./use-form-action";
import styles from "./auth.module.css";

/** Set for this browser tab once a birth date was too young, so that another one typed right
 * after it does not open the form again (the FTC's advice on COPPA). */
const REFUSED_KEY = "gymee.signup-refused";

/** A browser that blocks all storage throws here and below. It cannot remember the refusal,
 * but the page must open in it. */
function wasRefusedHere(): boolean {
  try {
    return window.sessionStorage.getItem(REFUSED_KEY) !== null;
  } catch {
    return false;
  }
}

function rememberRefusal(): void {
  try {
    window.sessionStorage.setItem(REFUSED_KEY, "yes");
  } catch {
    // Nowhere to keep it: the server still refuses the birth date itself.
  }
}

/** USR-9: a free account, with no gym and no payment. Under 18, a parent agrees first. */
export function SignupScreen() {
  const params = useSearchParams();
  const google = useGoogleStatus();
  const [typedName, setName] = useKeptState<string | null>("signup.name", null);
  // AUTH-7: after Google, the name Google gave is filled in until the person types their own.
  const name = typedName ?? google?.pending_name ?? "";
  // Kept while the person reads the privacy notice; the code is not.
  const [mobile, setMobile] = useKeptState("signup.mobile", params.get("mobile") ?? "");
  const [birthDate, setBirthDate] = useKeptState("signup.birth", "");
  const [acceptedNotice, setAcceptedNotice] = useKeptState("signup.notice", false);
  const [parentMobile, setParentMobile] = useKeptState("signup.parent", "");
  const [allowPromotions, setAllowPromotions] = useKeptState("signup.offers", false);
  const [code, setCode] = useState("");
  const [isCodeSent, setIsCodeSent] = useState(false);
  const [isWaitingForParent, setIsWaitingForParent] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const age = ageFrom(birthDate);
  const isMinor = age !== null && age < 18;
  const isTooYoung = error?.code === "too_young";
  const wasRefused = useSyncExternalStore(
    () => () => undefined,
    wasRefusedHere,
    () => false,
  );
  useEffect(() => {
    if (isTooYoung) rememberRefusal();
  }, [isTooYoung]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!isCodeSent) {
      const sent = await run(async () =>
        unwrap(
          await api.POST("/api/v1/auth/otp/request", {
            body: { mobile, purpose: "signup", date_of_birth: birthDate },
          }),
        ),
      );
      if (sent) setIsCodeSent(true);
      return;
    }
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/auth/signup", {
          body: {
            mobile,
            code,
            name,
            date_of_birth: birthDate,
            accepted_notice: acceptedNotice,
            parent_mobile: isMinor ? parentMobile : null,
            allow_promotions: allowPromotions && !isMinor,
          },
        }),
      ),
    );
    if (done?.is_waiting_for_parent) setIsWaitingForParent(true);
    if (done?.signed_in) reloadTo(safeNext(params.get("next")) ?? "/start");
  }

  if (isTooYoung || wasRefused)
    return (
      <AuthFrame title={t("signup.title")}>
        <p>{t("errors.too_young")}</p>
      </AuthFrame>
    );
  if (isWaitingForParent)
    return (
      <AuthFrame title={t("signup.waiting_title")}>
        <div className="stack">
          <p>{t("signup.waiting_body", { mobile: parentMobile })}</p>
          <p className="muted">{t("signup.waiting_until")}</p>
          <ButtonLink href="/login">{t("invite.go_to_sign_in")}</ButtonLink>
        </div>
      </AuthFrame>
    );

  return (
    <AuthFrame title={t("signup.title")}>
      <form className="stack" onSubmit={submit} noValidate>
        {google?.is_waiting && <GoogleNotice outcome="confirm" status={google} />}
        <FormError error={error} />
        <TextField
          label={t("signup.name")}
          autoComplete="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
        <TextField
          label={t("login.mobile")}
          type="tel"
          inputMode="numeric"
          autoComplete="tel"
          value={mobile}
          onChange={(e) => setMobile(e.target.value)}
          disabled={isCodeSent}
          required
        />
        <TextField
          label={t("signup.birth_date")}
          type="date"
          value={birthDate}
          onChange={(e) => setBirthDate(e.target.value)}
          disabled={isCodeSent}
          required
        />
        {isMinor && (
          <TextField
            label={t("signup.parent_mobile")}
            hint={t("signup.parent_hint")}
            type="tel"
            inputMode="numeric"
            value={parentMobile}
            onChange={(e) => setParentMobile(e.target.value)}
            disabled={isCodeSent}
            required
          />
        )}
        <CheckboxField
          label={
            <>
              {t("signup.agree")} <Link href="/privacy">{t("signup.read_notice")}</Link>
            </>
          }
          checked={acceptedNotice}
          onChange={(e) => setAcceptedNotice(e.target.checked)}
        />
        {!isMinor && (
          <CheckboxField
            label={t("signup.promotions")}
            checked={allowPromotions}
            onChange={(e) => setAllowPromotions(e.target.checked)}
          />
        )}
        {isCodeSent && (
          <TextField
            label={t("login.code")}
            hint={t("login.code_hint")}
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            required
          />
        )}
        <Button
          type="submit"
          variant="primary"
          fullWidth
          disabled={isBusy || !acceptedNotice || !name || !birthDate || (isMinor && !parentMobile)}
        >
          {isCodeSent ? t("signup.create") : t("login.send_code")}
        </Button>
      </form>
      <div className={styles.links}>
        <Link href="/join">{t("signup.have_gym_code")}</Link>
        <Link
          href={`/login${params.get("next") ? `?next=${encodeURIComponent(params.get("next") ?? "")}` : ""}`}
        >
          {t("signup.have_account")}
        </Link>
      </div>
    </AuthFrame>
  );
}
