import { RequireRole } from "@/features/session/require-role";
import { StaffShell } from "@/features/session/shells";
import { SessionProvider } from "@/features/session/use-session";

export default function StaffLayout({ children }: LayoutProps<"/staff">) {
  return (
    <SessionProvider>
      <RequireRole roles={["owner", "front_desk"]}>
        <StaffShell>{children}</StaffShell>
      </RequireRole>
    </SessionProvider>
  );
}
