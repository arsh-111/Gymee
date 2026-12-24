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

test("A member checks out and sees their time; the desk sees how long they stayed", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const mobile = randomMobile();
  const link = await addPaidMember(page, "Meera Kulkarni", mobile);
  const member = await memberWithAccount(browser, link, mobile);

  // The front desk checks her in by name (ATT-4); now she can be checked out too.
  await page.getByRole("button", { name: "Check in now" }).click();
  await expect(page.getByRole("button", { name: "Check out" })).toBeVisible();

  // Proposed ATT-22: she sees she is in, then checks herself out.
  await member.reload();
  await expect(member.getByText(/In the gym since/)).toBeVisible();
  await member.getByRole("button", { name: "Check out" }).click();
  await expect(member.getByText(/You trained for \d+ min today/)).toBeVisible();
  await shot(member, "member-checked-out");

  await member.goto("/progress");
  await expect(
    member.getByText(/Time in the gym this month: .* visits checked out: 1/),
  ).toBeVisible();
  await expect(member.getByRole("list", { name: "Visits this month" })).toBeVisible();
  await shot(member, "member-progress-time");

  // The desk sees the visit's length, and nothing left to check out.
  await page.reload();
  await expect(page.getByText(/\(\d+ min\)/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Check out" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Analytics" })).toHaveCount(0);
});

test("The owner sees analytics: money, renewals, retention, visits and time", async ({ page }) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await page.getByRole("link", { name: "Analytics" }).first().click();
  await expect(page.getByRole("heading", { name: "Analytics" })).toBeVisible();
  await expect(page.getByRole("heading", { name: /^In / })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Right now" })).toBeVisible();
  for (const label of ["Collected", "Renewal rate", "Retention", "Visits", "Time in the gym"]) {
    await expect(page.getByText(label, { exact: true }).first()).toBeVisible();
  }
  await expect(page.getByRole("heading", { name: "Most time in the gym" })).toBeVisible();
  await page.getByText("Show as a table").click();
  await expect(page.getByRole("columnheader", { name: "Paid up at month end" })).toBeVisible();
  await shot(page, "owner-analytics");

  // An earlier month reloads every figure.
  const response = page.waitForResponse((r) => r.url().includes("/analytics?month="));
  const month = page.getByLabel("Month", { exact: true });
  const value = await month.inputValue();
  const [year, number] = value.split("-").map(Number);
  const earlier =
    number === 1 ? `${year - 1}-12` : `${year}-${String(number - 1).padStart(2, "0")}`;
  await month.fill(earlier);
  expect((await response).ok()).toBe(true);
});
