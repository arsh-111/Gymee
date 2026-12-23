"use client";

import { reloadTo } from "@/lib/navigation";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { CheckboxField, TextField } from "@/components/ui/field";
import { FormError } from "@/components/ui/state-view";
import { AuthFrame } from "./auth-frame";
import { useFormAction } from "./use-form-action";
import styles from "./auth.module.css";

/** Years between a YYYY-MM-DD birth date and today. */
export function ageFrom(birthDate: string, today = new Date()): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birthDate)) return null;
  const [year, month, day] = birthDate.split("-").map(Number);
  let age = today.getFullYear() - year;
  if (today.getMonth() + 1 < month || (today.getMonth() + 1 === month && today.getDate() < day)) {
    age -= 1;
  }
  return age;
}

/** USR-9: anyone can create a free account, with no gym and no payment. */
export function SignupScreen() {
  const params = useSearchParams();
  const [name, setName] = useState("");
  const [mobile, setMobile] = useState(params.get("mobile") ?? "");
  const [birthDate, setBirthDate] = useState("");
  const [acceptedNotice, setAcceptedNotice] = useState(false);
  const [parentName, setParentName] = useState("");
  const [allowPromotions, setAllowPromotions] = useState(false);
  const [code, setCode] = useState("");
  const [isCodeSent, setIsCodeSent] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const age = ageFrom(birthDate);
  const isMinor = age !== null && age < 18;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!isCodeSent) {
      const sent = await run(async () =>
        unwrap(await api.POST("/api/v1/auth/otp/request", { body: { mobile, purpose: "signup" } })),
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
            parent_name: isMinor ? parentName : null,
            allow_promotions: allowPromotions,
          },
        }),
      ),
    );
    if (done?.signed_in) reloadTo("/start");
  }

  return (
    <AuthFrame title={t("signup.title")}>
      <form className="stack" onSubmit={submit} noValidate>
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
          required
        />
        {isMinor && (
          <TextField
            label={t("signup.parent_name")}
            hint={t("signup.parent_hint")}
            value={parentName}
            onChange={(e) => setParentName(e.target.value)}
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
        <CheckboxField
          label={t("signup.promotions")}
          checked={allowPromotions}
          onChange={(e) => setAllowPromotions(e.target.checked)}
        />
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
          disabled={isBusy || !acceptedNotice || !name || !birthDate}
        >
          {isCodeSent ? t("signup.create") : t("login.send_code")}
        </Button>
      </form>
      <div className={styles.links}>
        <Link href="/join">{t("signup.have_gym_code")}</Link>
        <Link href="/login">{t("signup.have_account")}</Link>
      </div>
    </AuthFrame>
  );
}
