"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { todayIso } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SelectField, TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { uploadPhoto } from "./upload-photo";

/** MEM-1: name, mobile, photo, plan and start date, in under a minute. The member gets a
 * link on WhatsApp to finish their own details (MEM-9, USR-2). */
export function AddMemberScreen() {
  const router = useRouter();
  const plans = useApi(async () => unwrap(await api.GET("/api/v1/plans")), []);
  const [name, setName] = useState("");
  const [mobile, setMobile] = useState("");
  const [planId, setPlanId] = useState("");
  const [startsOn, setStartsOn] = useState(todayIso());
  const [photo, setPhoto] = useState<File | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function save(event: React.FormEvent, choosablePlanId: string) {
    event.preventDefault();
    const member = await run(async () => {
      const created = unwrap(
        await api.POST("/api/v1/members", {
          body: { name, mobile, plan_id: planId || choosablePlanId, starts_on: startsOn },
        }),
      );
      if (photo) await uploadPhoto(created.id, photo);
      return created;
    });
    if (member) router.push(`/staff/members/view?id=${member.id}&added=1`);
  }

  const existingId =
    error?.code === "member_exists" || error?.code === "member_removed"
      ? (error.details?.member_id as string | undefined)
      : undefined;

  return (
    <>
      <PageHeader title={t("add_member.title")} subtitle={t("add_member.subtitle")} />
      <StateView
        loadable={plans}
        isEmpty={(data) => data.length === 0}
        empty={
          <div className="stack">
            <p>{t("add_member.no_plans")}</p>
            <Link href="/staff/plans">{t("add_member.go_to_plans")}</Link>
          </div>
        }
      >
        {(data) => {
          const choosable = data.filter((plan) => plan.can_be_chosen);
          const fallback = choosable[0]?.id ?? "";
          return (
            <Card>
              <form onSubmit={(e) => void save(e, fallback)} className="stack" noValidate>
                {error?.code === "setup_incomplete" ? (
                  <Banner tone="warn">
                    {t("errors.setup_incomplete")}{" "}
                    <Link href="/staff/settings">{t("add_member.finish_setup")}</Link>
                  </Banner>
                ) : (
                  <FormError error={error} />
                )}
                {existingId && (
                  <Link href={`/staff/members/view?id=${existingId}`}>
                    {t("add_member.open_existing")}
                  </Link>
                )}
                <TextField
                  label={t("add_member.name")}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  autoComplete="off"
                  required
                />
                <TextField
                  label={t("add_member.mobile")}
                  hint={t("add_member.mobile_hint")}
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                  inputMode="tel"
                  autoComplete="off"
                  required
                />
                <div className="grid-2">
                  <SelectField
                    label={t("add_member.plan")}
                    value={planId || fallback}
                    onChange={(e) => setPlanId(e.target.value)}
                    options={choosable.map((plan) => ({
                      value: plan.id,
                      label: plan.sentence,
                    }))}
                  />
                  <TextField
                    label={t("add_member.starts_on")}
                    type="date"
                    value={startsOn}
                    onChange={(e) => setStartsOn(e.target.value)}
                    required
                  />
                </div>
                <TextField
                  label={t("add_member.photo")}
                  hint={t("settings.optional")}
                  type="file"
                  accept="image/*"
                  capture="environment"
                  onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
                />
                <div>
                  <Button type="submit" variant="primary" disabled={isBusy || !name || !mobile}>
                    {isBusy ? t("common.saving") : t("add_member.save")}
                  </Button>
                </div>
              </form>
            </Card>
          );
        }}
      </StateView>
    </>
  );
}
