import { expect, type Browser, type Page } from "@playwright/test";
import { randomMobile, shot, signUp, test } from "./helpers";

// The owner's brief for the anatomical player: controls, labels, reduced motion, no 3D,
// offline, opening and closing many times, and 360, 390 and 1280 px widths.

const BENCH = "/exercises/view?slug=barbell-bench-press";

async function person(browser: Browser): Promise<Page> {
  const mobile = randomMobile();
  const lifter = await signUp(browser, `Lifter ${mobile.slice(-4)}`, mobile);
  // Leaving before the account exists would cancel the sign-up.
  await lifter.waitForURL((url) => !url.pathname.startsWith("/signup"));
  return lifter;
}

function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  page.on("console", (message) => {
    if (message.type() === "error" || /context lost|too many active webgl/i.test(message.text())) {
      errors.push(message.text());
    }
  });
  return errors;
}

async function openLive(page: Page, path = BENCH): Promise<void> {
  await page.goto(path);
  await expect(page.locator("canvas")).toBeVisible({ timeout: 60_000 });
}

test("The body performs an exercise with its labels and every control works", async ({ page }) => {
  test.setTimeout(120_000);
  const lifter = await person(page.context().browser()!);
  const errors = watchErrors(lifter);

  // Lists show a still picture of each exercise, not a live 3D view.
  await lifter.goto("/exercises");
  const firstStill = lifter.locator("a[href^='/exercises/'] img").first();
  await expect(firstStill).toBeVisible();
  expect(await firstStill.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  await expect(lifter.locator("canvas")).toHaveCount(0);

  await openLive(lifter);
  const stage = lifter.getByRole("img", { name: "A 3D figure doing the exercise" });
  await expect(stage).toBeVisible();
  // A full-page screenshot resizes the page, which clears the 3D picture; shoot the stage.
  const width = lifter.viewportSize()!.width;
  await stage.screenshot({ path: `test-results/screens/exercise-player-stage-${width}.png` });
  await expect(lifter.getByText(/^3D anatomy: Z-Anatomy \(CC BY-SA 4\.0\)/)).toBeVisible();
  await expect(lifter.getByText(/^(Stretching|Squeezing)$/)).toBeVisible();
  await expect(lifter.getByText("Keep an eye on").first()).toBeVisible();

  await lifter.getByRole("button", { name: "Pause" }).click();
  await expect(lifter.getByRole("button", { name: "Play" })).toBeVisible();
  await lifter.getByRole("button", { name: "Play" }).click();
  await lifter.getByLabel("Speed").selectOption("0.25");
  // Moving the slider pauses on that point of the repetition.
  await lifter.getByLabel("Move through one repetition").fill("0.5");
  await expect(lifter.getByRole("button", { name: "Play" })).toBeVisible();

  const auto = lifter.getByLabel("Switch views automatically");
  await expect(auto).toBeChecked();
  await lifter.getByRole("button", { name: "Zoom in" }).click();
  await expect(auto).not.toBeChecked();
  await auto.check();
  // Drag to turn the body: the camera is the person's now.
  const canvas = lifter.locator("canvas");
  // Ticking the box scrolled the figure under the sticky top bar.
  await canvas.evaluate((element) => element.scrollIntoView({ block: "center" }));
  const box = (await canvas.boundingBox())!;
  await lifter.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await lifter.mouse.down();
  await lifter.mouse.move(box.x + box.width / 2 + 80, box.y + box.height / 2, { steps: 5 });
  await lifter.mouse.up();
  await expect(auto).not.toBeChecked();
  // Tap a muscle to zoom to it.
  await lifter.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await lifter.mouse.wheel(0, -200);
  await shot(lifter, "exercise-player");

  await lifter.setViewportSize({ width: 360, height: 780 });
  await expect(lifter.locator("canvas")).toBeVisible();
  await shot(lifter, "exercise-player-360");
  await stage.screenshot({ path: "test-results/screens/exercise-player-stage-360.png" });
  expect(errors).toEqual([]);
});

test("People who prefer less motion see the player start paused", async ({ browser }) => {
  const lifter = await person(browser);
  await lifter.emulateMedia({ reducedMotion: "reduce" });
  await openLive(lifter);
  await expect(lifter.getByRole("button", { name: "Play" })).toBeVisible();
});

test("Without 3D the still picture and the steps explain the exercise", async ({ browser }) => {
  const lifter = await person(browser);
  await lifter.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    // A phone without WebGL: every 3D context request fails.
    HTMLCanvasElement.prototype.getContext = function (
      this: HTMLCanvasElement,
      kind: string,
      ...rest: unknown[]
    ) {
      if (kind.startsWith("webgl")) return null;
      return (original as (...args: unknown[]) => unknown).call(this, kind, ...rest);
    } as typeof original;
  });
  await lifter.goto(BENCH);
  // The first answer from the API can be slow while other tests sign people up.
  await expect(lifter.getByRole("heading", { name: "Barbell bench press" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(
    lifter.getByText("This phone cannot show the 3D figure.", { exact: false }),
  ).toBeVisible();
  await expect(lifter.locator("img[src='/exercise-stills/barbell-bench-press.jpg']")).toBeVisible();
  await expect(lifter.getByRole("heading", { name: "How to do it" })).toBeVisible();
  await expect(lifter.locator("canvas")).toHaveCount(0);
  await shot(lifter, "exercise-player-no-3d");
});

test("Opening and closing the player 20 times leaves no 3D view behind", async ({ browser }) => {
  test.setTimeout(240_000);
  const lifter = await person(browser);
  const errors = watchErrors(lifter);
  for (let round = 0; round < 20; round++) {
    await openLive(lifter, round % 2 ? BENCH : "/exercises/view?slug=barbell-back-squat");
    await lifter.goto("/exercises");
    await expect(lifter.locator("canvas")).toHaveCount(0);
  }
  await openLive(lifter);
  expect(errors).toEqual([]);
});

test("An exercise opened once still plays in 3D offline", async ({ browser }) => {
  test.setTimeout(180_000);
  const lifter = await person(browser);
  await lifter.goto("/exercises");
  // From the next page on, the offline worker sees every request and saves the body.
  await lifter.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await openLive(lifter);
  await lifter.context().setOffline(true);
  await lifter.reload();
  await expect(lifter.getByText("You are offline.", { exact: false })).toBeVisible();
  await expect(lifter.locator("canvas")).toBeVisible({ timeout: 60_000 });
  await shot(lifter, "exercise-player-offline");
  await lifter.context().setOffline(false);
});
