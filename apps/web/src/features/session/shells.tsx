"use client";

import { reloadTo } from "@/lib/navigation";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api, setActiveGymId } from "@/lib/api";
import { t } from "@/lib/i18n";
import { clearPersonalCopies, useOfflineCopies } from "@/lib/offline";
import { ButtonLink } from "@/components/ui/button";
import { useSession } from "./use-session";
import styles from "./shells.module.css";

const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME ?? "Gym App";

type NavItem = { href: string; label: string; roles?: string[] };

function isCurrent(pathname: string, href: string, exact: boolean): boolean {
  return exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}

async function signOut(): Promise<void> {
  await api.POST("/api/v1/auth/logout");
  setActiveGymId(null);
  await clearPersonalCopies();
  reloadTo("/login");
}

function GymSwitcher() {
  const { me, activeGym, switchGym } = useSession();
  const gyms = me.data?.gyms ?? [];
  if (gyms.length < 2 || !activeGym) return null;
  return (
    <label>
      <span className="visually-hidden">{t("shell.switch_gym")}</span>
      <select
        className={styles.switcher}
        value={activeGym.gym_id}
        onChange={(event) => switchGym(event.target.value)}
      >
        {gyms.map((gym) => (
          <option key={gym.gym_id} value={gym.gym_id}>
            {gym.name}
          </option>
        ))}
      </select>
    </label>
  );
}

function TopBar({ nav, action }: { nav: NavItem[]; action?: React.ReactNode }) {
  const pathname = usePathname();
  const { activeGym } = useSession();
  const visible = nav.filter(
    (item) => !item.roles || item.roles.some((role) => activeGym?.roles.includes(role)),
  );
  return (
    <header className={styles.topBar}>
      <a href="#main" className={styles.skip}>
        {t("shell.skip_to_content")}
      </a>
      <div className={styles.topInner}>
        <Link href={visible[0]?.href ?? "/"} className={styles.brand}>
          {APP_NAME}
          {activeGym && <span className={styles.brandGym}>{activeGym.name}</span>}
        </Link>
        <GymSwitcher />
        {action}
        <button type="button" className={styles.signOut} onClick={() => void signOut()}>
          {t("shell.sign_out")}
        </button>
      </div>
      {visible.length > 1 && (
        <nav className={styles.nav} aria-label={t("shell.main_menu")}>
          {visible.map((item, index) => (
            <Link
              key={item.href}
              href={item.href}
              className={styles.navLink}
              aria-current={isCurrent(pathname, item.href, index === 0) ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      )}
    </header>
  );
}

/** Owner and front desk. The yellow "Add member" is always in reach (Screens rules). */
export function StaffShell({ children }: { children: React.ReactNode }) {
  const nav: NavItem[] = [
    { href: "/staff", label: t("shell.home") },
    { href: "/staff/members", label: t("shell.members") },
    { href: "/staff/check-in", label: t("shell.check_in") },
    { href: "/staff/requests", label: t("shell.requests"), roles: ["owner"] },
    { href: "/staff/plans", label: t("shell.plans") },
    { href: "/staff/trainers", label: t("shell.trainers"), roles: ["owner"] },
    { href: "/staff/payments", label: t("shell.payments") },
    { href: "/staff/analytics", label: t("shell.analytics"), roles: ["owner"] },
    { href: "/staff/call-list", label: t("shell.call_list") },
    { href: "/staff/messages", label: t("shell.messages"), roles: ["owner"] },
    { href: "/staff/settings", label: t("shell.settings"), roles: ["owner"] },
  ];
  return (
    <>
      <TopBar
        nav={nav}
        action={
          <ButtonLink href="/staff/members/new" variant="accent">
            {t("shell.add_member")}
          </ButtonLink>
        }
      />
      <main id="main" className={styles.main}>
        {children}
      </main>
    </>
  );
}

export function PlatformShell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <TopBar
        nav={[
          { href: "/platform", label: t("shell.gyms") },
          { href: "/platform/exercises", label: t("shell.exercises") },
        ]}
      />
      <main id="main" className={styles.main}>
        {children}
      </main>
    </>
  );
}

function BottomNav({ items }: { items: NavItem[] }) {
  const pathname = usePathname();
  return (
    <nav className={styles.bottomNav} aria-label={t("shell.main_menu")}>
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          className={styles.bottomLink}
          aria-current={isCurrent(pathname, item.href, false) ? "page" : undefined}
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );
}

/** Members and personal accounts: phone first, with a bottom menu. */
export function MemberShell({ children }: { children: React.ReactNode }) {
  const { activeGym } = useSession();
  useOfflineCopies();
  const items: NavItem[] = [
    { href: "/home", label: t("shell.home") },
    { href: "/progress", label: t("shell.progress") },
    { href: "/plan", label: t("shell.plan") },
    { href: "/exercises", label: t("shell.moves") },
  ];
  const isMember = activeGym?.roles.includes("member") ?? false;
  if (isMember) items.push({ href: "/fees", label: t("shell.fees") });
  else items.push({ href: "/account", label: t("shell.account") });
  return (
    <>
      <TopBar
        nav={[]}
        action={
          // Members have Fees in the bottom menu, so Account moves up here.
          isMember ? (
            <Link href="/account" className={styles.signOut}>
              {t("shell.account")}
            </Link>
          ) : undefined
        }
      />
      <main id="main" className={styles.mainNarrow}>
        {children}
      </main>
      <BottomNav items={items} />
    </>
  );
}

export function TrainerShell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <TopBar
        nav={[
          { href: "/trainer", label: t("shell.trainees") },
          { href: "/trainer/templates", label: t("shell.templates") },
          { href: "/exercises", label: t("shell.moves") },
          { href: "/trainer/profile", label: t("shell.my_details") },
        ]}
      />
      <main id="main" className={styles.main}>
        {children}
      </main>
    </>
  );
}
