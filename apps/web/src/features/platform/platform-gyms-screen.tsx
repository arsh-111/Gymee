"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";

type PlatformGym = components["schemas"]["PlatformGym"];

const EMPTY = { code: "", name: "", city: "", state: "", owner_name: "", owner_mobile: "" };

/** GYM-1, GYM-6: the platform administrator registers gyms, pauses them (until a day or
 * until reactivated) and removes them for good. The server enforces every rule. */
export function PlatformGymsScreen() {
  const gyms = useApi(async () => unwrap(await api.GET("/api/v1/platform/gyms")), []);
  const [form, setForm] = useState(EMPTY);
  const [notice, setNotice] = useState<string | null>(null);
  const [pausing, setPausing] = useState<PlatformGym | null>(null);
  const [pauseForm, setPauseForm] = useState({ until: "", reason: "" });
  const { isBusy, error, run } = useFormAction();

  async function register(event: React.FormEvent) {
    event.preventDefault();
    const result = await run(async () =>
      unwrap(await api.POST("/api/v1/platform/gyms", { body: form })),
    );
    if (!result) return;
    setNotice(
      result.is_new
        ? t("platform.registered", { code: result.code })
        : t("platform.already_exists", { code: result.code }),
    );
    setForm(EMPTY);
    gyms.reload();
  }

  async function pause(event: React.FormEvent) {
    event.preventDefault();
    if (!pausing) return;
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/platform/gyms/{gym_id}/suspend", {
          params: { path: { gym_id: pausing.id } },
          body: { reason: pauseForm.reason || null, until: pauseForm.until || null },
        }),
      ),
    );
    if (!done) return;
    setPausing(null);
    gyms.reload();
  }

  async function reactivate(gymId: string) {
    await run(async () =>
      unwrap(
        await api.POST("/api/v1/platform/gyms/{gym_id}/reactivate", {
          params: { path: { gym_id: gymId } },
        }),
      ),
    );
    gyms.reload();
  }

  async function remove(gym: PlatformGym) {
    if (!window.confirm(t("platform.confirm_remove", { name: gym.name }))) return;
    await run(async () =>
      unwrap(
        await api.POST("/api/v1/platform/gyms/{gym_id}/remove", {
          params: { path: { gym_id: gym.id } },
          body: { reason: null },
        }),
      ),
    );
    gyms.reload();
  }

  async function resend(gymId: string) {
    const sent = await run(async () =>
      unwrap(
        await api.POST("/api/v1/platform/gyms/{gym_id}/resend-invitation", {
          params: { path: { gym_id: gymId } },
        }),
      ),
    );
    if (sent) setNotice(t("platform.invitation_resent"));
  }

  const field = (key: keyof typeof EMPTY) => ({
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) =>
      setForm({ ...form, [key]: e.target.value }),
  });

  return (
    <>
      <PageHeader title={t("platform.title")} subtitle={t("platform.subtitle")} />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <FormError error={error} />
        <Card>
          <h2>{t("platform.register")}</h2>
          <form className="grid-2" onSubmit={register} noValidate>
            <TextField label={t("platform.name")} {...field("name")} required />
            <TextField
              label={t("platform.code")}
              hint={t("platform.code_hint")}
              {...field("code")}
              required
            />
            <TextField label={t("platform.city")} {...field("city")} required />
            <TextField label={t("platform.state")} {...field("state")} required />
            <TextField label={t("platform.owner_name")} {...field("owner_name")} required />
            <TextField
              label={t("platform.owner_mobile")}
              type="tel"
              {...field("owner_mobile")}
              required
            />
            <div>
              <Button type="submit" variant="primary" disabled={isBusy}>
                {t("platform.register_button")}
              </Button>
            </div>
          </form>
        </Card>
        <Card>
          <h2>{t("platform.gyms")}</h2>
          <StateView
            loadable={gyms}
            isEmpty={(list) => list.length === 0}
            empty={<p>{t("platform.none")}</p>}
          >
            {(list) => (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>{t("platform.name")}</th>
                      <th>{t("platform.code")}</th>
                      <th>{t("platform.city")}</th>
                      <th>{t("platform.status")}</th>
                      <th>{t("platform.since")}</th>
                      <th>
                        <span className="visually-hidden">{t("platform.actions")}</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.map((gym) => (
                      <tr key={gym.id}>
                        <td>{gym.name}</td>
                        <td>{gym.code}</td>
                        <td>{gym.city}</td>
                        <td>
                          {gym.status === "suspended" && gym.suspended_until
                            ? t("platform.paused_until", { date: formatDate(gym.suspended_until) })
                            : t(`platform.status_${gym.status}`)}
                        </td>
                        <td>{formatDate(gym.created_at)}</td>
                        <td className="row">
                          {gym.status === "suspended" && (
                            <Button onClick={() => void reactivate(gym.id)}>
                              {t("platform.reactivate")}
                            </Button>
                          )}
                          {(gym.status === "active" || gym.status === "setup") && (
                            <Button
                              onClick={() => {
                                setPauseForm({ until: "", reason: "" });
                                setPausing(gym);
                              }}
                            >
                              {t("platform.suspend")}
                            </Button>
                          )}
                          {gym.status !== "closed" && (
                            <Button variant="danger" onClick={() => void remove(gym)}>
                              {t("platform.remove")}
                            </Button>
                          )}
                          {gym.status === "setup" && (
                            <Button variant="ghost" onClick={() => void resend(gym.id)}>
                              {t("platform.resend")}
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </StateView>
        </Card>
      </div>
      <Dialog
        open={pausing !== null}
        onClose={() => setPausing(null)}
        title={t("platform.pause_title", { name: pausing?.name ?? "" })}
      >
        <form className="stack" onSubmit={pause} noValidate>
          <p className="muted">{t("platform.pause_help")}</p>
          <FormError error={error} />
          <TextField
            label={t("platform.pause_until")}
            hint={t("platform.pause_until_hint")}
            type="date"
            value={pauseForm.until}
            onChange={(e) => setPauseForm({ ...pauseForm, until: e.target.value })}
          />
          <TextField
            label={t("platform.pause_reason")}
            value={pauseForm.reason}
            onChange={(e) => setPauseForm({ ...pauseForm, reason: e.target.value })}
          />
          <div className="row">
            <Button type="submit" variant="danger" disabled={isBusy}>
              {t("platform.pause_confirm")}
            </Button>
            <Button onClick={() => setPausing(null)}>{t("platform.cancel")}</Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
