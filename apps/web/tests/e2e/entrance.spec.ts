import { expect, type Browser, type Page } from "@playwright/test";
import {
  addPaidMember,
  memberWithAccount,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  test,
} from "./helpers";

const JSQR = require.resolve("jsqr/dist/jsQR.js");

/** The owner adds a device on the devices screen; returns the pairing link. */
async function addDevice(owner: Page, name: string): Promise<string> {
  await owner.goto("/staff/settings/devices");
  await owner.getByLabel("Device name").fill(name);
  const added = owner.waitForResponse(
    (r) => r.request().method() === "POST" && r.url().endsWith("/api/v1/gym/devices"),
  );
  await owner.getByRole("button", { name: "Add device" }).click();
  const { token } = (await (await added).json()) as { token: string };
  await expect(owner.getByRole("heading", { name: `${name} added` })).toBeVisible();
  return `/entrance#pair=${token}`;
}

/** A fresh browser with no one signed in, as the entrance phone. */
async function openDevice(browser: Browser, link: string): Promise<Page> {
  const context = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  const device = await context.newPage();
  await device.goto(link);
  await expect(device.getByRole("heading", { name: "Scan your QR code" })).toBeVisible();
  await expect(device.getByText(/Member list updated/)).toBeVisible();
  return device;
}

async function scan(device: Page, code: string): Promise<void> {
  await device.getByLabel(/Scanner input/).fill(code);
  await device.getByLabel(/Scanner input/).press("Enter");
}

/** Read the QR code the member's phone is showing, as the entrance camera would. */
async function readPhoneCode(member: Page): Promise<string> {
  const image = member.getByAltText("Your entrance QR code");
  await expect(image).toBeVisible();
  await member.addScriptTag({ path: JSQR });
  return member.evaluate(async () => {
    const img = document.querySelector<HTMLImageElement>('img[alt="Your entrance QR code"]')!;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const context = canvas.getContext("2d")!;
    context.drawImage(img, 0, 0);
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
    const read = (
      window as unknown as {
        jsQR: (d: Uint8ClampedArray, w: number, h: number) => { data: string } | null;
      }
    ).jsQR;
    return read(pixels.data, pixels.width, pixels.height)!.data;
  });
}

test("The owner adds an entrance device; it checks a printed card online and offline, then is cancelled", async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000);
  // MEM-8: the front desk prints a card for a new member.
  await addPaidMember(page, "Kiran Joshi", randomMobile());
  page.once("dialog", (dialog) => void dialog.accept());
  const issued = page.waitForResponse((r) => r.url().endsWith("/card"));
  await page.getByRole("button", { name: "Make a new card" }).click();
  const { code: card } = (await (await issued).json()) as { code: string };
  await expect(page.getByText("New card ready.", { exact: false })).toBeVisible();
  await shot(page, "card-print");
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("img", { name: /QR code/ })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 }), "only the card is printed").toBeHidden();
  await page.emulateMedia({ media: null });

  // AUTH-6: the owner adds the device; the link signs the device in.
  const ownerContext = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  const owner = await ownerContext.newPage();
  await signInWithPassword(owner, SEED.owner.mobile, SEED.owner.password);
  const link = await addDevice(owner, "Front door phone");
  await shot(owner, "devices-added");
  const device = await openDevice(browser, link);
  await expect(device.getByText("Online")).toBeVisible();
  await shot(device, "entrance-ready");

  // ATT-1: the card is recognised from the saved list.
  await scan(device, card);
  await expect(device.getByRole("heading", { name: "Welcome" })).toBeVisible();
  await expect(device.getByText("Kiran Joshi")).toBeVisible();
  await expect(device.getByText(/Days left: \d+/)).toBeVisible();
  await shot(device, "entrance-active-member");
  await expect(device.getByText("Scans waiting: 0")).toBeVisible();

  // The screen keeps its own copy, so it opens with no internet.
  await expect
    .poll(() => device.evaluate(async () => (await caches.keys()).includes("gymee-entrance-v1")))
    .toBe(true);
  await expect
    .poll(() =>
      device.evaluate(async () => (await (await caches.open("gymee-entrance-v1")).keys()).length),
    )
    .toBeGreaterThan(3);

  // ATT-5, ATT-12, ATT-13: offline, restarted, the scan is stored and still waiting.
  await device.context().setOffline(true);
  await device.reload();
  await expect(device.getByRole("heading", { name: "Scan your QR code" })).toBeVisible();
  await expect(device.getByText("Offline", { exact: true })).toBeVisible();
  await scan(device, card);
  await expect(device.getByText("Kiran Joshi")).toBeVisible();
  await expect(device.getByText("Scans waiting: 1")).toBeVisible();
  await shot(device, "entrance-offline");
  await device.reload();
  await expect(device.getByText("Scans waiting: 1")).toBeVisible();
  await device.context().setOffline(false);
  await device.evaluate(() => window.dispatchEvent(new Event("online")));
  await expect(device.getByText("Scans waiting: 0")).toBeVisible();

  // Two scans an hour apart at most count as one visit, recorded by the device (ATT-3).
  await page.reload();
  await expect(page.getByText(/QR code · by Front door phone/)).toHaveCount(1);

  // ATT-14: a lost device is cancelled and erases its list when it next connects.
  owner.once("dialog", (dialog) => void dialog.accept());
  await owner.getByRole("button", { name: "Cancel device" }).first().click();
  await expect(owner.getByText("Front door phone was cancelled.")).toBeVisible();
  await device.reload();
  await expect(device.getByRole("heading", { name: "This device was cancelled" })).toBeVisible();
  await shot(device, "entrance-cancelled");
  await ownerContext.close();
});

test("A member's phone code is accepted at the entrance, and the same code two minutes later is not", async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000);
  const mobile = randomMobile();
  const signUp = await addPaidMember(page, "Meera Iyer", mobile);
  const member = await memberWithAccount(browser, signUp, mobile);
  // ATT-2: the phone makes its own code; the QR shows first while location is off (B6).
  const code = await readPhoneCode(member);
  expect(code).toMatch(/^G1\.[0-9a-f]{32}\.\d+\./);
  await shot(member, "member-qr");

  const ownerContext = await browser.newContext();
  const owner = await ownerContext.newPage();
  await signInWithPassword(owner, SEED.owner.mobile, SEED.owner.password);
  const link = await addDevice(owner, `Desk tablet ${Date.now()}`);
  const device = await openDevice(browser, link);
  await device.clock.install();
  await scan(device, code);
  await expect(device.getByText("Meera Iyer")).toBeVisible();
  await expect(device.getByText("Scans waiting: 0")).toBeVisible();

  // A screenshot of the code, two minutes later, is refused and not recorded.
  await device.getByRole("button", { name: "Next member" }).click();
  await device.clock.fastForward("02:05");
  await scan(device, code);
  await expect(device.getByRole("heading", { name: "This code is too old" })).toBeVisible();
  await expect(device.getByText("Scans waiting: 0")).toBeVisible();

  // The server checked the signature too: the visit is there, recorded by the device.
  await page.reload();
  await expect(page.getByText(/QR code · by Desk tablet/)).toHaveCount(1);
  await ownerContext.close();
});
