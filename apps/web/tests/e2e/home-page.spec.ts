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
