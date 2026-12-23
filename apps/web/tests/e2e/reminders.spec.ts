import { expect, test } from "@playwright/test";
import { randomMobile, SEED, shot, signInWithCode, signInWithPassword } from "./helpers";

test("Front desk see the call list and note a call with a member whose plan ended", async ({
  page,
}) => {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  await page.getByRole("link", { name: "Call list" }).click();
  await expect(page.getByRole("heading", { name: "Call list" })).toBeVisible();
  // Seed: Kavita Nair's plan ended 5 days ago, past the overdue message day.
  await expect(page.getByRole("link", { name: "Kavita Nair" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Call +919800000007" })).toHaveAttribute(
    "href",
    "tel:+919800000007",
  );
  const kavita = page.locator(":scope", { hasText: "Kavita Nair" });
  await kavita.getByRole("button", { name: "Note a call" }).first().click();
  await page.getByLabel("What happened").selectOption("will_pay");
  await page.getByLabel("Note (optional)").fill("Paying on Monday");
  await page.getByRole("button", { name: "Save note" }).click();
  await expect(
    page.getByText(/Last call: Will pay, by .+ · Paying on Monday/).first(),
  ).toBeVisible();
  await shot(page, "call-list");
  // Messages are the owner's screen only.
  await expect(page.getByRole("link", { name: "Messages" })).toHaveCount(0);
});

test("The owner sees whether each message was sent, delivered or failed", async ({ page }) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  // One receipt that arrives and one the fake provider refuses (numbers ending 0000).
  for (const [name, mobile] of [
    ["Receipt Arrives", randomMobile()],
    ["Receipt Fails", `9${Math.floor(10000 + Math.random() * 89999)}0000`],
  ]) {
    await page.getByRole("link", { name: "Add member" }).click();
    await page.getByLabel("Full name").fill(name);
    await page.getByLabel("Mobile number").fill(mobile);
    await page.getByRole("button", { name: "Add member" }).last().click();
    await page.getByRole("button", { name: "Record payment" }).click();
    await page.getByRole("button", { name: "Record ₹2,500" }).click();
    await expect(page.getByText(/Payment recorded/)).toBeVisible();
  }
  await page.getByRole("link", { name: "Messages" }).click();
  await expect(page.getByRole("heading", { name: "Messages" })).toBeVisible();
  // The worker sends the receipts within seconds; reload until both are listed.
  await expect(async () => {
    await page.reload();
    const arrived = page.getByRole("row", { name: /Receipt Arrives/ }).first();
    const failed = page.getByRole("row", { name: /Receipt Fails/ }).first();
    await expect(arrived).toContainText("Delivered", { timeout: 1000 });
    await expect(failed).toContainText("Failed", { timeout: 1000 });
  }).toPass({ timeout: 30_000 });
  await shot(page, "messages-owner");
});

test("A member stops promotional messages and is told payment notices still come", async ({
  page,
}) => {
  await signInWithCode(page, "9800000004");
  await page.waitForURL(/\/home/);
  await page.getByRole("heading", { level: 1, name: /Finish your profile|Rohan/ }).waitFor();
  if (await page.getByRole("heading", { name: "Finish your profile" }).isVisible()) {
    await page.getByLabel("Birth date").fill("1995-04-12");
    await page.getByLabel("Emergency contact name").fill("Asha Mehta");
    await page.getByLabel("Emergency contact number").fill("9811111111");
    await page.getByLabel("I have read the privacy notice and agree to it").check();
    await page.getByRole("button", { name: /Save/ }).click();
  }
  const promotions = page.getByLabel(/Send me offers from the gym on WhatsApp/);
  await expect(page.getByText("You will still get payment reminders and receipts.")).toBeVisible();
  const wasChecked = await promotions.isChecked();
  // The box changes once the server has saved the choice, so click and then wait.
  await promotions.click();
  await expect(promotions).toBeChecked({ checked: !wasChecked });
  await page.reload();
  await expect(promotions).toBeChecked({ checked: !wasChecked });
  await shot(page, "member-promotions");
  await promotions.click();
  await expect(promotions).toBeChecked({ checked: wasChecked });
});
