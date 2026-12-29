import { expect, type Browser, type Page } from "@playwright/test";
import {
  acceptInvitation,
  addPaidMember,
  clearRequestLimits,
  expectEqualWeight,
  inboxMark,
  latestCode,
  localPath,
  randomMobile,
  shot,
  signInWithCode,
  test,
  waitForMessage,
} from "./helpers";

/** Born that many years ago. On 31 December one year more, which suits every test here too. */
const born = (yearsAgo: number) => `${new Date().getFullYear() - yearsAgo - 1}-12-31`;

async function newPhone(browser: Browser): Promise<Page> {
  const context = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  return context.newPage();
}

/** Opens the link on the parent's own phone and agrees there. */
async function agreeAsParent(browser: Browser, link: string, child: string): Promise<Page> {
  const phone = await newPhone(browser);
  await phone.goto(localPath(link));
  await expect(phone.getByText(`${child} is under 18 and wants to use jymee`)).toBeVisible();
  await phone.getByLabel("Your full name").fill("Meena Shinde");
  await phone.getByLabel("Your birth date").fill(born(41));
  await phone.getByRole("button", { name: "I agree", exact: true }).click();
  await expect(phone.getByText(`Thank you. ${child} can use jymee now`)).toBeVisible();
  return phone;
}

test("A child's account starts when a parent agrees, and closes when they take it back", async ({
  page,
  browser,
}) => {
  test.slow(); // two phones, and four messages to wait for
  clearRequestLimits();
  const [child, parent] = [randomMobile(), randomMobile()];
  await page.goto("/signup");
  await page.getByLabel("Name").fill("Tara Shinde");
  await page.getByLabel("Mobile number", { exact: true }).fill(child);
  await expect(page.getByLabel(/Send me offers/)).toBeVisible();
  await page.getByLabel("Birth date").fill(born(15));
  await expect(page.getByLabel(/Send me offers/), "no offers under 18").toHaveCount(0);
  await page.getByLabel("Parent or guardian's mobile number").fill(parent);
  // Reading the notice loses nothing that was typed.
  await page.getByRole("link", { name: "Read the privacy notice" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Privacy notice" })).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Name")).toHaveValue("Tara Shinde");
  await expect(page.getByLabel("Parent or guardian's mobile number")).toHaveValue(parent);
  await page.getByLabel(/I agree/).check();
  await shot(page, "signup-under-18");
  const before = await inboxMark(page.request);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Code").fill(await latestCode(page.request, child, before));
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Your parent has to agree" })).toBeVisible();
  await shot(page, "signup-waiting-for-parent");

  const isRequest = (m: { template: string }) => m.template === "parent_consent";
  const { link } = (await waitForMessage(page.request, parent, isRequest, before)).params;
  const refusing = await newPhone(browser);
  await refusing.goto(localPath(link));
  const no = refusing.getByRole("button", { name: "I do not agree" });
  await expectEqualWeight(refusing.getByRole("button", { name: "I agree", exact: true }), no);
  await shot(refusing, "parent-consent");
  await no.click();
  await expect(refusing.getByText("You did not agree, so Tara Shinde cannot")).toBeVisible();
  const phone = await agreeAsParent(browser, link, "Tara Shinde");

  await signInWithCode(page, child);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  await page.goto("/account");
  await expect(page.getByRole("heading", { name: "Your consents" })).toBeVisible();
  await expect(page.getByLabel(/Send me offers/)).toHaveCount(0);

  // Another link in the same tab does not show the answer given for this child.
  await phone.goto("/parent#another-child");
  await expect(phone.getByText("This link does not work any more")).toBeVisible();
  await expect(phone.getByText("Thank you.")).toHaveCount(0);
  await phone.goBack();
  await expect(phone.getByText("You agreed that Tara Shinde may use jymee.")).toBeVisible();
  await shot(phone, "parent-take-back");
  phone.on("dialog", (dialog) => void dialog.accept());
  await phone.getByRole("button", { name: "Take back my consent" }).click();
  await expect(phone.getByText("Your consent is taken back")).toBeVisible();
  await page.goto("/home");
  await page.waitForURL(/\/login/);
});

test("Someone too young is told so, and the form stays closed in that tab", async ({ page }) => {
  clearRequestLimits();
  await page.goto("/signup");
  await page.getByLabel("Name").fill("Little One");
  await page.getByLabel("Mobile number", { exact: true }).fill(randomMobile());
  await page.getByLabel("Birth date").fill(born(11));
  await page.getByLabel("Parent or guardian's mobile number").fill(randomMobile());
  await page.getByLabel(/I agree/).check();
  await page.getByRole("button", { name: "Send code" }).click();
  await expect(page.getByText("you cannot have an account yet")).toBeVisible();
  await page.reload();
  await expect(page.getByText("you cannot have an account yet")).toBeVisible();
  await expect(page.getByLabel("Birth date")).toHaveCount(0);
});

test("A gym's member under 18 waits for a parent before their details are saved", async ({
  page,
  browser,
}) => {
  test.slow(); // staff, member and parent, each in their own browser
  const [mobile, parent] = [randomMobile(), randomMobile()];
  const invitation = await addPaidMember(page, "Young Member", mobile);
  const member = await newPhone(browser);
  await acceptInvitation(member, invitation, mobile);
  await member.getByLabel("Birth date").fill(born(16));
  await member.getByLabel("Emergency contact name").fill("Lata Kale");
  await member.getByLabel("Emergency contact number").fill("9822334455");
  await member.getByLabel("Parent or guardian's mobile number").fill(mobile);
  await member.getByLabel(/I have read the privacy notice/).check();
  await member.getByRole("button", { name: "Save my profile" }).click();
  // The form is longer than a phone's screen, so the reason comes into view by itself.
  await expect(member.getByText("Enter your parent or guardian's own number")).toBeInViewport();
  await member.getByLabel("Parent or guardian's mobile number").fill(parent);
  const before = await inboxMark(member.request);
  await member.getByRole("button", { name: "Save my profile" }).click();
  await expect(member.getByText("We sent a message to your parent or guardian")).toBeInViewport();
  await shot(member, "profile-waiting-for-parent");

  const isRequest = (m: { template: string }) => m.template === "parent_consent";
  const { link } = (await waitForMessage(member.request, parent, isRequest, before)).params;
  await agreeAsParent(browser, link, "Young Member");
  await member.getByRole("button", { name: "Save my profile" }).click();
  await expect(member.getByRole("heading", { level: 1, name: /Young Member/ })).toBeVisible();
});
