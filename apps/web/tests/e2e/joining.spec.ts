import { expect, type Page } from "@playwright/test";
import {
  answerFiveQuestions,
  inboxMark,
  latestCode,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  signUp,
  test,
  openFromMenu,
} from "./helpers";

async function ownerJoinCode(page: Page): Promise<string> {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await openFromMenu(page, "Requests");
  const code = page.locator("strong").filter({ hasText: /^[A-Z0-9]{6}$/ });
  await expect(code).toBeVisible();
  return (await code.textContent()) ?? "";
}

test("A person joins by code and sees nothing of the gym until the owner approves", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const code = await ownerJoinCode(page);
  const mobile = randomMobile();
  const name = `Joiner ${mobile.slice(-4)}`;
  const person = await signUp(browser, name, mobile);
  await answerFiveQuestions(person);

  // USR-9: no gym yet, so home offers the code.
  await expect(person.getByRole("heading", { name: "Joined a gym?" })).toBeVisible();
  await person.getByRole("link", { name: "Enter gym code" }).click();
  await person.getByLabel("Gym code").fill(code.toLowerCase());
  await person.getByRole("button", { name: "Find my gym" }).click();
  // USR-3: the person confirms the gym's name and city before anything is sent.
  await expect(person.getByRole("heading", { name: "Is this your gym?" })).toBeVisible();
  await person.getByRole("button", { name: "Send request" }).click();
  await expect(person.getByText(/Waiting for the gym to approve/).first()).toBeVisible();
  await shot(person, "join-request-sent");

  // USR-7: nothing of the gym shows before approval.
  await person.goto("/fees");
  await expect(person.getByRole("heading", { name: "This page is for gym members" })).toBeVisible();

  // USR-4: the owner picks the plan and approves.
  await page.reload();
  const card = page.getByRole("listitem").filter({ hasText: name });
  await expect(card).toBeVisible();
  await shot(page, "join-requests");
  await card.getByRole("button", { name: "Approve" }).click();
  await expect(card).toHaveCount(0);

  // Now a member: the gym asks for the rest of the profile, birth date already known.
  await person.goto("/home");
  await expect(person.getByLabel("Birth date")).toHaveValue("1995-07-14");
  await person.getByLabel("Emergency contact name").fill("Asha Patil");
  await person.getByLabel("Emergency contact number").fill("9822001100");
  await person.getByLabel(/I have read the privacy notice/).check();
  await person.getByRole("button", { name: "Save my profile" }).click();
  await expect(person.getByRole("link", { name: "See fees and receipts" })).toBeVisible();

  // USR-8: leaving ends gym features at once; the account stays.
  await person.getByRole("link", { name: "Account" }).first().click();
  person.once("dialog", (dialog) => void dialog.accept());
  await person.getByRole("button", { name: "Leave gym" }).click();
  await person.waitForURL("**/home");
  await expect(person.getByRole("heading", { name: "Joined a gym?" })).toBeVisible();
});

test("The gym's link brings a new person back to joining after sign-up", async ({
  page,
  browser,
}) => {
  test.setTimeout(90_000);
  const code = await ownerJoinCode(page);
  const mobile = randomMobile();
  const person = await signUp(browser, `Linker ${mobile.slice(-4)}`, mobile, `/join?code=${code}`);
  await person.waitForURL(/\/join\?code=/);
  await expect(person.getByLabel("Gym code")).toHaveValue(code);
  await person.getByRole("button", { name: "Find my gym" }).click();
  await person.getByRole("button", { name: "Send request" }).click();
  await expect(person.getByText(/Waiting for the gym to approve/).first()).toBeVisible();
  // The owner sees it came by link.
  await page.reload();
  await expect(page.getByText("Used the gym link or poster").first()).toBeVisible();
});

test("A person downloads their data and reads the privacy notice", async ({ browser }) => {
  const mobile = randomMobile();
  const person = await signUp(browser, `Private ${mobile.slice(-4)}`, mobile);
  await answerFiveQuestions(person);
  await person.goto("/account");
  await shot(person, "account");
  const download = person.waitForEvent("download");
  await person.getByRole("button", { name: "Download my data" }).click();
  expect((await download).suggestedFilename()).toBe("my-gym-app-data.json");
  await person.getByRole("link", { name: "Privacy notice" }).click();
  await expect(person.getByText(/Draft: a lawyer has not checked/)).toBeVisible();
});

test("Deleting an account leaves no copy of the person's training on the device", async ({
  browser,
}) => {
  const mobile = randomMobile();
  const person = await signUp(browser, `Leaving ${mobile.slice(-4)}`, mobile);
  await answerFiveQuestions(person);
  // EXL-7: the plan is kept for when there is no internet.
  const hasCopies = () => person.evaluate(() => caches.has("gymee-personal-v1"));
  await expect(async () => {
    await person.goto("/plan");
    await expect(person.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await hasCopies()).toBe(true);
  }).toPass({ timeout: 20_000 });
  await person.goto("/account");
  person.on("dialog", (dialog) => void dialog.accept());
  const before = await inboxMark(person.request);
  await person.getByRole("button", { name: "Delete account" }).click();
  await person.getByLabel("Code").fill(await latestCode(person.request, mobile, before));
  await person.getByRole("button", { name: "Delete my account" }).click();
  await person.waitForURL("**/login");
  expect(await hasCopies()).toBe(false);
});
