import { reloadTo, safeNext } from "@/lib/navigation";
import type { Me } from "@/features/session/use-session";
import { homeFor } from "@/features/session/use-session";
import { api, getActiveGymId, unwrap } from "@/lib/api";

/** After signing in: back to the page that sent the person here, if it is on this site,
 * else the right home for their roles. */
export async function goHome(next: string | null = null): Promise<void> {
  const me: Me = unwrap(await api.GET("/api/v1/me"));
  reloadTo(safeNext(next) ?? homeFor(me, getActiveGymId()));
}
