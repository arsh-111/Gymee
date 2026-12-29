import { expect } from "@playwright/test";
import {
  addPaidMember,
  memberWithAccount,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  test,
} from "./helpers";

test("The owner sees the day's figures, who to call, productivity and busy times", async ({
  page,
}) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  const figures = page.getByRole("region", { name: "Today's figures" });
  // DSH-1
  for (const label of [
    "Active members",
    "Collected this month",
    "Due in 7 days",
    "Overdue",
    "Visits today",
  ]) {
    await expect(figures.getByText(label, { exact: true })).toBeVisible();
  }
  // DSH-2, DSH-5
  await expect(page.getByRole("heading", { name: /No visit in \d+ days/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Productivity rate" })).toBeVisible();
  const planLength = page.getByLabel("Plan length");
  await expect(planLength).toBeVisible();
  const lengths = await planLength.locator("option").count();
  if (lengths > 1) {
    const response = page.waitForResponse((r) => r.url().includes("/dashboard?plan_months="));
    await planLength.selectOption({ index: 1 });
    expect((await response).ok()).toBe(true);
  }
  // DSH-3, with a table for anyone who cannot read the colours.
  await expect(page.getByRole("heading", { name: "Busy times" })).toBeVisible();
  await shot(page, "owner-dashboard");
});

test("The front desk sees the figures without the gym's revenue", async ({ page }) => {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  const figures = page.getByRole("region", { name: "Today's figures" });
  await expect(figures.getByText("Collected today", { exact: true })).toBeVisible();
  await expect(figures.getByText("Collected this month")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Productivity rate" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Busy times" })).toHaveCount(0);
  await shot(page, "front-desk-dashboard");
});

test("A member sees their plan, fees with receipts and progress", async ({ page, browser }) => {
  test.setTimeout(120_000);
  const mobile = randomMobile();
  const link = await addPaidMember(page, "Kiran Desai", mobile);
  const member = await memberWithAccount(browser, link, mobile);

  // APP-2 on home: plan and days left.
  await expect(member.getByRole("link", { name: "See fees and receipts" })).toBeVisible();
  await expect(member.getByText(/Days left: \d+|starts on your first visit/)).toBeVisible();
  // B1: the week comes before the QR code.
  await expect(
    member.locator("main h2").filter({ hasText: /^(This week|My QR code)$/ }),
  ).toHaveText(["This week", "My QR code"]);
  await shot(member, "member-home");

  await member.getByRole("link", { name: "See fees and receipts" }).click();
  await expect(member.getByRole("heading", { name: "Fees", exact: true })).toBeVisible();
  await expect(member.getByRole("cell", { name: /₹2,500/ })).toBeVisible();
  const receipt = member.getByRole("row").nth(1).getByRole("button");
  const tab = member.context().waitForEvent("page");
  await receipt.click();
  expect(await tab).toBeTruthy();
  await shot(member, "member-fees");

  // APP-1, APP-3
  await member.goto("/progress");
  await expect(member.getByText("Visits this month")).toBeVisible();
  await expect(member.getByText("Visits per week")).toBeVisible();
  await expect(member.getByText("Streak")).toBeVisible();
  await expect(member.getByRole("list", { name: "Days visited this month" })).toBeVisible();
  await shot(member, "member-progress");
});
