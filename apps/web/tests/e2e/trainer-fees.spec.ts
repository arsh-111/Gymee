import { expect, type Browser } from "@playwright/test";
import {
  addPaidMember,
  inboxMark,
  randomMobile,
  SEED,
  shot,
  signInWithCode,
  signInWithPassword,
  test,
  waitForMessage,
} from "./helpers";

// Seeded: trainer Arjun Patil trains Rohan Mehta (apps/api/app/seed.py).
const TRAINER = "9800000013";
const MEMBER = "9800000004";
const MEMBER_NAME = "Rohan Mehta";

async function signedInPage(browser: Browser, mobile: string) {
  const context = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  const page = await context.newPage();
  await signInWithCode(page, mobile);
  // The app moves on from /login by itself; going elsewhere first would be undone.
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  return page;
}

test("Owner sets a trainer's pay; the trainer sets a fee, records a payment and shares a diet plan", async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000);

  // TRN-3: a fixed monthly amount, so the trainer still collects fees straight (UPI QR).
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await page.getByRole("link", { name: "Trainers" }).first().click();
  const arjun = page.getByRole("row", { name: /Arjun Patil/ });
  await arjun.getByRole("button", { name: "Pay" }).click();
  await page.getByLabel("Arrangement").selectOption("fixed");
  await page.getByLabel("Fixed monthly amount (₹)").fill("15000");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Pay arrangement for Arjun Patil saved.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Training fees this month" })).toBeVisible();
  await expect(page.getByRole("row", { name: /Arjun Patil/ }).last()).toContainText("₹15,000");
  await shot(page, "owner-trainer-pay");

  // TRN-5: the trainer's UPI ID, for the QR code members scan.
  const trainer = await signedInPage(browser, TRAINER);
  await trainer.getByRole("link", { name: "My details" }).first().click();
  await trainer.getByLabel("UPI ID").fill("arjun.patil@okaxis");
  await trainer.getByRole("button", { name: "Save" }).click();
  await expect(trainer.getByText("Saved.", { exact: true })).toBeVisible();

  // TRN-4: the trainer sets Rohan's fee and records a cash payment.
  await trainer.getByRole("link", { name: "Trainees" }).first().click();
  await trainer.getByRole("link", { name: MEMBER_NAME }).click();
  await expect(trainer.getByRole("heading", { name: "Training fee" })).toBeVisible();
  await trainer.getByLabel("Fee (₹)").fill("2500");
  await trainer.getByLabel("Paid", { exact: true }).selectOption("1");
  await trainer.getByRole("button", { name: "Save fee" }).click();
  await expect(trainer.getByText("Fee saved.")).toBeVisible();
  const before = await inboxMark(trainer.request);
  await trainer.getByRole("button", { name: "Record payment" }).click();
  const recorded = trainer.getByText(/Payment recorded\. Receipt TR-\d+/);
  await expect(recorded).toBeVisible();
  const receipt = /TR-\d+/.exec((await recorded.textContent()) ?? "")![0];
  // The receipt goes to the member on WhatsApp.
  await waitForMessage(
    trainer.request,
    MEMBER,
    (m) => m.template === "trainer_fee_receipt" && m.params.number === receipt,
    before,
  );
  await expect(trainer.getByRole("img", { name: "UPI payment QR code" })).toBeVisible();
  await shot(trainer, "trainer-fee");

  // A mistake is cancelled, never deleted: it stays in the list, struck through.
  trainer.once("dialog", (dialog) => void dialog.accept("Entered twice"));
  await trainer
    .getByRole("listitem")
    .filter({ hasText: receipt })
    .getByRole("button", { name: "Cancel payment" })
    .click();
  await expect(
    trainer
      .getByRole("listitem")
      .filter({ hasText: receipt })
      .getByText(/cancelled: Entered twice/),
  ).toBeVisible();

  // APP-6: a diet plan, meal by meal.
  await trainer.getByLabel("Breakfast").fill("Poha and two boiled eggs");
  await trainer.getByLabel("Dinner").fill("Dal, rice and salad");
  await trainer.getByRole("button", { name: "Send diet plan" }).click();
  await expect(trainer.getByText(`Diet plan sent to ${MEMBER_NAME}.`)).toBeVisible();

  // The member sees the training fee apart from the gym fee, and the diet plan.
  const member = await signedInPage(browser, MEMBER);
  await member.goto("/fees");
  await expect(member.getByRole("heading", { name: "Training with Arjun Patil" })).toBeVisible();
  await expect(member.getByText(/separate from your gym fee/)).toBeVisible();
  await shot(member, "member-training-fee");
  await member.goto("/plan");
  await expect(member.getByRole("heading", { name: "Diet", exact: true })).toBeVisible();
  await expect(member.getByText("Poha and two boiled eggs")).toBeVisible();
  await member.getByLabel("Food preference").selectOption("eggetarian");
  await member.getByRole("button", { name: "Save", exact: true }).click();
  await expect(member.getByText("Saved.", { exact: true })).toBeVisible();
  await shot(member, "member-diet");
});

test("Front desk links an RFID card to a member, and a card in use is refused", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const run = Date.now().toString(36);
  const card = Date.now().toString(16).toUpperCase().padStart(12, "0");
  await addPaidMember(page, `Isha Joshi ${run}`, randomMobile());

  // ATT-7: the reader types the number into the box.
  await page.getByLabel("Card number").fill(card.toLowerCase());
  await page.getByRole("button", { name: "Link card" }).click();
  await expect(page.getByText("Card linked.", { exact: true })).toBeVisible();
  await expect(page.getByText(/Card linked .+\./)).toBeVisible();
  await shot(page, "staff-rfid-card");

  // The same card cannot open the gym for two people.
  const other = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  const desk = await other.newPage();
  await addPaidMember(desk, `Om Joshi ${run}`, randomMobile());
  await desk.getByLabel("Card number").fill(card);
  await desk.getByRole("button", { name: "Link card" }).click();
  await expect(desk.getByText("That card is already linked to another member.")).toBeVisible();

  // Unlinking frees it.
  page.once("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: "Unlink card" }).click();
  await expect(page.getByText("No RFID card linked.")).toBeVisible();
});
