"use client";

import { useEffect } from "react";
import { clearLentFiles } from "@/lib/files";
import { startNotifications } from "@/lib/notifications";

/** Screens with nothing behind them: going back from one leaves the app. */
const FIRST_SCREENS = new Set(["/", "/login", "/home", "/staff", "/trainer", "/platform"]);

async function connectPhone(): Promise<void> {
  const [{ App }, { Printer }] = await Promise.all([
    import("@capacitor/app"),
    import("@/lib/phone-plugins"),
  ]);
  await App.addListener("backButton", ({ canGoBack }) => {
    const dialogs = document.querySelectorAll<HTMLDialogElement>("dialog[open]");
    const top = dialogs[dialogs.length - 1];
    if (top) top.close();
    else if (canGoBack && !FIRST_SCREENS.has(window.location.pathname)) window.history.back();
    else void App.minimizeApp();
  });
  window.print = () => void Printer.print();
  await startNotifications();
  await clearLentFiles();
}

/** Ties the screens to the phone: its back button, printing, notifications and the files lent
 * to other apps. Only in the phone app, mounted once by the root layout and never removed. */
export function PhoneApp() {
  useEffect(() => void connectPhone(), []);
  return null;
}
