import { expect, type Browser } from "@playwright/test";
import {
  acceptInvitation,
  addPaidMember,
  inboxMark,
  memberWithAccount,
  randomMobile,
  SEED,
  shot,
  signInWithPassword,
  waitForMessage,
  test,
  openFromMenu,
} from "./helpers";

// A 1×1 picture: the server re-encodes whatever it gets (B11).
const PHOTO = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);

async function newPhonePage(browser: Browser) {
  const context = await browser.newContext({
    viewport: test.info().project.use.viewport ?? undefined,
  });
  return context.newPage();
}

test("Owner adds a trainer, who takes a trainee, assigns a plan and sees it ticked off", async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000);
  const run = Date.now().toString(36);
  const memberName = `Tanvi Kale ${run}`;
  const memberMobile = randomMobile();
  const memberLink = await addPaidMember(page, memberName, memberMobile);
  const member = await memberWithAccount(browser, memberLink, memberMobile);

  // TRN-1: the owner adds the trainer; the invitation goes out on WhatsApp (TRN-9).
  const trainerName = `Kiran More ${run}`;
  const trainerMobile = randomMobile();
  await signInWithPassword(page, SEED.owner.mobile, SEED.owner.password);
  await openFromMenu(page, "Trainers");
  const before = await inboxMark(page.request);
  await page.getByLabel("Name").fill(trainerName);
  await page.getByLabel("Mobile number").fill(trainerMobile);
  await page.getByLabel("Speciality").fill("Strength");
  await page.getByRole("button", { name: "Add and invite" }).click();
  await expect(page.getByText(`${trainerName} is added`)).toBeVisible();
  await expect(page.getByRole("row", { name: new RegExp(trainerName) })).toContainText(
    "Invitation sent",
  );
  await shot(page, "owner-trainers");
  const invitation = await waitForMessage(
    page.request,
    trainerMobile,
    (m) => Boolean(m.params.link),
    before,
  );

  // TRN-9: the trainer accepts and must finish their details before taking trainees.
  const trainer = await newPhonePage(browser);
  await acceptInvitation(trainer, invitation.params.link, trainerMobile);
  await expect(trainer.getByRole("heading", { name: "My trainees" })).toBeVisible();
  await expect(trainer.getByText(/Finish your details before taking trainees/)).toBeVisible();
  await trainer.getByRole("link", { name: "Finish my details" }).click();
  await trainer
    .getByLabel("Photo")
    .setInputFiles({ name: "me.png", mimeType: "image/png", buffer: PHOTO });
  await expect(trainer.getByText("Photo saved.")).toBeVisible();
  await trainer.getByLabel("Years of experience").fill("5");
  await trainer.getByLabel("Languages").fill("Marathi, Hindi");
  await trainer.getByLabel("Available hours").fill("6-10 am and 5-9 pm");
  await trainer.getByLabel("Emergency contact name").fill("Asha More");
  await trainer.getByLabel("Emergency contact number").fill("9822001122");
  await trainer.getByRole("button", { name: "Save" }).click();
  await expect(
    trainer.getByText("Your details are complete. You can take trainees."),
  ).toBeVisible();

  // TRN-3: names only, then a request the member gets on WhatsApp.
  await trainer.getByRole("link", { name: "Trainees" }).click();
  await trainer.getByLabel("Member's name").fill(run);
  const row = trainer.getByRole("listitem").filter({ hasText: memberName });
  await row.getByRole("button", { name: "Ask to train" }).click();
  await expect(trainer.getByText(`Request sent to ${memberName} on WhatsApp.`)).toBeVisible();
  await expect(trainer.getByRole("heading", { name: "Waiting for an answer" })).toBeVisible();

  // USR-14: the member sees who is asking, and shares only what they tick themselves.
  await member.goto("/home");
  await expect(
    member.getByRole("heading", { name: `${trainerName} would like to be your trainer` }),
  ).toBeVisible();
  for (const share of ["My plan, workouts and stats", "My measurements", "My answers and health"])
    await expect(member.getByLabel(share)).not.toBeChecked();
  await shot(member, "member-trainer-request");
  await member.getByLabel("My plan, workouts and stats").check();
  await member.getByRole("button", { name: "Accept" }).click();
  await expect(member.getByText(`${trainerName} is now your trainer.`)).toBeVisible();

  // TRN-10, TRN-11: two exercises from the library and one task.
  await trainer.reload();
  await trainer.getByRole("link", { name: memberName }).click();
  await expect(trainer.getByRole("heading", { name: memberName, exact: true })).toBeVisible();
  const exercise = trainer.getByRole("combobox", { name: "Exercise", exact: true });
  await exercise.selectOption({ label: "Goblet squat" });
  await trainer.getByLabel("Repetitions").fill("12");
  await trainer.getByLabel("Weight (kg)").fill("8");
  await trainer.getByRole("button", { name: "Add an exercise" }).click();
  await exercise.nth(1).selectOption({ label: "Plank" });
  await trainer.getByLabel("Seconds").fill("40");
  await trainer.getByRole("button", { name: "Add a task" }).click();
  await trainer.getByRole("textbox", { name: "Task", exact: true }).fill("20-minute walk");
  await trainer.getByRole("button", { name: "Assign", exact: true }).click();
  await expect(trainer.getByText(`Assigned. ${memberName} is told on WhatsApp.`)).toBeVisible();
  await expect(trainer.getByText("Done 0 · missed 0 · to do 3").first()).toBeVisible();

  // TRN-12, APP-5: the member ticks one off with a comment, from the plan screen.
  await member.goto("/plan");
  await expect(member.getByRole("heading", { name: "From your trainer" })).toBeVisible();
  const squat = member.getByRole("listitem").filter({ hasText: "Goblet squat" });
  await squat.getByLabel("Done").check();
  await expect(squat.getByText("Done", { exact: true }).first()).toBeVisible();
  await squat.getByLabel("Comment for your trainer").fill("Felt good");
  await squat.getByRole("button", { name: "Send comment" }).click();
  await expect(squat.getByRole("button", { name: "Comment sent." })).toBeVisible();
  await shot(member, "member-trainer-items");

  // The trainer sees what was done, and the comment.
  await trainer.reload();
  await expect(trainer.getByText("Done 1 · missed 0 · to do 2").first()).toBeVisible();
  await expect(trainer.getByText("Comment: Felt good")).toBeVisible();
  await shot(trainer, "trainer-one-trainee");
});
