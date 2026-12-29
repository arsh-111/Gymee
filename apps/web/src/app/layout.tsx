import type { Metadata, Viewport } from "next";
import { DM_Sans, Plus_Jakarta_Sans } from "next/font/google";
import { APP_NAME } from "@/lib/brand";
import { isPhoneApp } from "@/lib/phone-app";
import { CookieQuestion } from "@/components/ui/cookie-choice";
import { PhoneApp } from "@/features/session/phone-app";
import "./globals.css";

// B7: downloaded at build time and served from our own app.
const dmSans = DM_Sans({ variable: "--font-dm-sans", subsets: ["latin", "latin-ext"] });
const jakarta = Plus_Jakarta_Sans({ variable: "--font-jakarta", subsets: ["latin", "latin-ext"] });

export const metadata: Metadata = {
  title: APP_NAME,
  description: "Track workouts, gym visits and memberships in one place.",
  manifest: "/manifest.webmanifest",
};

// `cover` lets the bottom menu reach the edge and pad itself past the phone's home bar.
export const viewport: Viewport = {
  themeColor: "#FBF8F1",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${dmSans.variable} ${jakarta.variable}`}>
      {/* The phone app's build only: the website sends this as a header. */}
      {process.env.CONTENT_SECURITY_POLICY && (
        <head>
          <meta httpEquiv="Content-Security-Policy" content={process.env.CONTENT_SECURITY_POLICY} />
        </head>
      )}
      <body>
        {/* First, so a keyboard or screen reader reaches the question before the page. */}
        <CookieQuestion />
        {children}
        {isPhoneApp && <PhoneApp />}
      </body>
    </html>
  );
}
