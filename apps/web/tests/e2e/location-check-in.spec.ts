import { expect, type Page } from "@playwright/test";
import {
  addPaidMember,
  memberWithAccount,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  test,
} from "./helpers";

// About 20 metres from the seed gym's sample location (18.5204, 73.8567).
const AT_THE_GYM = { latitude: 18.52055, longitude: 73.85675, accuracy: 20 };

function visitsThisMonth(member: Page) {
  return member.getByText("Visits this month").locator("xpath=following-sibling::dd");
}

/** The seed gym opens Monday to Saturday, 6 am to 10 pm in India. */
function isGymOpenNow(): boolean {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    weekday: "short",
    hour: "numeric",
    hourCycle: "h23",
  }).formatToParts(new Date());
  const weekday = parts.find((p) => p.type === "weekday")?.value;
  const hour = Number(parts.find((p) => p.type === "hour")?.value);
  return weekday !== "Sun" && hour >= 6 && hour < 22;
}

test("A member opens the app at the gym and is checked in, then undoes it", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const mobile = randomMobile();
  const link = await addPaidMember(page, "Asha Kale", mobile);
  const member = await memberWithAccount(browser, link, mobile, AT_THE_GYM);

  // ATT-16: the reason comes before the browser asks.
  await expect(member.getByRole("heading", { name: "Check in by opening the app" })).toBeVisible();
  await expect(member.getByText(/never save it/)).toBeVisible();
  await shot(member, "location-ask");
  // B1: opened again during a visit, the QR code stays one tap away. The answer is set here,
  // so this part does not depend on the gym's opening hours.
  await member.route("**/api/v1/visits/location", (route) =>
    route.fulfill({ json: { result: "already_checked_in", visit: null } }),
  );
  await member.getByRole("button", { name: "Allow location" }).click();
  await expect(member.getByText("You're checked in.")).toBeVisible();
  await expect(member.getByRole("button", { name: "Show my QR code" })).toBeVisible();
  await member.unroute("**/api/v1/visits/location");
  await member.reload();

  if (!isGymOpenNow()) {
    await expect(
      member.getByText("The gym is closed now, so no visit was recorded."),
    ).toBeVisible();
    await expect(member.getByText("At the gym? Ask the front desk to check you in.")).toBeVisible();
    return;
  }
  // ATT-15: no further tap.
  await expect(member.getByText("You're checked in.")).toBeVisible();
  await expect(visitsThisMonth(member)).toHaveText("1");
  await shot(member, "location-checked-in");

  // ATT-18: "Not at the gym?" undoes it, and opening the app again does not redo it.
  await member.getByRole("button", { name: "Not at the gym?" }).click();
  await expect(member.getByText("Check-in removed for today.")).toBeVisible();
  await expect(visitsThisMonth(member)).toHaveText("0");
  await member.reload();
  await expect(
    member.getByText("You removed today's check-in, so you are not checked in."),
  ).toBeVisible();

  // The front desk sees the undone visit, marked as such.
  await page.reload();
  await expect(page.getByText(/Location · Undone by the member/)).toBeVisible();
});

test("A member who says no to location can use the app and is checked in by the front desk", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const mobile = randomMobile();
  const link = await addPaidMember(page, "Vikram Rao", mobile);
  const member = await memberWithAccount(browser, link, mobile, AT_THE_GYM);
  await member.getByRole("button", { name: "Not now" }).click();
  await expect(member.getByRole("heading", { name: "Check in by opening the app" })).toHaveCount(0);
  await expect(visitsThisMonth(member)).toHaveText("0");

  // ATT-4: by name, and the record shows who did it.
  await page.getByRole("button", { name: "Check in now" }).click();
  await expect(page.getByText("Checked in.", { exact: true })).toBeVisible();
  await expect(page.getByText(/Front desk · by /)).toBeVisible();
  await shot(page, "member-visits-desk");
  await expect(page.getByRole("button", { name: "Correct" })).toHaveCount(0);
  await member.reload();
  await expect(visitsThisMonth(member)).toHaveText("1");
  await shot(member, "member-visits-own");
});

test("The owner corrects a visit with a reason and the original is kept", async ({ page }) => {
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await page.getByRole("link", { name: "Add member" }).click();
  await page.getByLabel("Full name").fill("Wrong Person");
  await page.getByLabel("Mobile number").fill(randomMobile());
  await page.getByRole("button", { name: "Add member" }).last().click();
  await page.getByRole("button", { name: "Check in now" }).click();
  await expect(page.getByText("Checked in.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Correct" }).click();
  await page.getByLabel("What is wrong").selectOption("remove");
  await page.getByLabel("Reason").fill("Checked in the wrong member");
  await shot(page, "visit-correct");
  await page.getByRole("button", { name: "Save correction" }).click();
  await expect(page.getByText("Visit corrected.")).toBeVisible();
  await expect(page.getByText(/Removed: Checked in the wrong member/)).toBeVisible();
});
