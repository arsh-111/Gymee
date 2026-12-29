import { api, ApiError, setActiveGymId, unwrap } from "./api";
import { t } from "./i18n";
import { safeNext } from "./navigation";
import { isPhoneApp } from "./phone-app";

/** MSG-8: only a build that carries the Firebase project's own file can be reached. */
export const canNotify = isPhoneApp && process.env.NEXT_PUBLIC_CAN_NOTIFY === "true";

/** Kept on this phone while the person wants notifications here. */
const WANTED_KEY = "notifications-wanted";

/** The channel the API names in each one (integrations/push/firebase.py). */
const CHANNEL_ID = "messages";

/** At each start of the app: a tap opens the right screen, and the server learns this phone's
 * token, which Google changes from time to time. */
export async function startNotifications(): Promise<void> {
  if (!canNotify) return;
  const { PushNotifications } = await import("@capacitor/push-notifications");
  await PushNotifications.addListener("pushNotificationActionPerformed", ({ notification }) => {
    const { path, gym_id: gymId } = notification.data as { path?: string; gym_id?: string };
    const screen = safeNext(path ?? null);
    if (!screen) return;
    if (gymId) setActiveGymId(gymId);
    window.location.assign(screen);
  });
  await PushNotifications.addListener("registration", ({ value }) => {
    void api.PUT("/api/v1/me/push-token", { body: { token: value } });
  });
  await PushNotifications.addListener("registrationError", ({ error }) => console.warn(error));
  if (window.localStorage.getItem(WANTED_KEY)) await PushNotifications.register();
}

export async function areNotificationsOn(): Promise<boolean> {
  if (!window.localStorage.getItem(WANTED_KEY)) return false;
  const { PushNotifications } = await import("@capacitor/push-notifications");
  return (await PushNotifications.checkPermissions()).receive === "granted";
}

/** Turn them on or off on this phone. Raises notifications_blocked when the person has
 * refused them in the phone's settings, or notifications_unavailable when Google cannot
 * reach this phone. */
export async function setNotifications(isOn: boolean): Promise<void> {
  const { PushNotifications } = await import("@capacitor/push-notifications");
  if (!isOn) {
    unwrap(await api.PUT("/api/v1/me/push-token", { body: { token: null } }));
    await PushNotifications.unregister();
    window.localStorage.removeItem(WANTED_KEY);
    return;
  }
  if ((await PushNotifications.requestPermissions()).receive !== "granted") {
    throw new ApiError(0, "notifications_blocked", null);
  }
  // Android lists the channel under this name in the app's settings.
  await PushNotifications.createChannel({
    id: CHANNEL_ID,
    name: t("phone.channel"),
    importance: 4,
  });
  const isReachable = new Promise<boolean>((resolve) => {
    void PushNotifications.addListener("registration", () => resolve(true));
    void PushNotifications.addListener("registrationError", () => resolve(false));
  });
  await PushNotifications.register();
  if (!(await isReachable)) throw new ApiError(0, "notifications_unavailable", null);
  window.localStorage.setItem(WANTED_KEY, "yes");
}
