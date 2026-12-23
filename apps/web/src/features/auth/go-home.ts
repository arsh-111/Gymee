import { reloadTo } from "@/lib/navigation";
import type { Me } from "@/features/session/use-session";
import { homeFor } from "@/features/session/use-session";
import { api, getActiveGymId, unwrap } from "@/lib/api";

/** After signing in: load the account and go to the right home for its roles. */
export async function goHome(): Promise<void> {
  const me: Me = unwrap(await api.GET("/api/v1/me"));
  reloadTo(homeFor(me, getActiveGymId()));
}
