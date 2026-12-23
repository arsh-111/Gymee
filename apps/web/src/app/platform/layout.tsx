import { RequireRole } from "@/features/session/require-role";
import { PlatformShell } from "@/features/session/shells";
import { SessionProvider } from "@/features/session/use-session";

export default function PlatformLayout({ children }: LayoutProps<"/platform">) {
  return (
    <SessionProvider>
      <RequireRole platform>
        <PlatformShell>{children}</PlatformShell>
      </RequireRole>
    </SessionProvider>
  );
}
