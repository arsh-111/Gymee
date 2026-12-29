"use client";

import { reloadTo } from "@/lib/navigation";
import { createContext, useContext, useEffect, useMemo } from "react";
import type { components } from "@gymee/api-client";
import { api, getActiveGymId, setActiveGymId, unwrap } from "@/lib/api";
import { useApi, type Loadable } from "@/lib/use-api";

export type Me = components["schemas"]["Me"];
export type GymMembership = components["schemas"]["GymMembership"];

type Session = {
  me: Loadable<Me>;
  activeGym: GymMembership | null;
  switchGym: (gymId: string) => void;
};

const SessionContext = createContext<Session | null>(null);

/** Loads the signed-in person once for a whole area of the app. */
export function SessionProvider({ children }: { children: React.ReactNode }) {
  const me = useApi(async () => unwrap(await api.GET("/api/v1/me")), []);
  // A gym kept on this device after the person left it, or named by an old notification:
  // every request would ask for it and be refused.
  useEffect(() => {
    const wanted = getActiveGymId();
    if (!me.data || !wanted || me.data.gyms.some((g) => g.gym_id === wanted)) return;
    setActiveGymId(null);
    reloadTo(window.location.pathname + window.location.search);
  }, [me.data]);
  const value = useMemo<Session>(() => {
    const gyms = me.data?.gyms ?? [];
    const wanted = getActiveGymId();
    const activeGym = gyms.find((g) => g.gym_id === wanted) ?? gyms[0] ?? null;
    return {
      me,
      activeGym,
      switchGym: (gymId: string) => {
        setActiveGymId(gymId);
        reloadTo(homeFor(me.data, gymId));
      },
    };
  }, [me]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession needs a SessionProvider");
  return session;
}

/** Where a person lands after signing in, by their roles in the chosen gym. */
export function homeFor(me: Me | undefined, gymId?: string | null): string {
  if (!me) return "/login";
  const gym = me.gyms.find((g) => g.gym_id === gymId) ?? me.gyms[0];
  if (!gym) return me.is_platform_admin ? "/platform" : "/home";
  if (gym.roles.includes("owner") || gym.roles.includes("front_desk")) return "/staff";
  if (gym.roles.includes("trainer")) return "/trainer";
  return "/home";
}
