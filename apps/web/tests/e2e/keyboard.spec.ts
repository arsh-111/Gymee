import { expect, type Locator, type Page } from "@playwright/test";
import { randomMobile, SEED, signInWithPassword, test } from "./helpers";

// B13: the main tasks work with the keyboard alone. Each step moves focus with Tab only,
// which proves the control can be reached and is in a sensible order, then types or
// presses Enter.

async function tabTo(page: Page, target: Locator, limit = 60): Promise<void> {
  for (let presses = 0; presses < limit; presses++) {
    if (await target.evaluate((element) => element === document.activeElement)) return;
    await page.keyboard.press("Tab");
  }
  throw new Error(`Tab never reached ${target.toString()}`);
}

test("The front desk adds a member and takes ₹2,500 in cash with the keyboard alone", async ({
  page,
}) => {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  await page.goto("/staff");
  await tabTo(page, page.getByRole("link", { name: "Add member" }));
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Full name")).toBeVisible();

  await tabTo(page, page.getByLabel("Full name"));
  await page.keyboard.type("Keyboard Payer");
  await tabTo(page, page.getByLabel("Mobile number"));
  await page.keyboard.type(randomMobile());
  await tabTo(page, page.getByRole("button", { name: "Add member" }).last());
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Keyboard Payer" })).toBeVisible();

  await tabTo(page, page.getByRole("button", { name: "Record payment" }));
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Amount in rupees")).toHaveValue("2500");
  await tabTo(page, page.getByRole("button", { name: "Record ₹2,500" }));
  await page.keyboard.press("Enter");
  await expect(page.getByText(/Payment recorded. Receipt IH-\d+/)).toBeVisible();
  await expect(page.getByText("Active", { exact: true }).first()).toBeVisible();
});

test("The front desk checks a member in by name with the keyboard alone", async ({ page }) => {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  await page.goto("/staff");
  await tabTo(page, page.getByRole("link", { name: "Check in", exact: true }));
  await page.keyboard.press("Enter");
  const search = page.getByRole("searchbox", { name: "Member name or mobile number" });
  await expect(search).toBeFocused();
  await page.keyboard.type("Rohan Mehta");
  await page.keyboard.press("Enter");
  await tabTo(page, page.getByRole("button", { name: "Check in Rohan Mehta" }).first());
  await page.keyboard.press("Enter");
  await expect(page.getByText(/Rohan Mehta (is|was already) checked in/)).toBeVisible();
});
