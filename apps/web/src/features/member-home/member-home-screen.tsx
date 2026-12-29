"use client";

import Link from "next/link";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { ageFrom } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { useKeptState } from "@/lib/use-kept-state";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";

/** Member home. Until the profile is done it asks for it (MEM-9). A person without a gym
 * sees `withoutGym` (USR-9); `prompts` (the five questions) show to everyone until done.
 * The parts come from the route so the features stay apart. */
export function MemberHomeScreen({
  children,
  prompts,
  withoutGym,
}: {
  children?: React.ReactNode;
  prompts?: React.ReactNode;
  withoutGym?: React.ReactNode;
}) {
  const { me, activeGym } = useSession();
  const isMember = activeGym?.roles.includes("member") ?? false;
  const profile = useApi(
    async () => unwrap(await api.GET("/api/v1/me/member-profile")),
    [activeGym?.gym_id],
    { enabled: isMember },
  );
  if (!isMember)
    return (
      <>
        <PageHeader title={t("staff_home.greeting", { name: me.data?.name ?? "" })} />
        <div className="stack">
          {prompts}
          {withoutGym}
        </div>
      </>
    );
  return (
    <StateView loadable={profile}>
      {(data) =>
        data.is_profile_complete ? (
          <>
            <PageHeader
              title={t("staff_home.greeting", { name: data.name })}
              subtitle={activeGym?.name}
            />
            {/* Attendance, given by the route so the features stay apart. */}
            <div className="stack">
              {prompts}
              {children}
            </div>
          </>
        ) : (
          <ProfileForm
            gymName={activeGym?.name ?? ""}
            known={{ birth: data.date_of_birth ?? "", email: data.email ?? "" }}
            onSaved={profile.reload}
          />
        )
      }
    </StateView>
  );
}

/** `known` carries what the account already holds, so a person who joined by code
 * does not type their birth date twice. Under 18, nothing is saved until a parent agrees on
 * their own phone; the form stays as it was, to be saved then. */
function ProfileForm({
  gymName,
  known,
  onSaved,
}: {
  gymName: string;
  known: { birth: string; email: string };
  onSaved: () => void;
}) {
  const [birth, setBirth] = useKeptState("profile.birth", known.birth);
  const [emergencyName, setEmergencyName] = useKeptState("profile.emergency_name", "");
  const [emergencyMobile, setEmergencyMobile] = useKeptState("profile.emergency_mobile", "");
  const [email, setEmail] = useKeptState("profile.email", known.email);
  const [parentMobile, setParentMobile] = useKeptState("profile.parent", "");
  const [acceptedNotice, setAcceptedNotice] = useKeptState("profile.notice", false);
  const [allowPromotions, setAllowPromotions] = useKeptState("profile.offers", false);
  const [isWaitingForParent, setIsWaitingForParent] = useState(false);
  const { isBusy, error, run } = useFormAction();
  const age = ageFrom(birth);
  const isMinor = age !== null && age < 18;

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/me/member-profile", {
          body: {
            date_of_birth: birth,
            emergency_name: emergencyName,
            emergency_mobile: emergencyMobile,
            email: email || null,
            accepted_notice: acceptedNotice,
            allow_promotions: allowPromotions && !isMinor,
            parent_mobile: isMinor ? parentMobile : null,
          },
        }),
      ),
    );
    if (done) setIsWaitingForParent(done.is_waiting_for_parent);
    if (done?.is_sent) onSaved();
  }

  return (
    <>
      <PageHeader title={t("profile.title")} subtitle={t("profile.subtitle", { gym: gymName })} />
      <Card>
        <form onSubmit={save} className="stack" noValidate>
          <FormError error={error} />
          <TextField
            label={t("profile.birth_date")}
            type="date"
            value={birth}
            onChange={(e) => setBirth(e.target.value)}
            required
          />
          <div className="grid-2">
            <TextField
              label={t("profile.emergency_name")}
              value={emergencyName}
              onChange={(e) => setEmergencyName(e.target.value)}
              required
            />
            <TextField
              label={t("profile.emergency_mobile")}
              value={emergencyMobile}
              onChange={(e) => setEmergencyMobile(e.target.value)}
              inputMode="tel"
              required
            />
          </div>
          <TextField
            label={t("profile.email")}
            hint={t("settings.optional")}
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          {isMinor && (
            <TextField
              label={t("signup.parent_mobile")}
              hint={t("signup.parent_hint")}
              type="tel"
              inputMode="numeric"
              value={parentMobile}
              onChange={(e) => setParentMobile(e.target.value)}
              required
            />
          )}
          <CheckboxField
            label={
              <>
                {t("profile.accept_notice")} <Link href="/privacy">{t("signup.read_notice")}</Link>
              </>
            }
            checked={acceptedNotice}
            onChange={(e) => setAcceptedNotice(e.target.checked)}
          />
          {!isMinor && (
            <CheckboxField
              label={t("profile.allow_promotions")}
              checked={allowPromotions}
              onChange={(e) => setAllowPromotions(e.target.checked)}
            />
          )}
          {/* Beside the button, where the person is looking. */}
          {isWaitingForParent && <Banner tone="ok">{t("profile.waiting_for_parent")}</Banner>}
          <div>
            <Button type="submit" variant="primary" disabled={isBusy || !acceptedNotice}>
              {isBusy ? t("common.saving") : t("profile.save")}
            </Button>
          </div>
        </form>
      </Card>
    </>
  );
}
