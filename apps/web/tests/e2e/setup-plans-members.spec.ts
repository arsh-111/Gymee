import { expect } from "@playwright/test";
import {
  acceptInvitation,
  inboxMark,
  randomMobile,
  registerFreshGym,
  SEED,
  shot,
  signInWithPassword,
  waitForMessage,
  test,
} from "./helpers";

test("A new gym's owner finishes setup and sets a fee, and a new member finishes their profile", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const gym = await registerFreshGym(page, "Neha");
  const owner = await (await browser.newContext()).newPage();
  await acceptInvitation(owner, gym.link, gym.ownerMobile, "neha-pass-123");
  await expect(owner).toHaveURL(/\/staff$/);

  // GYM-5: the checklist blocks members until profile, billing and a plan are done.
  await expect(owner.getByRole("heading", { name: "Set up your gym" })).toBeVisible();
  await shot(owner, "setup-checklist");
  await owner.getByRole("link", { name: /Gym profile/ }).click();
  await owner.getByLabel("Address").fill("22 Station Road");
  await owner.getByLabel("Contact number").fill("9822001122");
  await owner.getByLabel("Name on receipts").fill("Neha Fitness");
  await owner.getByLabel("Receipt number prefix").fill("NF");
  await owner.getByRole("button", { name: "Save settings" }).click();
  await expect(owner.getByText("Settings saved.")).toBeVisible();
  await expect(owner.getByText("You can add members now.")).toBeVisible();
  await shot(owner, "gym-settings");

  // MEM-3, MEM-13: set a fee for the 1-month plan, checking the sentence first.
  await owner.goto("/staff/plans");
  const monthly = owner.getByRole("article", { name: "1 month" });
  await expect(monthly.getByText("No fee", { exact: true })).toBeVisible();
  await monthly.getByRole("button", { name: "Set the fee" }).click();
  await owner.getByLabel("Fee in rupees", { exact: true }).fill("1200");
  await expect(owner.getByText("Members will pay ₹1,200 for 1 month.")).toBeVisible();
  await owner.getByRole("button", { name: "Save plan" }).click();
  await expect(owner.getByText(/Plan saved/)).toBeVisible();
  await expect(monthly.getByText("₹1,200", { exact: true })).toBeVisible();
  await shot(owner, "plans");

  // MEM-1: add a member with name, mobile, plan and start date.
  const memberMobile = randomMobile();
  const before = await inboxMark(owner.request);
  const started = Date.now();
  await owner.getByRole("link", { name: "Add member" }).click();
  await owner.getByLabel("Full name").fill("Kiran More");
  await owner.getByLabel("Mobile number").fill(memberMobile);
  await owner.getByLabel("Plan").selectOption({ label: "Members will pay ₹1,200 for 1 month." });
  await owner.getByRole("button", { name: "Add member" }).last().click();
  await expect(owner.getByRole("heading", { name: "Kiran More" })).toBeVisible();
  expect(Date.now() - started).toBeLessThan(60_000);
  await expect(owner.getByText("Pending payment").first()).toBeVisible();
  await shot(owner, "member-detail");

  // MEM-9: the member opens the link, signs up and finishes their profile.
  const link = await waitForMessage(
    owner.request,
    memberMobile,
    (m) => m.template === "member_signup_link",
    before,
  );
  const member = await (await browser.newContext()).newPage();
  await acceptInvitation(member, link.params.link, memberMobile);
  await expect(member.getByRole("heading", { name: "Finish your profile" })).toBeVisible();
  await member.getByLabel("Birth date").fill("1998-06-15");
  await member.getByLabel("Emergency contact name").fill("Sunil More");
  await member.getByLabel("Emergency contact number").fill("9822334455");
  await member.getByLabel(/I have read the privacy notice/).check();
  await shot(member, "member-profile");
  await member.getByRole("button", { name: "Save my profile" }).click();
  await expect(member.getByRole("heading", { name: "Hello, Kiran More" })).toBeVisible();

  await owner.reload();
  await expect(owner.getByText("Has not finished their profile yet.")).toHaveCount(0);
});

test("The owner imports ledger entries and corrects the rows with errors", async ({ page }) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await page.goto("/staff/members/import");
  const sample = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download a sample file" }).click();
  expect((await sample).suggestedFilename()).toBe("ledger-sample.csv");
  const [good, bad] = [randomMobile(), randomMobile()];
  const withErrors = `name,mobile,plan_months,starts_on\nLedger One,${good},3,01/11/2026\n,${bad.slice(0, 5)},5,31/02/2026\n`;
  await page.getByLabel("Spreadsheet (CSV or XLSX)").setInputFiles({
    name: "ledger.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(withErrors),
  });
  await page.getByRole("button", { name: "Check the file" }).click();
  await expect(page.getByText("1 rows need fixing. Nothing has been saved.")).toBeVisible();
  await expect(page.getByRole("cell", { name: /Name is missing/ })).toBeVisible();
  await shot(page, "import-errors");

  const fixed = `name,mobile,plan_months,starts_on\nLedger One,${good},3,01/11/2026\nLedger Two,${bad},3,01/12/2026\n`;
  await page.getByLabel("Spreadsheet (CSV or XLSX)").setInputFiles({
    name: "ledger.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(fixed),
  });
  await page.getByRole("button", { name: "Check the file" }).click();
  await page.getByRole("button", { name: "Add 2 members" }).click();
  await expect(page.getByText("Added 2 members. Skipped 0 already in the gym.")).toBeVisible();
});

test("The front desk searches and filters members, but cannot remove one", async ({ page }) => {
  await signInWithPassword(page, SEED.frontDesk.mobile, SEED.frontDesk.password);
  await page.goto("/staff/members");
  // Search first: earlier test runs add members, which can push the seed off page one.
  await page.getByLabel("Search members").fill("rohan");
  await expect(page.getByRole("link", { name: /Rohan Mehta/ })).toBeVisible();
  await shot(page, "members-list");
  await page.getByLabel("Search members").fill("kavita");
  await expect(page.getByRole("link", { name: /Kavita Nair/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Rohan Mehta/ })).toHaveCount(0);
  await page.getByLabel("Search members").fill("");
  await page.getByRole("button", { name: "Expired" }).click();
  await expect(page.getByRole("link", { name: /Kavita Nair/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Sneha Joshi/ })).toHaveCount(0);
  await page.getByRole("link", { name: /Kavita Nair/ }).click();
  await expect(page.getByRole("heading", { name: "Kavita Nair" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Remove member" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Mark as left" })).toBeVisible();
});
