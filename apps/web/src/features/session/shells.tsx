"use client";

import {
  Building2,
  CalendarDays,
  ChartColumn,
  ChartLine,
  ClipboardList,
  Dumbbell,
  Ellipsis,
  House,
  Inbox,
  LogOut,
  MessageCircle,
  PhoneCall,
  Plus,
  ScanLine,
  Settings,
  Tags,
  UserRound,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { reloadTo } from "@/lib/navigation";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api, setActiveGymId } from "@/lib/api";
import { t } from "@/lib/i18n";
import { Logo } from "@/components/ui/logo";
import { clearPersonalCopies, useOfflineCopies } from "@/lib/offline";
import { isPhoneApp } from "@/lib/phone-app";
import { ButtonLink } from "@/components/ui/button";
import { LegalLinks } from "@/components/ui/cookie-choice";
import { Dialog } from "@/components/ui/dialog";
import { TabBar, TabButton } from "@/components/ui/tab-bar";
import { ThisPhone } from "./this-phone";
import { useSession } from "./use-session";
import styles from "./shells.module.css";

type NavItem = { href: string; label: string; icon: LucideIcon; roles?: string[] };

/** The bottom menu holds five choices: with more, the fifth is "More". */
const BOTTOM_CHOICES = 5;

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

/** The frame of every signed-in screen: a light top bar, then the menu along the bottom on
 * phones and tablets, or down the left side on wide screens. The first four choices of
 * `nav` are the ones always in reach on a phone. */
function AppShell({
  nav,
  action,
  children,
}: {
  nav: NavItem[];
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { activeGym } = useSession();
  const [isMoreOpen, setIsMoreOpen] = useState(false);
  const visible = nav
    .filter((item) => !item.roles || item.roles.some((role) => activeGym?.roles.includes(role)))
    .map((item, index) => ({ ...item, isCurrent: isCurrent(pathname, item.href, index === 0) }));
  const hasMore = visible.length > BOTTOM_CHOICES;
  const inReach = hasMore ? visible.slice(0, BOTTOM_CHOICES - 1) : visible;
  const rest = hasMore ? visible.slice(BOTTOM_CHOICES - 1) : [];
  const links = (items: typeof visible) =>
    items.map(({ href, label, icon: Icon, isCurrent: isHere }) => (
      <Link
        key={href}
        href={href}
        className={styles.navLink}
        aria-current={isHere ? "page" : undefined}
        onClick={() => setIsMoreOpen(false)}
      >
        <Icon size={20} aria-hidden="true" />
        {label}
      </Link>
    ));
  return (
    <>
      <header className={styles.topBar}>
        <a href="#main" className={styles.skip}>
          {t("shell.skip_to_content")}
        </a>
        <div className={styles.topInner}>
          <Link href={visible[0]?.href ?? "/"} className={styles.brand}>
            <Logo />
            {activeGym && <span className={styles.brandGym}>{activeGym.name}</span>}
          </Link>
          <GymSwitcher />
          {action}
          {isPhoneApp ? (
            <ThisPhone className={styles.iconButton} onSignOut={() => void signOut()} />
          ) : (
            <button
              type="button"
              className={styles.iconButton}
              aria-label={t("shell.sign_out")}
              title={t("shell.sign_out")}
              onClick={() => void signOut()}
            >
              <LogOut size={20} aria-hidden="true" />
            </button>
          )}
        </div>
      </header>
      <div className={styles.body}>
        <nav className={styles.sideNav} aria-label={t("shell.main_menu")}>
          {links(visible)}
        </nav>
        <main id="main" className={styles.main}>
          {children}
          <LegalLinks />
        </main>
      </div>
      <nav className={styles.bottomNav} aria-label={t("shell.main_menu")} data-bottom-menu>
        <TabBar items={inReach}>
          {hasMore && (
            <TabButton
              icon={Ellipsis}
              label={t("shell.more")}
              isCurrent={rest.some((item) => item.isCurrent)}
              onClick={() => setIsMoreOpen(true)}
            />
          )}
        </TabBar>
      </nav>
      {hasMore && (
        <Dialog open={isMoreOpen} onClose={() => setIsMoreOpen(false)} title={t("shell.more")}>
          <nav className={styles.moreList} aria-label={t("shell.more")}>
            {links(rest)}
          </nav>
        </Dialog>
      )}
    </>
  );
}

/** Owner and front desk. The peach "Add member" is always in reach (Screens rules). */
export function StaffShell({ children }: { children: React.ReactNode }) {
  const nav: NavItem[] = [
    { href: "/staff", label: t("shell.home"), icon: House },
    { href: "/staff/members", label: t("shell.members"), icon: Users },
    { href: "/staff/check-in", label: t("shell.check_in"), icon: ScanLine },
    { href: "/staff/payments", label: t("shell.payments"), icon: Wallet },
    { href: "/staff/requests", label: t("shell.requests"), icon: Inbox, roles: ["owner"] },
    { href: "/staff/plans", label: t("shell.plans"), icon: Tags },
    { href: "/staff/trainers", label: t("shell.trainers"), icon: Dumbbell, roles: ["owner"] },
    { href: "/staff/analytics", label: t("shell.analytics"), icon: ChartColumn, roles: ["owner"] },
    { href: "/staff/call-list", label: t("shell.call_list"), icon: PhoneCall },
    { href: "/staff/messages", label: t("shell.messages"), icon: MessageCircle, roles: ["owner"] },
    { href: "/staff/settings", label: t("shell.settings"), icon: Settings, roles: ["owner"] },
  ];
  return (
    <AppShell
      nav={nav}
      action={
        <ButtonLink href="/staff/members/new" variant="accent">
          <Plus size={18} aria-hidden="true" />
          {t("shell.add_member")}
        </ButtonLink>
      }
    >
      {children}
    </AppShell>
  );
}

export function PlatformShell({ children }: { children: React.ReactNode }) {
  return (
    <AppShell
      nav={[
        { href: "/platform", label: t("shell.gyms"), icon: Building2 },
        { href: "/platform/exercises", label: t("shell.exercises"), icon: Dumbbell },
      ]}
    >
      {children}
    </AppShell>
  );
}

/** Members and personal accounts: phone first. */
export function MemberShell({ children }: { children: React.ReactNode }) {
  const { activeGym } = useSession();
  useOfflineCopies();
  const isMember = activeGym?.roles.includes("member") ?? false;
  const nav: NavItem[] = [
    { href: "/home", label: t("shell.home"), icon: House },
    { href: "/progress", label: t("shell.progress"), icon: ChartLine },
    { href: "/plan", label: t("shell.plan"), icon: CalendarDays },
    { href: "/exercises", label: t("shell.moves"), icon: Dumbbell },
    isMember
      ? { href: "/fees", label: t("shell.fees"), icon: Wallet }
      : { href: "/account", label: t("shell.account"), icon: UserRound },
  ];
  return (
    <AppShell
      nav={nav}
      action={
        // Members have Fees in the menu, so Account moves up here.
        isMember ? (
          <Link href="/account" className={styles.iconButton} aria-label={t("shell.account")}>
            <UserRound size={20} aria-hidden="true" />
          </Link>
        ) : undefined
      }
    >
      {children}
    </AppShell>
  );
}

export function TrainerShell({ children }: { children: React.ReactNode }) {
  return (
    <AppShell
      nav={[
        { href: "/trainer", label: t("shell.trainees"), icon: Users },
        { href: "/trainer/templates", label: t("shell.templates"), icon: ClipboardList },
        { href: "/exercises", label: t("shell.moves"), icon: Dumbbell },
        { href: "/trainer/profile", label: t("shell.my_details"), icon: UserRound },
      ]}
    >
      {children}
    </AppShell>
  );
}
