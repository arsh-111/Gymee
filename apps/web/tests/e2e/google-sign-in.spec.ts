import { expect, test, type Page } from "@playwright/test";
import { clearRequestLimits, inboxMark, latestCode, randomMobile, shot } from "./helpers";

/** AUTH-7 through the pretend Google at /dev/google (GOOGLE_SIGN_IN_PROVIDER=fake). */
async function continueWithGoogle(page: Page, email: string, name: string): Promise<void> {
  await page.goto("/login");
  await page.getByRole("link", { name: "Continue with Google" }).click();
  await page.waitForURL(/\/dev\/google/);
  await page.getByLabel("Google email").fill(email);
  await page.getByLabel("Name on the Google account").fill(name);
  await page.getByRole("button", { name: "Continue as this Google account" }).click();
}

test("a new person continues with Google, confirms a number once, then Google alone signs them in", async ({
  page,
  browser,
}) => {
  test.setTimeout(150_000); // two codes on WhatsApp and a second browser
  const email = `e2e-${Date.now()}@example.com`;
  const mobile = randomMobile();
  await page.goto("/login");
  await shot(page, "google-login");

  await continueWithGoogle(page, email, "Meera Google");
  await page.waitForURL(/\/login\?google=confirm/);
  await expect(page.getByRole("status")).toContainText(email);
  await expect(page.getByRole("link", { name: "Continue with Google" })).toHaveCount(0);
  await shot(page, "google-confirm-number");

  // A new number: the sign-in screen offers a free account, with Google's name filled in.
  clearRequestLimits();
  await page.getByLabel("Mobile number").fill(mobile);
  let before = await inboxMark(page.request);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Code").fill(await latestCode(page.request, mobile, before));
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("link", { name: "Create a free account", exact: true }).click();
  await expect(page.getByLabel("Name")).toHaveValue("Meera Google");
  await page.getByLabel("Birth date").fill("1996-03-09");
  await page.getByLabel(/I agree/).check();
  before = await inboxMark(page.request);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Code").fill(await latestCode(page.request, mobile, before));
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/signup"));

  const later = await (await browser.newContext({ viewport: page.viewportSize() })).newPage();
  await continueWithGoogle(later, email, "Meera Google");
  await later.waitForURL(
    (url) => !url.pathname.startsWith("/login") && !url.pathname.startsWith("/dev"),
  );
  const me = await (await later.request.get("/api/v1/me")).json();
  expect(me.mobile).toContain(mobile);
  expect(me.has_google).toBe(true);

  await later.goto("/account");
  await later.getByRole("button", { name: "Stop signing in with Google" }).click();
  await expect(later.getByRole("heading", { name: "Google sign-in" })).toHaveCount(0);
  await later.context().close();
});

test("cancelling at Google comes back to the sign-in screen", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("link", { name: "Continue with Google" }).click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await page.waitForURL(/\/login\?google=cancelled/);
  await expect(page.getByText("Google sign-in was cancelled.")).toBeVisible();
});
