"use client";

import { useState } from "react";
import QRCode from "qrcode";
import { api, unwrap } from "@/lib/api";
import { formatDateTime } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { isPhoneApp } from "@/lib/phone-app";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { StatusBadge } from "@/components/ui/status-badge";
import { useFormAction } from "@/features/auth/use-form-action";

type Pairing = { name: string; link: string; image: string };

/** AUTH-6, ATT-13, ATT-14: the owner adds entrance devices, sees how each is doing,
 * cancels a lost one, and looks at scans that did not count. */
export function DevicesScreen() {
  const devices = useApi(async () => unwrap(await api.GET("/api/v1/gym/devices")), []);
  const flagged = useApi(async () => unwrap(await api.GET("/api/v1/scans/flagged")), []);
  const [name, setName] = useState("");
  const [pairing, setPairing] = useState<Pairing | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();

  async function add(event: React.FormEvent) {
    event.preventDefault();
    const added = await run(async () =>
      unwrap(await api.POST("/api/v1/gym/devices", { body: { name } })),
    );
    if (!added) return;
    // The token travels in the fragment, which browsers never send to a server.
    const link = `${window.location.origin}/entrance#pair=${added.token}`;
    setPairing({
      name: added.device.name,
      link,
      image: await QRCode.toDataURL(link, { margin: 2, width: 220 }),
    });
    setName("");
    devices.reload();
  }

  async function cancel(deviceId: string, deviceName: string) {
    if (!window.confirm(t("devices.confirm_cancel", { name: deviceName }))) return;
    const done = await run(async () =>
      unwrap(
        await api.POST("/api/v1/gym/devices/{device_id}/cancel", {
          params: { path: { device_id: deviceId } },
        }),
      ),
    );
    if (done) setNotice(t("devices.cancelled", { name: deviceName }));
    devices.reload();
  }

  return (
    <>
      <PageHeader title={t("devices.title")} subtitle={t("devices.subtitle")} />
      <div className="stack">
        {notice && <Banner tone="ok">{notice}</Banner>}
        <FormError error={error} />
        {pairing && (
          <Card className="stack">
            <h2>{t("devices.pair_title", { name: pairing.name })}</h2>
            <p>{t("devices.pair_body")}</p>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={pairing.image} width={220} height={220} alt={t("devices.pair_qr_alt")} />
            <p className="small muted">{t("devices.pair_once")}</p>
            <div className="row">
              {/* The entrance screen runs in the browser (B8), so the phone app offers the link. */}
              {!isPhoneApp && (
                <Button variant="primary" onClick={() => window.location.assign(pairing.link)}>
                  {t("devices.use_this_phone")}
                </Button>
              )}
              <Button
                variant="ghost"
                onClick={() => void navigator.clipboard?.writeText(pairing.link)}
              >
                {t("devices.copy_link")}
              </Button>
            </div>
          </Card>
        )}
        <StateView loadable={devices}>
          {(list) =>
            list.length === 0 ? (
              <Card>
                <p className="muted">{t("devices.none")}</p>
              </Card>
            ) : (
              <Card className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>{t("devices.name")}</th>
                      <th>{t("devices.status")}</th>
                      <th>{t("devices.last_update")}</th>
                      <th>{t("devices.waiting")}</th>
                      <th>
                        <span className="visually-hidden">{t("platform.actions")}</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.map((device) => (
                      <tr key={device.id}>
                        <td>{device.name}</td>
                        <td>
                          <StatusBadge status={device.status} />
                          {device.is_clock_wrong && (
                            <p className="small">{t("devices.clock_wrong")}</p>
                          )}
                        </td>
                        <td>
                          {device.last_sync_at
                            ? formatDateTime(device.last_sync_at)
                            : t("devices.never")}
                        </td>
                        <td>{device.pending_scans ?? "-"}</td>
                        <td>
                          {device.status === "active" && (
                            <Button
                              variant="danger"
                              onClick={() => void cancel(device.id, device.name)}
                            >
                              {t("devices.cancel")}
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )
          }
        </StateView>
        <Card>
          <h2>{t("devices.add_title")}</h2>
          <form className="field-row" onSubmit={add} noValidate>
            <TextField
              label={t("devices.name")}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t("devices.name_example")}
              required
            />
            <Button type="submit" variant="primary" disabled={isBusy || !name.trim()}>
              {t("devices.add")}
            </Button>
          </form>
        </Card>
        <Card className="stack">
          <h2>{t("devices.flagged_title")}</h2>
          <p className="muted">{t("devices.flagged_body")}</p>
          <StateView loadable={flagged}>
            {(scans) =>
              scans.length === 0 ? (
                <p className="muted">{t("devices.flagged_none")}</p>
              ) : (
                <ul className="stack">
                  {scans.map((scan) => (
                    <li key={scan.id}>
                      <strong>{scan.member_name ?? t("devices.unknown_member")}</strong>
                      {" · "}
                      {t(`devices.flag_${scan.flag}`)}
                      <span className="small muted">
                        {" · "}
                        {formatDateTime(scan.scanned_at)}
                        {scan.device_name ? ` · ${scan.device_name}` : ""}
                      </span>
                    </li>
                  ))}
                </ul>
              )
            }
          </StateView>
        </Card>
      </div>
    </>
  );
}
