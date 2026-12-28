import { expect } from "@playwright/test";
import { acceptInvitation, registerFreshGym, shot, test } from "./helpers";

// A 40 m by 30 m building in Satara: the owner walks to each corner in turn.
const CORNERS = [
  { latitude: 17.68, longitude: 74.0 },
  { latitude: 17.68, longitude: 74.0004 },
  { latitude: 17.68027, longitude: 74.0004 },
  { latitude: 17.68027, longitude: 74.0 },
];

/** The day after today in India, as the date field takes it. */
function tomorrowInIndia(): string {
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
  const next = new Date(`${today}T00:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 1);
  return next.toISOString().slice(0, 10);
}

test("The owner outlines the gym, and the administrator pauses it, then removes it", async ({
  page,
  browser,
}) => {
  test.setTimeout(150_000);
  const gym = await registerFreshGym(page, "Kiran");
  const context = await browser.newContext({
    geolocation: { ...CORNERS[0], accuracy: 5 },
    permissions: ["geolocation"],
  });
  const owner = await context.newPage();
  await acceptInvitation(owner, gym.link, gym.ownerMobile, "kiran-pass-123");

  // ATT-19: the position follows the owner to each corner, who only saves it there.
  await owner.goto("/staff/settings");
  const location = owner.locator("#location");
  const corners = location.getByRole("list", { name: "Corners in order" }).locator("li");
  await location.getByRole("button", { name: "Start outlining" }).click();
  for (const [index, corner] of CORNERS.entries()) {
    await context.setGeolocation({ ...corner, accuracy: 5 });
    const position = `${corner.latitude.toFixed(6)}, ${corner.longitude.toFixed(6)}`;
    await expect(location.locator("strong", { hasText: position })).toBeVisible();
    await location.getByRole("button", { name: `Save corner ${index + 1}` }).click();
    await expect(corners.nth(index)).toContainText(position);
  }
  await expect(location.getByRole("img", { name: /outline from above.*Corners: 4/ })).toBeVisible();
  await shot(owner, "gym-outline-walking");
  await location.getByRole("button", { name: "Save outline" }).click();
  await expect(owner.getByText("Location saved.")).toBeVisible();
  await expect(location.getByText("The gym's outline is saved with 4 corners.")).toBeVisible();
  // The drawing is still there on the next visit.
  await owner.reload();
  await expect(location.getByRole("img", { name: /outline from above.*Corners: 4/ })).toBeVisible();
  await shot(owner, "gym-outline");

  // Corners saved out of order make crossing edges: refused, with the reason beside the button.
  await location.getByRole("button", { name: "Remove corner 2" }).click();
  await location.getByRole("button", { name: "Add more corners" }).click();
  await context.setGeolocation({ ...CORNERS[1], accuracy: 5 });
  await expect(location.locator("strong", { hasText: "17.680000, 74.000400" })).toBeVisible();
  await location.getByRole("button", { name: "Save corner 4" }).click();
  await location.getByRole("button", { name: "Save outline" }).click();
  await expect(location.getByText(/^The edges cross/)).toBeVisible();

  await location.getByRole("button", { name: "Remove outline" }).click();
  await expect(corners).toHaveCount(0);
  await expect(location.getByRole("button", { name: "Use where I am now" })).toBeVisible();

  // GYM-6: paused until tomorrow; the owner's screens say so.
  await page.reload();
  const row = page.getByRole("row", { name: new RegExp(gym.code) });
  await row.getByRole("button", { name: "Pause" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Pause until (optional)").fill(tomorrowInIndia());
  await dialog.getByLabel("Reason (optional)").fill("Invoice not paid");
  await shot(page, "platform-pause");
  await dialog.getByRole("button", { name: "Pause gym" }).click();
  await expect(row.getByText(/^Paused until /)).toBeVisible();
  await owner.reload();
  await expect(owner.getByText("This gym is paused. Contact support.").first()).toBeVisible();

  // Removed for good: no actions are left.
  page.once("dialog", (confirm) => void confirm.accept());
  await row.getByRole("button", { name: "Remove" }).click();
  await expect(row.getByText("Removed", { exact: true })).toBeVisible();
  await expect(row.getByRole("button")).toHaveCount(0);
  await owner.reload();
  await expect(owner.getByText("This gym no longer uses the app.").first()).toBeVisible();
});
