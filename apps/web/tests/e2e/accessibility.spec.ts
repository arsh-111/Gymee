import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import { SEED, signInWithCode, signInWithPassword, test } from "./helpers";

/** Signs in with a code and waits for the app's own move away from sign-in, which would
 * otherwise cut short the next page the test opens. */
async function signIn(page: Page, mobile: string): Promise<void> {
  await signInWithCode(page, mobile);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

// B13: an automatic check on every route, as the role that uses it, against WCAG 2.1 A
// and AA. Each test collects every problem first, so one run lists them all.

const MEMBER = "9800000004";
const REVIEWER = "9800000011";
const TRAINER = "9800000013";
const EXERCISE = "goblet-squat";

async function settle(page: Page): Promise<void> {
  await expect(page.locator("h1").first()).toBeVisible();
  await expect(page.getByText("Loading…", { exact: true })).toHaveCount(0);
}

async function problemsOn(page: Page, label: string): Promise<string[]> {
  await settle(page);
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  return results.violations.map(
    (v) =>
      `${label}: ${v.id} on ${v.nodes.length} element(s), first ${v.nodes[0]?.target.join(" ")}: ${v.help}`,
  );
}

async function check(page: Page, paths: string[]): Promise<string[]> {
  const problems: string[] = [];
  for (const path of paths) {
    await page.goto(path);
    // A lost session would send every page to sign-in and check that page instead.
    await expect(page).toHaveURL((url) => url.pathname === path.split("?")[0]);
    problems.push(...(await problemsOn(page, path)));
  }
  return problems;
}

test("Pages anyone can open meet WCAG 2.1 AA", async ({ page }) => {
  test.slow(); // nine pages, each checked in a fresh tab
  const problems = await check(page, [
    "/",
    "/for-gyms",
    "/login",
    "/signup",
    "/forgot-password",
    "/privacy",
    "/parent",
    "/invite/not-a-real-invitation",
    "/entrance",
  ]);
  expect(problems).toEqual([]);
});

test("The owner's pages meet WCAG 2.1 AA", async ({ page }) => {
  test.slow(); // fifteen pages
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  const problems = await check(page, [
    "/staff",
    "/staff/analytics",
    "/staff/call-list",
    "/staff/members",
    "/staff/members/new",
    "/staff/members/import",
    "/staff/messages",
    "/staff/payments",
    "/staff/plans",
    "/staff/requests",
    "/staff/settings",
    "/staff/settings/devices",
    "/staff/settings/staff",
    "/staff/trainers",
  ]);
  // Earlier runs leave many members, so find this one by searching.
  await page.goto("/staff/members");
  await page.getByRole("searchbox", { name: "Search members" }).fill("Rohan Mehta");
  await page.getByRole("link", { name: "Rohan Mehta" }).first().click();
  problems.push(...(await problemsOn(page, "/staff/members/view")));
  expect(problems).toEqual([]);
});

test("A member's pages meet WCAG 2.1 AA", async ({ page }) => {
  test.slow(); // eleven pages
  await signIn(page, MEMBER);
  const problems = await check(page, [
    "/home",
    "/plan",
    "/plan/edit",
    "/workout",
    "/progress",
    "/fees",
    "/account",
    "/exercises",
    `/exercises/view?slug=${EXERCISE}`,
    "/join",
    "/start",
  ]);
  expect(problems).toEqual([]);
});

test("A trainer's pages meet WCAG 2.1 AA", async ({ page }) => {
  await signIn(page, TRAINER);
  const problems = await check(page, ["/trainer", "/trainer/profile", "/trainer/templates"]);
  await page.goto("/trainer");
  await page
    .getByRole("link", { name: /Rohan Mehta/ })
    .first()
    .click();
  problems.push(...(await problemsOn(page, "/trainer/trainees/view")));
  expect(problems).toEqual([]);
});

test("The platform administrator's and the reviewer's pages meet WCAG 2.1 AA", async ({
  page,
  browser,
}) => {
  // Two sign-ins and seven pages: about 40 s, so 60 s fails when the machine is busy.
  test.setTimeout(120_000);
  await signIn(page, SEED.admin);
  const problems = await check(page, [
    "/platform",
    "/platform/exercises",
    `/platform/exercises/view?slug=${EXERCISE}`,
  ]);
  const reviewer = await (await browser.newContext()).newPage();
  await signIn(reviewer, REVIEWER);
  problems.push(...(await check(reviewer, ["/review"])));
  expect(problems).toEqual([]);
});
