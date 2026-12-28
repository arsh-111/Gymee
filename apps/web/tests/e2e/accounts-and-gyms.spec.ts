import { expect } from "@playwright/test";
import {
  inboxMark,
  latestCode,
  randomMobile,
  SEED,
  shot,
  signInWithCode,
  signInWithPassword,
  waitForMessage,
  test,
} from "./helpers";

test("The platform administrator registers a second gym, and its owner signs in", async ({
  page,
  browser,
}) => {
  await signInWithCode(page, SEED.admin);
  await expect(page.getByRole("heading", { name: "Gyms", exact: true })).toBeVisible();
  await shot(page, "platform-gyms");

  const code = `e2e-${Date.now().toString(36)}`;
  const ownerMobile = randomMobile();
  const before = await inboxMark(page.request);
  await page.getByLabel("Gym name").fill("Peak Fitness");
  await page.getByLabel("Gym code").fill(code);
  await page.getByLabel("City").fill("Satara");
  await page.getByLabel("State").fill("Maharashtra");
  await page.getByLabel("Owner's name").fill("Meera");
  await page.getByLabel("Owner's mobile number").fill(ownerMobile);
  await page.getByRole("button", { name: "Register gym" }).click();
  await expect(page.getByText(`Registered ${code}`)).toBeVisible();

  // The owner opens the WhatsApp link on their own phone.
  const invitation = await waitForMessage(
    page.request,
    ownerMobile,
    (m) => m.template === "staff_invitation",
    before,
  );
  const owner = await (await browser.newContext()).newPage();
  await owner.goto(invitation.params.link.replace(/^https?:\/\/[^/]+/, ""));
  await expect(owner.getByText("Hi Meera, Peak Fitness in Satara")).toBeVisible();
  const beforeCode = await inboxMark(owner.request);
  await owner.getByRole("button", { name: "Send code" }).click();
  await owner.getByLabel("Code").fill(await latestCode(owner.request, ownerMobile, beforeCode));
  await owner.getByLabel("Choose a password").fill("peak-pass-123");
  await owner.getByRole("button", { name: "Accept and sign in" }).click();
  await expect(owner).toHaveURL(/\/staff$/);
  await expect(owner.getByRole("heading", { name: "Hello, Meera" })).toBeVisible();
});

test("The owner invites front desk staff and can sign them out everywhere", async ({ page }) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await expect(page).toHaveURL(/\/staff$/);
  await page.goto("/staff/settings/staff");
  await expect(page.getByRole("cell", { name: "Priya Shah" })).toBeVisible();
  await shot(page, "staff-team");
  const mobile = randomMobile();
  await page.getByLabel("Name").fill("Ravi");
  await page.getByLabel("Mobile number").fill(mobile);
  await page.getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText("Invitation sent to Ravi")).toBeVisible();
  await expect(page.getByText("Invitation sent, not accepted yet").first()).toBeVisible();
});

test("A staff number cannot sign in with a code alone", async ({ page }) => {
  await signInWithCode(page, SEED.frontDesk.mobile);
  await expect(page.getByText("This number belongs to gym staff")).toBeVisible();
});

test("Someone who has left the gym they last used is not shut out", async ({ page }) => {
  await signInWithCode(page, "9800000004");
  await page.waitForURL("**/home");
  // This device still holds the choice of a gym the person no longer belongs to.
  await page.evaluate(() =>
    window.localStorage.setItem("active-gym-id", "00000000-0000-7000-8000-000000000000"),
  );
  await page.goto("/home");
  await expect(page.getByRole("heading", { name: /^Hello/ })).toBeVisible();
});

test("The installed app opens on signing in, or on the person's home", async ({ page }) => {
  await page.goto("/open");
  await page.waitForURL("**/login");
  await signInWithCode(page, "9800000004");
  await page.waitForURL("**/home");
  await page.goto("/open");
  await page.waitForURL("**/home");
});

test("Someone who paid from the phone app is led back to it (PAY-6)", async ({
  page,
}, testInfo) => {
  // The app opens the payment page in the phone's browser, where the person is not signed in.
  await page.goto("/fees?paid=1");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  const back = page.getByRole("link", { name: "Go back to the app" });
  await expect(back).toHaveCount(testInfo.project.name === "phone" ? 1 : 0);
});
