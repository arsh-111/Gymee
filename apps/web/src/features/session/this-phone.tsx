"use client";

import { Smartphone } from "lucide-react";
import { useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { APP_NAME } from "@/lib/brand";
import { t } from "@/lib/i18n";
import { areNotificationsOn, canNotify, setNotifications } from "@/lib/notifications";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { CheckboxField } from "@/components/ui/field";
import { FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "./use-session";

const SHOWN_KEY = "this-phone-shown";

/** The phone app's choices for this phone: notifications, the lock, and signing out. In place
 * of the website's sign-out button. It opens by itself once, so people learn it is there. */
export function ThisPhone({ className, onSignOut }: { className?: string; onSignOut: () => void }) {
  const { me } = useSession();
  const [isOpen, setIsOpen] = useState(false);
  // Undefined while unknown, and for good in a plain browser showing the app's files.
  const [isLockOn, setIsLockOn] = useState<boolean>();
  const [isNotifying, setIsNotifying] = useState<boolean>();
  const { isBusy, error, run } = useFormAction();
  const gyms = me.data?.gyms ?? [];
  // Messages go to members, and to people still waiting for a gym's answer.
  const getsMessages = gyms.length === 0 || gyms.some((gym) => gym.roles.includes("member"));

  useEffect(() => {
    async function readChoices() {
      const { AppLock } = await import("@/lib/phone-plugins");
      setIsLockOn((await AppLock.get()).isOn);
      if (canNotify) setIsNotifying(await areNotificationsOn());
      if (window.localStorage.getItem(SHOWN_KEY)) return;
      window.localStorage.setItem(SHOWN_KEY, "yes");
      setIsOpen(true);
    }
    readChoices().catch(() => undefined);
  }, []);

  async function changeLock(isOn: boolean) {
    const { AppLock } = await import("@/lib/phone-plugins");
    await run(async () => {
      try {
        setIsLockOn((await AppLock.set({ isOn })).isOn);
      } catch (caught) {
        // Closing the phone's own check is a choice: the switch stays as it was.
        const { code } = caught as { code?: string };
        if (code !== "CANCELLED") throw new ApiError(0, "no_phone_lock", null);
      }
    });
  }

  async function changeNotifications(isOn: boolean) {
    await run(async () => {
      await setNotifications(isOn);
      setIsNotifying(isOn);
    });
  }

  return (
    <>
      <button
        type="button"
        className={className}
        aria-label={t("phone.title")}
        title={t("phone.title")}
        onClick={() => setIsOpen(true)}
      >
        <Smartphone size={20} aria-hidden="true" />
      </button>
      <Dialog open={isOpen} onClose={() => setIsOpen(false)} title={t("phone.title")}>
        <div className="stack">
          <FormError error={error} />
          {isNotifying !== undefined && getsMessages && (
            <CheckboxField
              label={t("phone.notifications")}
              checked={isNotifying}
              disabled={isBusy}
              onChange={(event) => void changeNotifications(event.target.checked)}
            />
          )}
          {isLockOn !== undefined && (
            <CheckboxField
              label={t("phone.lock", { app: APP_NAME })}
              checked={isLockOn}
              disabled={isBusy}
              onChange={(event) => void changeLock(event.target.checked)}
            />
          )}
          <Button variant="primary" onClick={() => setIsOpen(false)}>
            {t("phone.done")}
          </Button>
          <Button variant="ghost" onClick={onSignOut}>
            {t("shell.sign_out")}
          </Button>
        </div>
      </Dialog>
    </>
  );
}
