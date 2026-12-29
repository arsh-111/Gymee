import { registerPlugin } from "@capacitor/core";

/** The app's own Android code, in apps/android (AppLock.java, Printer.java). Load this file
 * with `import()` behind `isPhoneApp`, so the website never downloads it. */
export const AppLock = registerPlugin<{
  get(): Promise<{ isOn: boolean }>;
  /** Asks for the phone's own check first. Fails with the code NO_PHONE_LOCK when the phone
   * has none, or CANCELLED. */
  set(choice: { isOn: boolean }): Promise<{ isOn: boolean }>;
}>("AppLock");

export const Printer = registerPlugin<{ print(): Promise<void> }>("Printer");
