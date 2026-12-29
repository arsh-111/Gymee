import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import { expectEqualWeight, shot, signInWithCode, test } from "./helpers";

// A first visit: this browser has not answered yet. For every other test the configuration
// has already accepted.
test.use({ storageState: { cookies: [], origins: [] } });

const question = (page: Page) => page.getByRole("region", { name: "Cookies on this device" });

/** What the browser keeps beyond the needed cookies: the offline worker and its copies. */
function optionalCopies(page: Page): Promise<string[]> {
  return page.evaluate(async () => [
    ...(await navigator.serviceWorker.getRegistrations()).map((worker) => worker.scope),
    ...(await caches.keys()),
  ]);
}

test("A first visit asks about cookies with two equal answers, and a no is remembered", async ({
  page,
}) => {
  await page.goto("/");
  await expect(question(page)).toBeVisible();
  const accept = page.getByRole("button", { name: "Accept cookies" });
  const reject = page.getByRole("button", { name: "Reject cookies" });
  await expectEqualWeight(accept, reject);
  const { violations } = await new AxeBuilder({ page })
    .include("[data-cookie-question]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations).toEqual([]);
  await page.screenshot({ path: `test-results/screens/cookies-${test.info().project.name}.png` });

  // It does not stand in the way: the page works without an answer.
  await page.getByRole("banner").getByRole("link", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(question(page)).toBeVisible();
  await page.goto("/entrance");
  await expect(page.locator("h1").first()).toBeVisible();
  await expect(question(page), "no visitor answers for the gym's own device").toHaveCount(0);

  await page.goto("/");
  await reject.click();
  await expect(question(page)).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("button", { name: "Cookie settings" })).toBeVisible();
  await expect(question(page)).toHaveCount(0);
});

test("With all storage blocked in the browser the public pages open, and nothing is asked", async ({
  page,
}) => {
  // What Chrome does for someone who blocks every cookie.
  await page.addInitScript(() => {
    for (const place of ["localStorage", "sessionStorage"])
      Object.defineProperty(window, place, {
        get() {
          throw new DOMException("Access is denied for this document.", "SecurityError");
        },
      });
  });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  for (const path of ["/", "/privacy", "/signup", "/parent"]) {
    await page.goto(path);
    await expect(page.locator("h1").first()).toBeVisible();
    await page.getByRole("button", { name: "Cookie settings" }).last().click();
    const settings = page.getByRole("dialog", { name: "Cookies on this device" });
    await expect(settings.getByText("You rejected cookies on this device.")).toBeVisible();
    await expect(question(page)).toHaveCount(0);
  }
  expect(errors).toEqual([]);
});

test("Nothing is kept for offline use until a member accepts, and a later no removes it", async ({
  page,
}) => {
  await signInWithCode(page, "9800000004");
  await page.waitForURL(/\/home/);
  // The question sits above the phone's menu, never over it.
  await expect(question(page)).toBeVisible();
  await page.screenshot({
    path: `test-results/screens/cookies-member-${test.info().project.name}.png`,
  });
  await page.getByRole("link", { name: "Progress" }).filter({ visible: true }).first().click();
  await page.waitForURL(/\/progress/);
  expect(await optionalCopies(page)).toEqual([]);

  await page.getByRole("button", { name: "Accept cookies" }).click();
  await expect(question(page)).toHaveCount(0);
  await expect.poll(async () => (await optionalCopies(page)).length).toBeGreaterThan(0);
  await page.goto("/plan");
  await expect.poll(async () => optionalCopies(page)).toContain("gymee-personal-v1");

  await page.getByRole("button", { name: "Cookie settings" }).click();
  await expect(page.getByText("You accepted cookies on this device.")).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Reject cookies" }).click();
  await expect.poll(async () => optionalCopies(page).catch(() => ["reloading"])).toEqual([]);
  await page.goto("/progress");
  await expect(page.locator("h1").first()).toBeVisible();
  expect(await optionalCopies(page)).toEqual([]);
  await page.getByRole("button", { name: "Cookie settings" }).click();
  await expect(page.getByText("You rejected cookies on this device.")).toBeVisible();
  await shot(page, "cookie-settings");
});
