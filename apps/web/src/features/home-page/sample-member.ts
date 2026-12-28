/** Made-up figures for the phone and the gym board on the public pages, which mark them
 * "Sample". Used nowhere else: signed-in screens show only what the server sends. */

export const TODAY = "2027-01-14"; // a Thursday
export const VISITED: ReadonlySet<string> = new Set(["2027-01-11", "2027-01-12", "2027-01-14"]);
export const PRODUCTIVITY_PERCENT = 78;

export const VISIT_FIGURES = { visits_this_month: 9, weekly_average: 4, streak_weeks: 6 };

const exercise = (slug: string, name: string, sets: number, reps: number) => ({
  exercise: slug,
  name,
  sets,
  reps,
  seconds: null,
  rest_s: 90,
});

export const WORKOUT = {
  name: "Legs and back",
  items: [
    exercise("barbell-back-squat", "Barbell back squat", 3, 8),
    exercise("lat-pulldown", "Lat pulldown", 3, 10),
    exercise("dumbbell-lunge", "Dumbbell lunge", 3, 12),
    exercise("seated-cable-row", "Seated cable row", 3, 10),
  ],
};
export const WEEK = { done: 2, planned: 3 };

export const PLAN = {
  status: "active",
  current_period: {
    plan_name: "3 months",
    price_paise: 250_000,
    balance_paise: 0,
    balance_due_on: null,
    starts_on: "2026-12-01",
    ends_on: "2027-02-28",
    days_left: 46,
    is_activated: true,
  },
  next_payment: null,
};

export const NEXT_PAYMENT = {
  amount_paise: 250_000,
  plan_name: "3 months",
  kind: "renewal" as const,
};

const payment = (id: string, paid_on: string, method: string) => ({
  id,
  paid_on,
  method,
  amount_paise: 250_000,
  refunded_paise: 0,
  status: "confirmed",
  invoice_id: id,
  receipt_number: `GY-${id}`,
});
export const PAYMENTS = [payment("214", "2026-12-01", "upi"), payment("102", "2026-09-01", "cash")];

export const DAY_AT_THE_GYM = {
  active_members: 128,
  collected_this_month_paise: 8_250_000,
  collected_today_paise: 500_000,
  due_members: 11,
  due_soon_days: 7,
  due_amount_paise: 2_750_000,
  overdue_paise: 750_000,
  overdue_members: 3,
  visits_today: 46,
};
