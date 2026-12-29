"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { t } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField, SelectField, TextField } from "@/components/ui/field";
import { Banner, FormError, StateView } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import { useSession } from "@/features/session/use-session";
import styles from "./trainers.module.css";

type Diet = components["schemas"]["Diet"];
type Plan = components["schemas"]["DietPlanOut"];
type Preferences = components["schemas"]["DietPreferences"];
type Meal = components["schemas"]["Meal"];
type MealName = Meal["meal"];
type FoodPreference = Preferences["food_preference"];

const MEALS: MealName[] = [
  "early_morning",
  "breakfast",
  "mid_morning",
  "lunch",
  "evening",
  "dinner",
  "before_bed",
];
const FOOD_PREFERENCES: FoodPreference[] = ["vegetarian", "eggetarian", "non_vegetarian", "vegan"];

function PreferencesText({ preferences }: { preferences: Preferences }) {
  return (
    <p className="muted">
      {t(`diet.food_${preferences.food_preference}`)}
      {preferences.allergies && ` · ${t("diet.allergies_line", { text: preferences.allergies })}`}
      {preferences.foods_avoided &&
        ` · ${t("diet.avoided_line", { text: preferences.foods_avoided })}`}
    </p>
  );
}

function PlanView({ plan }: { plan: Plan }) {
  return (
    <div className="stack">
      <p className="muted small">
        {t("diet.plan_by", {
          name: plan.trainer_name,
          date: formatDate(plan.created_at.slice(0, 10)),
        })}
      </p>
      <ul className={styles.list}>
        {plan.meals.map((meal) => (
          <li key={meal.meal} className={styles.row}>
            <strong>{t(`diet.meal_${meal.meal}`)}</strong>
            <span className={styles.rowMain}>
              <span>{meal.foods}</span>
              {meal.note && <span className="muted small">{meal.note}</span>}
            </span>
          </li>
        ))}
      </ul>
      {plan.note && <p>{plan.note}</p>}
    </div>
  );
}

/** Member side (APP-6): their food answers and the newest plan from their trainer. */
export function OwnDiet() {
  const { me, activeGym } = useSession();
  const isOn = activeGym?.features.diet_plans ?? false;
  const diet = useApi(async () => (isOn ? unwrap(await api.GET("/api/v1/me/diet")) : null), [isOn]);
  if (!isOn) return null;
  return (
    <StateView loadable={diet}>
      {(data) =>
        data ? (
          <OwnDietCard
            diet={data}
            hasHealthConsent={me.data?.consents.includes("health_data") ?? false}
            onSaved={() => {
              diet.reload();
              me.reload();
            }}
          />
        ) : null
      }
    </StateView>
  );
}

function OwnDietCard({
  diet,
  hasHealthConsent,
  onSaved,
}: {
  diet: Diet;
  hasHealthConsent: boolean;
  onSaved: () => void;
}) {
  const [values, setValues] = useState({
    food_preference: diet.preferences?.food_preference ?? "vegetarian",
    allergies: diet.preferences?.allergies ?? "",
    foods_avoided: diet.preferences?.foods_avoided ?? "",
  });
  const [isAgreed, setIsAgreed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  // B11: allergies are a health answer, kept only with that separate consent.
  const needsConsent = !hasHealthConsent && values.allergies.trim() !== "";

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const saved = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/me/diet-preferences", {
          body: {
            food_preference: values.food_preference,
            allergies: values.allergies.trim(),
            foods_avoided: values.foods_avoided.trim(),
            health_consent: isAgreed,
          },
        }),
      ),
    );
    if (saved) {
      setNotice(t("diet.saved"));
      onSaved();
    }
  }

  return (
    <Card className="stack">
      <h2>{t("diet.title")}</h2>
      {diet.plan ? <PlanView plan={diet.plan} /> : <p className="muted">{t("diet.no_plan")}</p>}
      <h3>{t("diet.preferences_title")}</h3>
      <p className="muted small">{t("diet.preferences_hint")}</p>
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <form className="grid-2" onSubmit={save} noValidate>
        <SelectField
          label={t("diet.food_preference")}
          value={values.food_preference}
          onChange={(e) =>
            setValues({ ...values, food_preference: e.target.value as FoodPreference })
          }
          options={FOOD_PREFERENCES.map((f) => ({ value: f, label: t(`diet.food_${f}`) }))}
        />
        <TextField
          label={t("diet.allergies")}
          value={values.allergies}
          onChange={(e) => setValues({ ...values, allergies: e.target.value })}
        />
        <TextField
          label={t("diet.foods_avoided")}
          value={values.foods_avoided}
          onChange={(e) => setValues({ ...values, foods_avoided: e.target.value })}
        />
        {needsConsent && (
          <CheckboxField
            label={t("diet.health_consent")}
            checked={isAgreed}
            onChange={(e) => setIsAgreed(e.target.checked)}
          />
        )}
        <div>
          <Button type="submit" disabled={isBusy}>
            {isBusy ? t("common.saving") : t("diet.save")}
          </Button>
        </div>
      </form>
    </Card>
  );
}

/** Trainer side (APP-6): the shared food answers, the last plan, and a new one meal by meal.
 * Empty meals are left out of what is sent. */
export function TraineeDietCard({
  engagementId,
  name,
  diet,
  onSaved,
}: {
  engagementId: string;
  name: string;
  diet: Diet;
  onSaved: () => void;
}) {
  const startFrom = Object.fromEntries(diet.plan?.meals.map((m) => [m.meal, m.foods]) ?? []);
  const [foods, setFoods] = useState<Record<string, string>>(startFrom);
  const [note, setNote] = useState(diet.plan?.note ?? "");
  const [notice, setNotice] = useState<string | null>(null);
  const { isBusy, error, run } = useFormAction();
  const meals = MEALS.filter((meal) => foods[meal]?.trim()).map((meal) => ({
    meal,
    foods: foods[meal].trim(),
  }));

  async function send(event: React.FormEvent) {
    event.preventDefault();
    const saved = await run(async () =>
      unwrap(
        await api.POST("/api/v1/engagements/{engagement_id}/diet-plans", {
          params: { path: { engagement_id: engagementId } },
          body: { meals, note: note.trim() || null },
        }),
      ),
    );
    if (saved) {
      setNotice(t("diet.sent", { name }));
      onSaved();
    }
  }

  return (
    <Card className="stack">
      <h2>{t("diet.trainer_title", { name })}</h2>
      {diet.preferences ? (
        <PreferencesText preferences={diet.preferences} />
      ) : (
        <p className="muted small">{t("diet.not_shared", { name })}</p>
      )}
      {diet.plan && (
        <>
          <h3>{t("diet.last_plan")}</h3>
          <PlanView plan={diet.plan} />
        </>
      )}
      {notice && <Banner tone="ok">{notice}</Banner>}
      <FormError error={error} />
      <form className="grid-2" onSubmit={send} noValidate>
        {MEALS.map((meal) => (
          <TextField
            key={meal}
            label={t(`diet.meal_${meal}`)}
            value={foods[meal] ?? ""}
            onChange={(e) => setFoods({ ...foods, [meal]: e.target.value })}
          />
        ))}
        <TextField
          label={t("diet.note")}
          multiline
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <div>
          <Button type="submit" variant="primary" disabled={isBusy || meals.length === 0}>
            {t("diet.send")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
