import { expect } from "@playwright/test";
import {
  inboxMark,
  memberWithAccount,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  test,
  waitForMessage,
} from "./helpers";

test("A member pays their fee online, turns UPI AutoPay on and off, and staff see it (PAY-6, PAY-7)", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  const mobile = randomMobile();
  const before = await inboxMark(page.request);
  await page.getByRole("link", { name: "Add member" }).click();
  await page.getByLabel("Full name").fill("Online Payer");
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Add member" }).last().click();
  await expect(page.getByRole("heading", { name: "Online Payer" })).toBeVisible();
  const invite = await waitForMessage(
    page.request,
    mobile,
    (m) => m.template === "member_signup_link",
    before,
  );

  const member = await memberWithAccount(browser, invite.params.link, mobile);
  await member.goto("/fees");
  await member.getByRole("button", { name: "Pay ₹2,500 online" }).click();
  // The fake gateway's page stands in for Razorpay's.
  await expect(member.getByRole("heading", { name: /membership fee/ })).toBeVisible();
  await shot(member, "test-gateway-link");
  await member.getByRole("button", { name: "Pay ₹2,500" }).click();
  await expect(member).toHaveURL(/\/fees\?paid=1/);
  await expect(member.getByText(/shows here once your bank confirms it/)).toBeVisible();
  // Paid only once the worker has processed the gateway's signed webhook.
  await expect(async () => {
    await member.getByRole("button", { name: "Check again" }).click();
    await expect(member.getByRole("cell", { name: /Online/ })).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 30_000 });
  await shot(member, "paid-online");

  await member.getByRole("button", { name: "Turn on AutoPay" }).click();
  await expect(member.getByRole("heading", { name: /membership AutoPay/ })).toBeVisible();
  await member.getByRole("button", { name: "Approve AutoPay" }).click();
  await expect(member.getByText("Done. The gateway has sent its webhook.")).toBeVisible();
  await member.getByRole("link", { name: "Back to fees" }).click();
  // The link navigates on the client; reloading before it lands would reload this page.
  await expect(member).toHaveURL(/\/fees$/);
  await expect(async () => {
    await member.reload();
    await expect(member.getByText("AutoPay pays ₹2,500 each time your plan renews.")).toBeVisible({
      timeout: 2_000,
    });
  }).toPass({ timeout: 30_000 });
  await shot(member, "autopay-on");

  // Staff see the online payment and the AutoPay state on the member's page.
  await page.reload();
  await expect(page.getByText("UPI AutoPay on: ₹2,500 each renewal")).toBeVisible();
  await expect(page.getByRole("cell", { name: /Online/ })).toBeVisible();
  await page.getByRole("button", { name: "Send payment link" }).click();
  await expect(page.getByText("Nothing is owed right now.")).toBeVisible();

  await member.getByRole("button", { name: "Turn off AutoPay" }).click();
  await expect(member.getByRole("button", { name: "Turn on AutoPay" })).toBeVisible();
  await page.reload();
  await expect(page.getByText("UPI AutoPay on: ₹2,500 each renewal")).toHaveCount(0);
});
