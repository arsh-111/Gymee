import type { Metadata } from "next";

// The entrance device installs its own app, which opens straight on this screen (B8).
export const metadata: Metadata = { manifest: "/entrance.webmanifest" };

export default function EntranceLayout({ children }: { children: React.ReactNode }) {
  return children;
}
