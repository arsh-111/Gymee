/** True in the phone app's own build of the screens (next.config.ts), never on the website.
 * Code for phones is loaded with `import()` behind this, so the website never downloads it. */
export const isPhoneApp = process.env.NEXT_PUBLIC_IS_PHONE_APP === "true";
