import type { Metadata } from "next";
import { ForGymsPage } from "@/features/home-page/for-gyms-page";
import { APP_NAME } from "@/lib/brand";
import { t } from "@/lib/i18n";

export const metadata: Metadata = { title: `${t("home.nav_gyms")} · ${APP_NAME}` };

export default function ForGyms() {
  return <ForGymsPage />;
}
