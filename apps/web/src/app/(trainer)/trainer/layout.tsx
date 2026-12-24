import { RequireRole } from "@/features/session/require-role";
import { TrainerShell } from "@/features/session/shells";
import { SessionProvider } from "@/features/session/use-session";

export default function TrainerLayout({ children }: LayoutProps<"/trainer">) {
  return (
    <SessionProvider>
      <RequireRole roles={["trainer"]}>
        <TrainerShell>{children}</TrainerShell>
      </RequireRole>
    </SessionProvider>
  );
}
