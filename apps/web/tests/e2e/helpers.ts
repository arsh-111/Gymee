import { execSync } from "node:child_process";
import {
  expect,
  test as base,
  type APIRequestContext,
  type Browser,
  type BrowserContext,
  type Locator,
  type Page,
} from "@playwright/test";

/** The test every spec uses. A page that breaks the content security policy fails its
 * test: the browser blocks the camera, 3D view or picture with nothing else to show
 * for it (NFR-6). Contexts a test opens itself are watched too. */
export const test = base.extend<{ policyGuard: void }>({
  policyGuard: [
    async ({ browser, context }, use) => {
      const violations: string[] = [];
      const watch = (watched: BrowserContext): void => {
        watched.on("console", (message) => {
          if (message.type() === "error" && message.text().includes("Content Security Policy")) {
            violations.push(`${message.location().url}: ${message.text()}`);
          }
        });
      };
      watch(context);
      const opened: BrowserContext[] = [];
      const openContext = browser.newContext.bind(browser);
      browser.newContext = async (...options) => {
        const another = await openContext(...options);
        watch(another);
        opened.push(another);
        return another;
      };
      await use();
      browser.newContext = openContext;
      // Left open, these pages slow every later test, until some run out of time.
      await Promise.all(opened.map((other) => other.close()));
      expect(violations, "pages broke the content security policy").toEqual([]);
    },
    { auto: true },
  ],
});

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
  // Wait for the answer, so the session cookie is set before the caller moves on;
  // the answer may also be a refusal, which some tests expect.
  const answered = page.waitForResponse((r) => r.url().includes("/api/v1/auth/otp/verify"));
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await answered;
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

/** A picture of the whole page, to compare with the mockup. Chrome refuses very tall ones, and
 * lists such as payments grow with every run of the tests, so a long page is cut off. */
export async function shot(page: Page, name: string): Promise<void> {
  const project = test_info_project(page);
  await page.screenshot({
    path: `test-results/screens/${name}-${project}.png`,
    fullPage: true,
    clip: { x: 0, y: 0, width: 4000, height: 6000 },
  });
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

/** Front desk adds and pays for a new member; returns the member's sign-up link. */
export async function addPaidMember(page: Page, name: string, mobile: string): Promise<string> {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  const before = await inboxMark(page.request);
  await page.getByRole("link", { name: "Add member" }).click();
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Add member" }).last().click();
  await expect(page.getByRole("heading", { name })).toBeVisible();
  await page.getByRole("button", { name: "Record payment" }).click();
  await page.getByRole("button", { name: "Record ₹2,500" }).click();
  await expect(page.getByText(/Payment recorded/)).toBeVisible();
  const invite = await waitForMessage(
    page.request,
    mobile,
    (m) => m.template === "member_signup_link",
    before,
  );
  return invite.params.link;
}

/** The member accepts their sign-up link in their own browser and fills in their profile.
 * With `geolocation`, their phone reports that place and allows location. */
export async function memberWithAccount(
  browser: Browser,
  link: string,
  mobile: string,
  geolocation?: { latitude: number; longitude: number; accuracy: number },
): Promise<Page> {
  const context = await browser.newContext({
    ...(geolocation ? { geolocation, permissions: ["geolocation"] } : {}),
    viewport: test.info().project.use.viewport ?? undefined,
  });
  const member = await context.newPage();
  await acceptInvitation(member, link, mobile);
  await member.getByLabel("Birth date").fill("1996-03-09");
  await member.getByLabel("Emergency contact name").fill("Lata Kale");
  await member.getByLabel("Emergency contact number").fill("9822334455");
  await member.getByLabel(/I have read the privacy notice/).check();
  await member.getByRole("button", { name: "Save my profile" }).click();
  return member;
}

/** A new person signs up in their own browser (USR-9) and lands on the five questions. */
export async function signUp(
  browser: Browser,
  name: string,
  mobile: string,
  next = "",
): Promise<Page> {
  const context = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  const person = await context.newPage();
  clearRequestLimits();
  await person.goto(`/signup${next ? `?next=${encodeURIComponent(next)}` : ""}`);
  await person.getByLabel("Name").fill(name);
  await person.getByLabel("Mobile number").fill(mobile);
  await person.getByLabel("Birth date").fill("1995-07-14");
  await person.getByLabel(/I agree/).check();
  const before = await inboxMark(person.request);
  await person.getByRole("button", { name: "Send code" }).click();
  await person.getByLabel("Code").fill(await latestCode(person.request, mobile, before));
  await person.getByRole("button", { name: "Create account" }).click();
  return person;
}

export async function answerFiveQuestions(person: Page): Promise<void> {
  await expect(person.getByRole("heading", { name: "Five quick questions" })).toBeVisible();
  await person.getByLabel("Build muscle").check();
  await person.getByRole("button", { name: "Next" }).click();
  await person.getByLabel("I am new").check();
  await person.getByRole("button", { name: "Next" }).click();
  await person.getByLabel("3 days").check();
  await person.getByRole("button", { name: "Next" }).click();
  await person.getByLabel("A full gym").check();
  await person.getByRole("button", { name: "Next" }).click();
  // Without the health consent only "Prefer not to say" can be chosen (B11).
  await expect(person.getByLabel("Knee problem")).toBeDisabled();
  await person.getByLabel(/I agree to keep my health answers/).check();
  await person.getByLabel("None of these").check();
  await shot(person, "five-questions");
  await person.getByRole("button", { name: "Save my answers" }).click();
  await person.waitForURL("**/home");
}

/** Two answers to one question look the same: neither is pushed (India's dark-pattern
 * guidelines, California's CCPA rules). */
export async function expectEqualWeight(yes: Locator, no: Locator): Promise<void> {
  const look = (button: Locator) =>
    button.evaluate((element) => {
      const { width, height } = element.getBoundingClientRect();
      const { color, backgroundColor, borderColor, fontSize, fontWeight } =
        getComputedStyle(element);
      const size = [Math.round(width), Math.round(height)];
      return { size, color, backgroundColor, borderColor, fontSize, fontWeight };
    });
  await expect(yes).toBeVisible();
  expect(await look(no)).toEqual(await look(yes));
}

/** Opens a staff screen from the menu. Phones keep the less used ones behind "More". */
export async function openFromMenu(page: Page, name: string): Promise<void> {
  const menu = page.getByRole("navigation").filter({ visible: true });
  await expect(menu.first()).toBeVisible();
  const link = page.getByRole("link", { name, exact: true }).filter({ visible: true }).first();
  if (!(await link.isVisible())) await page.getByRole("button", { name: "More" }).click();
  await link.click();
}
