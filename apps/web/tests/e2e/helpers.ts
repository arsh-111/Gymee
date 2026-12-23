import { execSync } from "node:child_process";
import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const SEED = {
  admin: "9800000001",
  owner: { mobile: "9800000002", password: "owner-pass-1" },
  frontDesk: { mobile: "9800000003", password: "desk-pass-1" },
};

type InboxMessage = { id: string; to: string; template: string; params: Record<string, string> };

async function inbox(request: APIRequestContext): Promise<InboxMessage[]> {
  const response = await request.get("/api/v1/dev/inbox");
  return (await response.json()) as InboxMessage[];
}

/** Waits for the worker to "send" a message, then returns it from the dev inbox. */
export async function waitForMessage(
  request: APIRequestContext,
  mobile: string,
  matches: (m: InboxMessage) => boolean,
  after: string,
): Promise<InboxMessage> {
  const full = mobile.startsWith("+91") ? mobile : `+91${mobile}`;
  let found: InboxMessage | undefined;
  await expect
    .poll(
      async () => {
        const messages = await inbox(request);
        found = messages.find((m) => m.id > after && m.to === full && matches(m));
        return Boolean(found);
      },
      { timeout: 15_000 },
    )
    .toBe(true);
  return found as InboxMessage;
}

/**
 * The newest message id now. Ids are time-ordered (UUIDv7), so later messages sort
 * after it. A count would break: the inbox returns only the newest 100.
 */
export async function inboxMark(request: APIRequestContext): Promise<string> {
  return (await inbox(request))[0]?.id ?? "";
}

export async function latestCode(request: APIRequestContext, mobile: string, after: string) {
  const message = await waitForMessage(request, mobile, (m) => m.template === "login_code", after);
  return message.params.code;
}

export function randomMobile(): string {
  return `9${Math.floor(100000000 + Math.random() * 899999999)}`;
}

/**
 * The sample people sign in many times per run, from fresh browsers, which the
 * per-number code limit (B11) would refuse. Tests clear the limits first; the limit
 * itself has its own API test.
 */
export function clearRequestLimits(): void {
  execSync('docker compose exec -T db psql -U postgres -d gymee -c "TRUNCATE rate_limit_hits"', {
    cwd: "../..",
    stdio: "ignore",
  });
}

export async function signInWithCode(page: Page, mobile: string): Promise<void> {
  clearRequestLimits();
  await page.goto("/login");
  const before = await inboxMark(page.request);
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Send code" }).click();
  const code = await latestCode(page.request, mobile, before);
  await page.getByLabel("Code").fill(code);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}

export async function signInWithPassword(page: Page, mobile: string, password: string) {
  clearRequestLimits();
  await page.goto("/login");
  await page.getByRole("button", { name: /Sign in with password/ }).click();
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByLabel("Password").fill(password);
  const before = await inboxMark(page.request);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  const codeField = page.getByLabel("Code");
  // A new device also needs a code (AUTH-2); a known device goes straight in.
  const needsCode = await Promise.race([
    codeField.waitFor({ timeout: 10_000 }).then(() => true),
    page
      .waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 10_000 })
      .then(() => false),
  ]);
  if (needsCode) {
    await codeField.fill(await latestCode(page.request, mobile, before));
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    // Wait for the session: navigating away now would abort the sign-in request.
    await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  }
}

export async function shot(page: Page, name: string): Promise<void> {
  const project = test_info_project(page);
  await page.screenshot({ path: `test-results/screens/${name}-${project}.png`, fullPage: true });
}

function test_info_project(page: Page): string {
  return (page.viewportSize()?.width ?? 0) < 600 ? "phone" : "desktop";
}

/** Opens a WhatsApp link from the dev inbox as the person who received it. */
export function localPath(link: string): string {
  return link.replace(/^https?:\/\/[^/]+/, "");
}

/** Accepts an invitation link: code on WhatsApp, and a password for staff. */
export async function acceptInvitation(
  page: Page,
  link: string,
  mobile: string,
  password?: string,
) {
  await page.goto(localPath(link));
  const before = await inboxMark(page.request);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Code").fill(await latestCode(page.request, mobile, before));
  if (password) await page.getByLabel("Choose a password").fill(password);
  await page.getByRole("button", { name: "Accept and sign in" }).click();
  // Accepting hashes a password and starts a session, which can take a few seconds.
  await page.waitForURL((url) => !url.pathname.startsWith("/invite"), { timeout: 15_000 });
}

/** The platform administrator registers a fresh gym; returns its owner's details. */
export async function registerFreshGym(page: Page, ownerName: string) {
  await signInWithCode(page, SEED.admin);
  const code = `e2e-${Date.now().toString(36)}`;
  const ownerMobile = randomMobile();
  const before = await inboxMark(page.request);
  await page.getByLabel("Gym name").fill(`Gym ${code}`);
  await page.getByLabel("Gym code").fill(code);
  await page.getByLabel("City").fill("Satara");
  await page.getByLabel("State").fill("Maharashtra");
  await page.getByLabel("Owner's name").fill(ownerName);
  await page.getByLabel("Owner's mobile number").fill(ownerMobile);
  await page.getByRole("button", { name: "Register gym" }).click();
  await expect(page.getByText(`Registered ${code}`)).toBeVisible();
  const invitation = await waitForMessage(
    page.request,
    ownerMobile,
    (m) => m.template === "staff_invitation",
    before,
  );
  return { code, ownerMobile, link: invitation.params.link };
}
