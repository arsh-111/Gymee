import { expect } from "@playwright/test";
import { shot, test } from "./helpers";

test("The public home page shows the app and leads to sign-up and sign-in", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { level: 1, name: "Small steps. Stronger every day." }),
  ).toBeVisible();
  await expect(page.getByText(/general fitness guidance, not medical advice/)).toBeVisible();
  await expect(page.getByText(/^3D anatomy: Z-Anatomy \(CC BY-SA 4\.0\)/)).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, "the page is wider than the screen").toBeLessThanOrEqual(0);
  await shot(page, "home-page");

  await page.getByRole("link", { name: "Privacy notice" }).click();
  await expect(page).toHaveURL(/\/privacy$/);
  await page.goto("/");
  await page.getByRole("link", { name: "Get started free" }).click();
  await expect(page).toHaveURL(/\/signup$/);
  await page.goto("/");
  await page.getByRole("banner").getByRole("link", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/login$/);
});

test("The privacy notice shows every part, and its contents list leads to them", async ({
  page,
}) => {
  await page.goto("/signup");
  await page.getByRole("link", { name: "Read the privacy notice" }).click();
  await expect(page).toHaveTitle(/^Privacy notice and policy/); // Google Play looks for it.
  await expect(page.getByRole("heading", { level: 1, name: "Privacy notice" })).toBeVisible();
  // A sentence missing from the translation file would show its key.
  await expect(page.getByText(/privacy\.\w+/)).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 2 })).toHaveCount(16);

  // Folded on a phone, always open beside the text on a wide screen.
  const folded = page.getByText("On this page").and(page.locator("summary"));
  if (await folded.isVisible()) await folded.click();
  await page.getByRole("link", { name: "Contact and complaints" }).click();
  await expect(page.getByRole("heading", { name: "15. Contact and complaints" })).toBeInViewport();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, "the page is wider than the screen").toBeLessThanOrEqual(0);
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, "privacy-notice");
  // One step back leaves the notice, whichever parts were opened.
  await page.goBack();
  await expect(page).toHaveURL(/\/signup$/);
});

test("The privacy notice prints as a document, without the page's header and footer", async ({
  page,
}) => {
  await page.goto("/privacy");
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("heading", { level: 1, name: "Privacy notice" })).toBeVisible();
  await expect(
    page.getByText("The officer's name, postal address and email address"),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "Get started" })).toBeHidden();
  await expect(page.getByRole("link", { name: "Create an account" })).toBeHidden();
});

test("Each feature tab changes the phone, by click and by arrow key", async ({ page }) => {
  await page.goto("/");
  const panel = page.getByRole("tabpanel");
  await expect(page.getByRole("tab", { name: "Workouts" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(panel).toContainText("Barbell back squat");

  await page.getByRole("tab", { name: "Gym check-in" }).click();
  await expect(panel).toContainText("You're checked in.");
  await expect(panel).not.toContainText("Barbell back squat");

  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Memberships" })).toBeFocused();
  await expect(panel).toContainText("Days left");
});

test("A gym owner finds out how to start", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Set up your gym" }).click();
  await expect(page).toHaveURL(/\/for-gyms$/);
  await expect(page.getByRole("heading", { name: "How your gym starts" })).toBeVisible();
  await shot(page, "for-gyms");
});
