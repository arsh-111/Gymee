import { expect, type Page } from "@playwright/test";
import {
  inboxMark,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  waitForMessage,
  test,
} from "./helpers";

async function addMember(page: Page, name: string, mobile: string) {
  await page.getByRole("link", { name: "Add member" }).click();
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Add member" }).last().click();
  await expect(page.getByRole("heading", { name })).toBeVisible();
}

test("Staff add a member, take ₹2,500 in cash, and the member is Active with a receipt on WhatsApp", async ({
  page,
}) => {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  const mobile = randomMobile();
  await addMember(page, "Cash Payer", mobile);
  await expect(page.getByText("Pending payment").first()).toBeVisible();

  const before = await inboxMark(page.request);
  const paidAt = Date.now();
  await page.getByRole("button", { name: "Record payment" }).click();
  await expect(page.getByText("First payment for this membership.")).toBeVisible();
  await expect(page.getByLabel("Amount in rupees")).toHaveValue("2500");
  await shot(page, "record-payment");
  await page.getByRole("button", { name: "Record ₹2,500" }).click();
  await expect(page.getByText(/Payment recorded. Receipt IH-\d+/)).toBeVisible();
  await expect(page.getByText("Active", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Waiting for the first payment")).toHaveCount(0);
  await shot(page, "member-paid");

  // Part A: the member receives a receipt on WhatsApp within one minute.
  const receipt = await waitForMessage(
    page.request,
    mobile,
    (m) => m.template === "receipt",
    before,
  );
  expect(Date.now() - paidAt).toBeLessThan(60_000);
  expect(receipt.params.amount).toBe("₹2,500");
  const pdf = await page.request.get(receipt.params.link.replace(/^https?:\/\/[^/]+/, ""));
  expect(pdf.status()).toBe(200);
  expect((await pdf.body()).subarray(0, 4).toString()).toBe("%PDF");

  // The front desk sees today's collection only, and cannot void.
  await page.getByRole("link", { name: "Payments" }).click();
  await expect(page.getByRole("link", { name: "Cash Payer" }).first()).toBeVisible();
  await expect(page.getByLabel("From")).toHaveCount(0);
  await shot(page, "payments-desk");
});

test("The owner freezes a membership, voids a payment and downloads the payments sheet", async ({
  page,
}) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await addMember(page, "Owner Case", randomMobile());
  await page.getByRole("button", { name: "Record payment" }).click();
  await page.getByRole("button", { name: "Record ₹2,500" }).click();
  await expect(page.getByText(/Payment recorded/)).toBeVisible();

  await page.getByRole("button", { name: "Freeze membership" }).click();
  await page.getByLabel("Number of days").fill("10");
  await page.getByRole("button", { name: "Freeze", exact: true }).click();
  await expect(page.getByText("Membership frozen. The end date has moved.")).toBeVisible();
  await expect(page.getByText("Frozen", { exact: true }).first()).toBeVisible();

  await page.getByRole("button", { name: "Void" }).click();
  await page.getByLabel("Reason").fill("Recorded for the wrong person");
  await page.getByRole("dialog").getByRole("button", { name: "Void" }).click();
  await expect(page.getByText("Payment voided.")).toBeVisible();
  await expect(page.getByText("Voided", { exact: true })).toBeVisible();
  await expect(page.getByText("Pending payment").first()).toBeVisible();
  await shot(page, "member-voided");

  await page.getByRole("link", { name: "Payments" }).click();
  await expect(page.getByLabel("From")).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download spreadsheet" }).click();
  expect((await download).suggestedFilename()).toMatch(/^payments-.*\.xlsx$/);
  await shot(page, "payments-owner");
});
