"use client";

import { useState } from "react";
import Link from "next/link";
import { api, setActiveGymId, unwrap } from "@/lib/api";
import { ageFrom } from "@/lib/dates";
import { saveFile } from "@/lib/files";
import { t } from "@/lib/i18n";
import { reloadTo } from "@/lib/navigation";
import { clearPersonalCopies } from "@/lib/offline";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";

/** The person's own account: gyms they can leave (USR-8), consents they can withdraw (B11),
 * and their data to download or delete (USR-15). */
/** `children` (the member's trainer, USR-14) comes from the route so the features stay apart. */
export function AccountScreen({ children }: { children?: React.ReactNode }) {
  const { me } = useSession();
  if (!me.data) return null;
  return (
    <>
      <PageHeader title={t("account.title")} subtitle={me.data.name} />
      <div className="stack">
        <GymsCard />
        {children}
        <ConsentsCard
          consents={me.data.consents}
          birthDate={me.data.date_of_birth}
          onChanged={me.reload}
        />
        {me.data.has_google && <GoogleCard onChanged={me.reload} />}
        <DataCard />
        <DeleteAccountCard />
        {me.data.is_exercise_reviewer && (
          <p>
            <Link href="/review">{t("account.review_library")}</Link>
          </p>
        )}
      </div>
    </>
  );
}

function GymsCard() {
  const { me } = useSession();
  const { isBusy, error, run } = useFormAction();
  const gyms = me.data?.gyms ?? [];

  async function leave(gymId: string, gymName: string) {
    if (!window.confirm(t("account.confirm_leave", { gym: gymName }))) return;
    const done = await run(async () => {
      unwrap(
        await api.POST("/api/v1/me/gyms/{gym_id}/leave", { params: { path: { gym_id: gymId } } }),
      );
      return true;
    });
    if (!done) return;
    setActiveGymId(null);
    reloadTo("/home");
  }

  return (
    <Card className="stack">
      <h2>{t("account.gyms")}</h2>
      {gyms.length === 0 ? (
        <p className="muted">
          {t("account.no_gyms")} <Link href="/join">{t("join.enter_code")}</Link>
        </p>
      ) : (
        <ul className="stack">
          {gyms.map((gym) => (
            <li key={gym.gym_id} className="spread">
              <span>
                <strong>{gym.name}</strong>
                <br />
                <span className="muted small">
                  {gym.roles.map((role) => t(`roles.${role}`)).join(", ")}
                </span>
              </span>
              {gym.roles.includes("member") && (
                <Button
                  variant="secondary"
                  onClick={() => void leave(gym.gym_id, gym.name)}
                  disabled={isBusy}
                >
                  {t("account.leave")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      <p className="muted small">{t("account.leave_keeps")}</p>
      <FormError error={error} />
    </Card>
  );
}

function ConsentsCard({
  consents,
  birthDate,
  onChanged,
}: {
  consents: string[];
  birthDate: string | null;
  onChanged: () => void;
}) {
  const { isBusy, error, run } = useFormAction();
  const isMinor = (ageFrom(birthDate ?? "") ?? 18) < 18;

  async function setHealth(isGiven: boolean) {
    if (!isGiven && !window.confirm(t("account.confirm_health_off"))) return;
    const done = await run(async () => {
      unwrap(await api.PUT("/api/v1/training/health-consent", { body: { is_given: isGiven } }));
      return true;
    });
    if (done) onChanged();
  }

  async function setLocation(isGiven: boolean) {
    const done = await run(async () => {
      unwrap(await api.PUT("/api/v1/me/consents/location", { body: { is_given: isGiven } }));
      return true;
    });
    if (done) onChanged();
  }

  /** MSG-7: offers, from every gym at once. Payment notices go out either way. */
  async function setOffers(allowed: boolean) {
    const done = await run(async () => {
      unwrap(await api.PUT("/api/v1/me/promotions", { body: { allowed } }));
      return true;
    });
    if (done) onChanged();
  }

  return (
    <Card className="stack">
      <h2>{t("account.consents")}</h2>
      <CheckboxField
        label={
          <>
            {t("account.health_consent")}
            <br />
            <span className="muted small">{t("account.health_consent_hint")}</span>
          </>
        }
        checked={consents.includes("health_data")}
        disabled={isBusy}
        onChange={(e) => void setHealth(e.target.checked)}
      />
      <CheckboxField
        label={
          <>
            {t("account.location_consent")}
            <br />
            <span className="muted small">{t("account.location_consent_hint")}</span>
          </>
        }
        checked={consents.includes("location")}
        disabled={isBusy}
        onChange={(e) => void setLocation(e.target.checked)}
      />
      {!isMinor && (
        <CheckboxField
          label={
            <>
              {t("account.offers_consent")}
              <br />
              <span className="muted small">{t("account.offers_consent_hint")}</span>
            </>
          }
          checked={consents.includes("promotional_messages")}
          disabled={isBusy}
          onChange={(e) => void setOffers(e.target.checked)}
        />
      )}
      <FormError error={error} />
    </Card>
  );
}

function DataCard() {
  const { isBusy, error, run } = useFormAction();
  const [isDeleted, setIsDeleted] = useState(false);

  async function download() {
    await run(async () => {
      const file = unwrap(await api.GET("/api/v1/me/data", { parseAs: "blob" }));
      await saveFile(file, "my-gym-app-data.json");
      return true;
    });
  }

  async function deleteTraining() {
    if (!window.confirm(t("account.confirm_delete_training"))) return;
    const done = await run(async () => {
      unwrap(await api.POST("/api/v1/me/training-data/delete"));
      return true;
    });
    if (done) setIsDeleted(true);
  }

  return (
    <Card className="stack">
      <h2>{t("account.your_data")}</h2>
      <p className="muted">{t("account.your_data_body")}</p>
      {isDeleted && <Banner tone="ok">{t("account.training_deleted")}</Banner>}
      <FormError error={error} />
      <div className="row">
        <Button variant="secondary" onClick={() => void download()} disabled={isBusy}>
          {t("account.download")}
        </Button>
        <Button variant="secondary" onClick={() => void deleteTraining()} disabled={isBusy}>
          {t("account.delete_training")}
        </Button>
      </div>
    </Card>
  );
}

/** AUTH-7: the person can stop Google signing them in; the number and code still work. */
function GoogleCard({ onChanged }: { onChanged: () => void }) {
  const { isBusy, error, run } = useFormAction();

  async function stop() {
    const done = await run(async () => {
      unwrap(await api.DELETE("/api/v1/me/google"));
      return true;
    });
    if (done) onChanged();
  }

  return (
    <Card className="stack">
      <h2>{t("account.google")}</h2>
      <p className="muted">{t("account.google_on")}</p>
      <FormError error={error} />
      <div>
        <Button variant="secondary" onClick={() => void stop()} disabled={isBusy}>
          {t("account.google_stop")}
        </Button>
      </div>
    </Card>
  );
}

function DeleteAccountCard() {
  const [isCodeSent, setIsCodeSent] = useState(false);
  const [code, setCode] = useState("");
  const { isBusy, error, run } = useFormAction();

  async function sendCode() {
    if (!window.confirm(t("account.confirm_delete_account"))) return;
    const sent = await run(async () => unwrap(await api.POST("/api/v1/me/delete/send-code")));
    if (sent) setIsCodeSent(true);
  }

  async function deleteAccount(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/me/delete", { body: { code } })),
    );
    if (!done) return;
    setActiveGymId(null);
    await clearPersonalCopies();
    reloadTo("/login");
  }

  return (
    <Card className="stack">
      <h2>{t("account.delete_account")}</h2>
      <p className="muted">{t("account.delete_account_body")}</p>
      <FormError error={error} />
      {isCodeSent ? (
        <form className="stack" onSubmit={deleteAccount} noValidate>
          <TextField
            label={t("login.code")}
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            required
          />
          <div>
            <Button type="submit" variant="danger" disabled={isBusy || !code}>
              {t("account.delete_forever")}
            </Button>
          </div>
        </form>
      ) : (
        <div>
          <Button variant="secondary" onClick={() => void sendCode()} disabled={isBusy}>
            {t("account.delete_account")}
          </Button>
        </div>
      )}
    </Card>
  );
}
