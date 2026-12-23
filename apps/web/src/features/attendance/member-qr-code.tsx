"use client";

import { useEffect, useState } from "react";
import { openDB } from "idb";
import QRCode from "qrcode";
import { api, unwrap } from "@/lib/api";
import { makePhoneCode, makePhoneKey } from "@/lib/entrance-codes";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Banner } from "@/components/ui/state-view";
import { useSession } from "@/features/session/use-session";
import styles from "./attendance.module.css";

type SavedKey = {
  credentialId: string;
  privateKey: CryptoKey;
  offsetMs: number;
  refreshSeconds: number;
};

const KEYS_DB = "gymee-member-qr";
const DEFAULT_REFRESH_SECONDS = 30;

function keysDb() {
  return openDB(KEYS_DB, 1, {
    upgrade(database) {
      database.createObjectStore("keys");
    },
  });
}

/** This phone's key for this gym, registered with the server if it is new or no longer
 * the active one. Offline, the saved key is used as it is (B8: works after first login). */
async function loadKey(slot: string): Promise<SavedKey | null> {
  const db = await keysDb();
  try {
    const saved = (await db.get("keys", slot)) as SavedKey | undefined;
    let server;
    try {
      server = unwrap(await api.GET("/api/v1/me/qr-key"));
    } catch (error) {
      if (saved) return saved;
      throw error;
    }
    const offsetMs = Date.parse(server.server_time) - Date.now();
    const refreshSeconds = server.refresh_seconds;
    if (saved && server.credential_id === saved.credentialId) {
      const updated = { ...saved, offsetMs, refreshSeconds };
      await db.put("keys", updated, slot);
      return updated;
    }
    // A new phone, a cleared browser, or another phone took over: make a new key; the
    // server cancels the old one.
    const { keys, publicKey } = await makePhoneKey();
    const registered = unwrap(
      await api.PUT("/api/v1/me/qr-key", { body: { public_key: publicKey } }),
    );
    const fresh: SavedKey = {
      credentialId: registered.credential_id!,
      privateKey: keys.privateKey,
      offsetMs: Date.parse(registered.server_time) - Date.now(),
      refreshSeconds: registered.refresh_seconds,
    };
    await db.put("keys", fresh, slot);
    return fresh;
  } finally {
    db.close();
  }
}

/** ATT-2: the member's entrance code, made on the phone and changed every 30 seconds. */
export function MemberQrCode({ isOpen, onToggle }: { isOpen: boolean; onToggle: () => void }) {
  const { me, activeGym } = useSession();
  const slot = me.data && activeGym ? `${activeGym.gym_id}:${me.data.user_id}` : null;
  const [key, setKey] = useState<SavedKey | null>(null);
  const [image, setImage] = useState<string | null>(null);
  const [problem, setProblem] = useState(false);

  useEffect(() => {
    if (!isOpen || !slot) return;
    let isActive = true;
    loadKey(slot)
      .then((loaded) => isActive && setKey(loaded))
      .catch(() => isActive && setProblem(true));
    return () => {
      isActive = false;
    };
  }, [isOpen, slot]);

  useEffect(() => {
    if (!isOpen || !key) return;
    let isActive = true;
    const draw = async () => {
      const code = await makePhoneCode(key.credentialId, key.privateKey, Date.now() + key.offsetMs);
      const url = await QRCode.toDataURL(code, {
        margin: 2,
        width: 280,
        errorCorrectionLevel: "M",
      });
      if (isActive) setImage(url);
    };
    void draw();
    const timer = window.setInterval(
      () => void draw(),
      (key.refreshSeconds || DEFAULT_REFRESH_SECONDS) * 1000,
    );
    return () => {
      isActive = false;
      window.clearInterval(timer);
    };
  }, [isOpen, key]);

  return (
    <Card className="stack">
      <div className="spread">
        <h2>{t("qr.title")}</h2>
        <Button variant="ghost" onClick={onToggle} aria-expanded={isOpen}>
          {t(isOpen ? "qr.hide" : "qr.show")}
        </Button>
      </div>
      {isOpen &&
        (problem ? (
          <Banner tone="bad">{t("qr.problem")}</Banner>
        ) : (
          <div className={styles.qr}>
            {image ? (
              // A data URL made on this phone; next/image cannot optimise it.
              // eslint-disable-next-line @next/next/no-img-element
              <img src={image} width={280} height={280} alt={t("qr.alt")} data-code-ready="true" />
            ) : (
              <div className={styles.qrPlaceholder} aria-busy="true" />
            )}
            <p className="muted">{t("qr.hint")}</p>
          </div>
        ))}
    </Card>
  );
}
