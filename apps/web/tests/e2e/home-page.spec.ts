import { expect } from "@playwright/test";
import { shot, test } from "./helpers";

test("The public home page explains the app and leads to sign-up and sign-in", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { level: 1, name: "Your gym's ledger, on every phone" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "How it works" })).toBeVisible();
  await expect(page.getByText(/general fitness guidance, not medical advice/)).toBeVisible();
  await expect(page.getByText(/Z-Anatomy \(CC BY-SA 4\.0\)/)).toBeVisible();
  await shot(page, "home-page");

  await page.getByRole("link", { name: "Privacy notice" }).click();
  await expect(page).toHaveURL(/\/privacy$/);
  await page.goBack();

  await page.getByRole("main").getByRole("link", { name: "Create a free account" }).first().click();
  await expect(page).toHaveURL(/\/signup$/);
  await page.goto("/");
  await page.getByRole("main").getByRole("link", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/login$/);
});
