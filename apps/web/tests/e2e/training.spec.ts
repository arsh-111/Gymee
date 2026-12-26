import { expect, type Page } from "@playwright/test";
import { answerFiveQuestions, randomMobile, shot, signUp, test } from "./helpers";

async function newPersonWithPlan(page: Page): Promise<Page> {
  const mobile = randomMobile();
  const person = await signUp(page.context().browser()!, `Trainee ${mobile.slice(-4)}`, mobile);
  await answerFiveQuestions(person);
  // Home points to the plan once the answers are in (USR-10).
  await person.getByRole("link", { name: "Get my plan" }).click();
  await person.getByRole("button", { name: "Suggest my plan" }).click();
  await expect(person.getByRole("heading", { name: "Full body, three days" })).toBeVisible();
  return person;
}

test("A new person gets a schedule, opens an exercise in 3D and logs a workout", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const person = await newPersonWithPlan(page);
  await expect(person.getByText("Suggested from your answers")).toBeVisible();
  await shot(person, "plan");

  // EXL-7: the animation opens from the schedule.
  const firstDay = person.locator("section").filter({ hasText: "Full body A" });
  await firstDay.getByRole("link").first().click();
  await expect(person.getByRole("img", { name: "A 3D figure doing the exercise" })).toBeVisible({
    timeout: 30_000,
  });
  // The body is downloaded once (1.8 MB), then built on the phone.
  await expect(person.locator("canvas")).toBeVisible({ timeout: 30_000 });
  await expect(person.getByRole("heading", { name: "How to do it" })).toBeVisible();
  await person.getByRole("button", { name: "Pause" }).click();
  await expect(person.getByRole("button", { name: "Play" })).toBeVisible();
  await shot(person, "exercise-3d");

  // USR-12: log the next day's workout in a few taps.
  await person.goBack();
  await firstDay.getByRole("link", { name: "Start workout" }).click();
  await expect(person.getByRole("heading", { name: "Full body A" })).toBeVisible();
  await person
    .getByRole("button", { name: /set 1 done/ })
    .first()
    .click();
  await shot(person, "workout");
  await person.getByRole("button", { name: "Finish workout" }).click();
  await expect(person.getByText("Saved. Well done!")).toBeVisible();

  // USR-13: the stats count it.
  await person.getByRole("link", { name: "See my progress" }).click();
  await expect(person.getByText("1 / 3")).toBeVisible();
  await shot(person, "progress-training");
  await person.context().close();
});

test("A workout logged without internet is sent once the phone is back online", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const person = await newPersonWithPlan(page);
  await person.getByRole("link", { name: "Start workout" }).first().click();
  await person
    .getByRole("button", { name: /set 1 done/ })
    .first()
    .click();
  await person.context().setOffline(true);
  await person.getByRole("button", { name: "Finish workout" }).click();
  await expect(person.getByText("Saved on this phone.", { exact: false })).toBeVisible();
  await person.context().setOffline(false);
  await expect
    .poll(async () => (await person.request.get("/api/v1/training/logs")).json(), {
      timeout: 15_000,
    })
    .toHaveLength(1);
  await person.context().close();
});
