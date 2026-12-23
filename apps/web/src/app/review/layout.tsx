import { RequireRole } from "@/features/session/require-role";
import { MemberShell } from "@/features/session/shells";
import { SessionProvider } from "@/features/session/use-session";

/** `/review`: qualified trainers who approve the library (EXL-8). The server refuses
 * everyone else; the page explains instead of failing. */
export default function ReviewLayout({ children }: LayoutProps<"/review">) {
  return (
    <SessionProvider>
      <RequireRole>
        <MemberShell>{children}</MemberShell>
      </RequireRole>
    </SessionProvider>
  );
}
