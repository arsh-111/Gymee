import type { CapacitorConfig } from "@capacitor/cli";

/**
 * The Android app (docs/decisions/0003). Its screens come from the phone, but under the
 * website's own address, so the sign-in cookies, photos and links work as they do there;
 * MainActivity sends only /api over the network. Changing the address later starts people
 * afresh: sign-in and workouts still waiting to be sent belong to the old one.
 */
const site = new URL(process.env.APP_BASE_URL ?? "http://localhost:3000");

const config: CapacitorConfig = {
  // Google Play ties the app to this id for good after the first upload.
  appId: "com.jymee.app",
  appName: "jymee",
  webDir: "out",
  backgroundColor: "#FBF8F1",
  server: {
    hostname: site.host,
    androidScheme: site.protocol === "https:" ? "https" : "http",
    errorPath: "old-phone.html",
  },
  android: {
    path: "../android",
    // The oldest version Next.js supports; Google Play updates it on its own on most phones.
    minWebViewVersion: 111,
  },
  plugins: {
    // Dark icons in the status bar, as the screens stay light when the phone is in dark mode.
    SystemBars: { style: "LIGHT" },
    // MSG-8: show them while the app is open too.
    PushNotifications: { presentationOptions: ["alert", "sound"] },
  },
};

export default config;
