"use client";

import { useState } from "react";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

/** Owner manages front desk staff: invite, sign out everywhere (AUTH-5), remove. */
export function StaffTeamScreen() {
  const staff = useApi(async () => unwrap(await api.GET("/api/v1/gym/staff")), []);
  const [name, setName] = useState("");
  const [mobile, setMobile] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function invite(event: React.FormEvent) {
    event.preventDefault();
    const done = await run(async () =>
      unwrap(await api.POST("/api/v1/gym/staff", { body: { name, mobile } })),
    );
    if (!done) return;
    setNotice(t("staff.invited", { name }));
    setName("");
    setMobile("");
    staff.reload();
  }

  async function act(roleId: string, action: "sign-out" | "remove", person: string) {
    const question =
      action === "remove"
        ? t("staff.confirm_remove", { name: person })
        : t("staff.confirm_sign_out");
    if (!window.confirm(question)) return;
    const done = await run(async () =>
      action === "remove"
        ? unwrap(
            await api.POST("/api/v1/gym/staff/{role_id}/remove", {
              params: { path: { role_id: roleId } },
            }),
          )
        : unwrap(
            await api.POST("/api/v1/gym/staff/{role_id}/sign-out", {
              params: { path: { role_id: roleId } },
            }),
          ),
    );
    if (done) setNotice(t(action === "remove" ? "staff.removed" : "staff.signed_out"));
    staff.reload();
  }

  return (
    <>
      <PageHeader title={t("staff.title")} subtitle={t("staff.subtitle")} />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <FormError error={error} />
        <StateView loadable={staff}>
          {(data) => (
            <Card className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>{t("staff.name")}</th>
                    <th>{t("staff.role")}</th>
                    <th>{t("staff.mobile")}</th>
                    <th>{t("staff.since")}</th>
                    <th>
                      <span className="visually-hidden">{t("platform.actions")}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.staff.map((person) => (
                    <tr key={person.role_id}>
                      <td>{person.name}</td>
                      <td>{t(`roles.${person.role}`)}</td>
                      <td>{person.mobile}</td>
                      <td>{formatDate(person.since)}</td>
                      <td className="row">
                        {person.role !== "owner" && (
                          <>
                            <Button
                              variant="ghost"
                              onClick={() => void act(person.role_id, "sign-out", person.name)}
                            >
                              {t("staff.sign_out")}
                            </Button>
                            <Button
                              variant="danger"
                              onClick={() => void act(person.role_id, "remove", person.name)}
                            >
                              {t("staff.remove")}
                            </Button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                  {data.invited.map((invite) => (
                    <tr key={invite.invitation_id}>
                      <td>{invite.name}</td>
                      <td>{t(`roles.${invite.role}`)}</td>
                      <td>{invite.mobile}</td>
                      <td colSpan={2} className="muted">
                        {invite.is_expired ? t("staff.invite_expired") : t("staff.invite_waiting")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </StateView>
        <Card>
          <h2>{t("staff.add_title")}</h2>
          <form className="grid-2" onSubmit={invite} noValidate>
            <TextField
              label={t("staff.name")}
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            <TextField
              label={t("staff.mobile")}
              type="tel"
              value={mobile}
              onChange={(e) => setMobile(e.target.value)}
              required
            />
            <div>
              <Button type="submit" variant="primary" disabled={isBusy}>
                {t("staff.invite")}
              </Button>
            </div>
          </form>
        </Card>
      </div>
    </>
  );
}
