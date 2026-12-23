"use client";

import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { ageFrom } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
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
              <PromotionsCard isAllowed={!data.promo_opt_out} onSaved={profile.reload} />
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

/** MSG-7: the member stops or allows offers. Payment notices go out either way. */
function PromotionsCard({ isAllowed, onSaved }: { isAllowed: boolean; onSaved: () => void }) {
  const { isBusy, error, run } = useFormAction();
  async function change(allowed: boolean) {
    const isSaved = await run(async () => {
      unwrap(await api.PUT("/api/v1/me/promotions", { body: { allowed } }));
      return true;
    });
    if (isSaved) onSaved();
  }
  return (
    <Card>
      <CheckboxField
        label={t("profile.allow_promotions")}
        checked={isAllowed}
        disabled={isBusy}
        onChange={(e) => void change(e.target.checked)}
      />
      <p className="muted small">{t("profile.payment_notices_always")}</p>
      <FormError error={error} />
    </Card>
  );
}

/** `known` carries what the account already holds, so a person who joined by code
 * does not type their birth date twice. */
function ProfileForm({
  gymName,
  known,
  onSaved,
}: {
  gymName: string;
  known: { birth: string; email: string };
  onSaved: () => void;
}) {
  const [birth, setBirth] = useState(known.birth);
  const [emergencyName, setEmergencyName] = useState("");
  const [emergencyMobile, setEmergencyMobile] = useState("");
  const [email, setEmail] = useState(known.email);
  const [parentName, setParentName] = useState("");
  const [acceptedNotice, setAcceptedNotice] = useState(false);
  const [allowPromotions, setAllowPromotions] = useState(false);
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
            allow_promotions: allowPromotions,
            parent_name: isMinor ? parentName : null,
          },
        }),
      ),
    );
    if (done) onSaved();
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
            <>
              <Banner tone="warn">{t("profile.minor")}</Banner>
              <TextField
                label={t("profile.parent_name")}
                value={parentName}
                onChange={(e) => setParentName(e.target.value)}
                required
              />
            </>
          )}
          <CheckboxField
            label={t("profile.accept_notice")}
            checked={acceptedNotice}
            onChange={(e) => setAcceptedNotice(e.target.checked)}
          />
          <CheckboxField
            label={t("profile.allow_promotions")}
            checked={allowPromotions}
            onChange={(e) => setAllowPromotions(e.target.checked)}
          />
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
