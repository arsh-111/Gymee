import { RequireRole } from "@/features/session/require-role";
import { MemberShell } from "@/features/session/shells";
import { SessionProvider } from "@/features/session/use-session";

export default function MemberLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionProvider>
      <RequireRole>
        <MemberShell>{children}</MemberShell>
      </RequireRole>
    </SessionProvider>
  );
}
