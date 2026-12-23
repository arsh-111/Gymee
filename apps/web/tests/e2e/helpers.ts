import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const SEED = {
  admin: "9800000001",
  owner: { mobile: "9800000002", password: "owner-pass-1" },
  frontDesk: { mobile: "9800000003", password: "desk-pass-1" },
};

type InboxMessage = { to: string; template: string; params: Record<string, string> };

async function inbox(request: APIRequestContext): Promise<InboxMessage[]> {
  const response = await request.get("/api/v1/dev/inbox");
  return (await response.json()) as InboxMessage[];
}

/** Waits for the worker to "send" a message, then returns it from the dev inbox. */
export async function waitForMessage(
  request: APIRequestContext,
  mobile: string,
  matches: (m: InboxMessage) => boolean,
  after: number,
): Promise<InboxMessage> {
  const full = mobile.startsWith("+91") ? mobile : `+91${mobile}`;
  let found: InboxMessage | undefined;
  await expect
    .poll(
      async () => {
        const messages = await inbox(request);
        found = messages.slice(0, messages.length - after).find((m) => m.to === full && matches(m));
        return Boolean(found);
      },
      { timeout: 15_000 },
    )
    .toBe(true);
  return found as InboxMessage;
}

export async function inboxSize(request: APIRequestContext): Promise<number> {
  return (await inbox(request)).length;
}

export async function latestCode(request: APIRequestContext, mobile: string, after: number) {
  const message = await waitForMessage(request, mobile, (m) => m.template === "login_code", after);
  return message.params.code;
}

export function randomMobile(): string {
  return `9${Math.floor(100000000 + Math.random() * 899999999)}`;
}

export async function signInWithCode(page: Page, mobile: string): Promise<void> {
  await page.goto("/login");
  const before = await inboxSize(page.request);
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Send code" }).click();
  const code = await latestCode(page.request, mobile, before);
  await page.getByLabel("Code").fill(code);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}

export async function signInWithPassword(page: Page, mobile: string, password: string) {
  await page.goto("/login");
  await page.getByRole("button", { name: /Sign in with password/ }).click();
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByLabel("Password").fill(password);
  const before = await inboxSize(page.request);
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
  }
}

export async function shot(page: Page, name: string): Promise<void> {
  const project = test_info_project(page);
  await page.screenshot({ path: `test-results/screens/${name}-${project}.png`, fullPage: true });
}

function test_info_project(page: Page): string {
  return (page.viewportSize()?.width ?? 0) < 600 ? "phone" : "desktop";
}
