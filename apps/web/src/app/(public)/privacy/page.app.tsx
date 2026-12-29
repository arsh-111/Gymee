import { AppFrame } from "@/features/privacy/app-frame";
import { PrivacyNotice } from "@/features/privacy/privacy-notice";

/** The phone app's page; the website's is page.web.tsx. */
export default function AppPrivacyPage() {
  return (
    <AppFrame>
      <PrivacyNotice />
    </AppFrame>
  );
}
