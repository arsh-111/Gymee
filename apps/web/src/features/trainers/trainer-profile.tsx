"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, fileBody, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import styles from "./trainers.module.css";

type Trainer = components["schemas"]["TrainerOut"];
type Gender = NonNullable<components["schemas"]["ProfileIn"]["gender"]>;

export const missingText = (missing: string[]) =>
  t("trainer.missing", { fields: missing.map((f) => t(`trainer.missing_${f}`)).join(", ") });

/** `/trainer/profile` (TRN-9): the trainer completes their details from the invitation.
 * Members see the photo and introduction; the numbers stay private (Part A "Trainer"). */
export function TrainerProfileScreen() {
  const profile = useApi(async () => unwrap(await api.GET("/api/v1/me/trainer-profile")), []);
  return (
    <>
      <PageHeader title={t("trainer.profile_heading")} subtitle={t("trainer.profile_subtitle")} />
      <StateView loadable={profile}>
        {/* Not remounted on reload: a photo saved mid-way must not wipe what is typed. */}
        {(data) => <ProfileForm trainer={data} onSaved={profile.reload} />}
      </StateView>
    </>
  );
}

function ProfileForm({ trainer, onSaved }: { trainer: Trainer; onSaved: () => void }) {
  const [values, setValues] = useState({
    introduction: trainer.introduction ?? "",
    experience_years: trainer.experience_years?.toString() ?? "",
    languages: trainer.languages.join(", "),
    available_hours: trainer.available_hours ?? "",
    gender: trainer.gender ?? "",
    emergency_name: trainer.emergency_name ?? "",
    emergency_mobile: trainer.emergency_mobile ?? "",
  });
  // Kept from each answer: a reload may still be running when Save is pressed after a photo.
  const [version, setVersion] = useState(trainer.version);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const languages = values.languages
      .split(",")
      .map((language) => language.trim())
      .filter(Boolean);
    const saved = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/me/trainer-profile", {
          body: {
            version,
            introduction: values.introduction.trim() || null,
            experience_years: values.experience_years ? Number(values.experience_years) : null,
            languages,
            available_hours: values.available_hours.trim() || null,
            gender: (values.gender || null) as Gender | null,
            emergency_name: values.emergency_name.trim() || null,
            emergency_mobile: values.emergency_mobile.trim() || null,
          },
        }),
      ),
    );
    if (!saved) return;
    setVersion(saved.version);
    setNotice(t("trainer.saved"));
    onSaved();
  }

  async function uploadPhoto(file: File) {
    const saved = await run(async () =>
      unwrap(await api.POST("/api/v1/me/trainer-profile/photo", fileBody("photo", file))),
    );
    if (saved) {
      setVersion(saved.version);
      setNotice(t("trainer.photo_saved"));
      onSaved();
    }
  }

  const field = (key: keyof typeof values) => ({
    value: values[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      setValues({ ...values, [key]: e.target.value }),
  });

  return (
    <div className="stack">
      {trainer.missing.length > 0 ? (
        <Banner tone="warn">{missingText(trainer.missing)}</Banner>
      ) : (
        <Banner tone="ok">{t("trainer.ready")}</Banner>
      )}
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <Card className="stack">
        <div className={styles.person}>
          {trainer.photo_url ? (
            // eslint-disable-next-line @next/next/no-img-element -- a short-lived signed link
            <img className={styles.photo} src={trainer.photo_url} alt={trainer.name} />
          ) : (
            <span className={styles.photo} aria-hidden />
          )}
          <TextField
            label={t("trainer.photo")}
            type="file"
            accept="image/*"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void uploadPhoto(file);
            }}
          />
        </div>
      </Card>
      <Card>
        <form className="grid-2" onSubmit={save} noValidate>
          <TextField label={t("trainer.introduction")} multiline {...field("introduction")} />
          <TextField
            label={t("trainer.experience_years")}
            type="number"
            min={0}
            max={60}
            inputMode="numeric"
            {...field("experience_years")}
          />
          <TextField
            label={t("trainer.languages")}
            hint={t("trainer.languages_hint")}
            {...field("languages")}
          />
          <TextField label={t("trainer.available_hours")} {...field("available_hours")} />
          <SelectField
            label={t("trainer.gender")}
            {...field("gender")}
            options={[
              { value: "", label: t("trainer.gender_none") },
              { value: "female", label: t("trainer.gender_female") },
              { value: "male", label: t("trainer.gender_male") },
              { value: "other", label: t("trainer.gender_other") },
            ]}
          />
          <TextField label={t("trainer.emergency_name")} {...field("emergency_name")} />
          <TextField
            label={t("trainer.emergency_mobile")}
            type="tel"
            {...field("emergency_mobile")}
          />
          <div>
            <Button type="submit" variant="primary" disabled={isBusy}>
              {isBusy ? t("common.saving") : t("trainer.save")}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
