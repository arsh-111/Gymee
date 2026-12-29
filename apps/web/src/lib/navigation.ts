import { isPhoneApp } from "./phone-app";

/**
 * Full page load. Used only after signing in, signing out or switching gym, so no
 * screen keeps another person's or another gym's data in memory. It replaces the page, so
 * going back does not return to a sign-in form or to another gym.
 */
export function reloadTo(path: string): void {
  window.location.replace(path);
}

/**
 * Go to another site to pay or to approve AutoPay. The website leaves for it, and the site
 * sends the person back. The phone app opens the site above itself, and calls `onReturn`
 * once the person is back, whether they closed the page or followed its link to the app.
 */
export async function visitSite(url: string, onReturn: () => void): Promise<void> {
  if (!isPhoneApp) return window.location.assign(url);
  const [{ App }, { Browser }] = await Promise.all([
    import("@capacitor/app"),
    import("@capacitor/browser"),
  ]);
  await Browser.open({ url });
  const resumed = await App.addListener("resume", () => {
    void resumed.remove();
    onReturn();
  });
}

/** A `next` path from the address bar, kept only if it stays on this site: a relative
 * path, never `//host` or `/\\host`, so a link cannot send someone elsewhere after sign-in. */
export function safeNext(raw: string | null): string | null {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return null;
  return raw;
}
