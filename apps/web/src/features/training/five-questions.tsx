"use client";

import { useState } from "react";
import type { components } from "@gymee/api-client";
import { api, unwrap } from "@/lib/api";
import { t } from "@/lib/i18n";
import { reloadTo } from "@/lib/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckboxField } from "@/components/ui/field";
import { PageHeader } from "@/components/ui/page-header";
import { Banner, FormError } from "@/components/ui/state-view";
import { useFormAction } from "@/features/auth/use-form-action";
import styles from "./training.module.css";

type Answers = components["schemas"]["FitnessProfileIn"];
type Saved = components["schemas"]["FitnessProfileOut"];

const GOALS = ["lose_weight", "build_muscle", "general_fitness", "strength"] as const;
const EXPERIENCE = ["new", "under_a_year", "over_a_year"] as const;
const DAYS = ["1", "2", "3", "4", "5", "6", "7"] as const;
const EQUIPMENT = ["full_gym", "dumbbells", "none"] as const;
const CONDITIONS = [
  "knee",
  "shoulder",
  "lower_back",
  "heart_condition",
  "recent_surgery",
  "pregnancy",
  "chest_pain",
  "other",
] as const;
// Either of these is the only answer; the server checks the same (training/rules.py).
const ALONE = ["none", "prefer_not_to_say"] as const;
const STEPS = 5;

/** USR-9, USR-10: the five questions, one per screen, so a schedule can be suggested.
 * Question 5 is health: kept only with the separate health consent (B11). */
export function FiveQuestions() {
  const [step, setStep] = useState(1);
  const [goal, setGoal] = useState<Answers["goal"] | "">("");
  const [experience, setExperience] = useState<Answers["experience"] | "">("");
  const [days, setDays] = useState("");
  const [equipment, setEquipment] = useState<Answers["equipment"] | "">("");
  const [conditions, setConditions] = useState<string[]>([]);
  const [hasHealthConsent, setHasHealthConsent] = useState(false);
  const [saved, setSaved] = useState<Saved | null>(null);
  const { isBusy, error, run } = useFormAction();
  const answered = [goal, experience, days, equipment, conditions.length > 0 ? "yes" : ""];

  function toggleCondition(value: string) {
    if ((ALONE as readonly string[]).includes(value)) return setConditions([value]);
    const rest = conditions.filter((item) => !(ALONE as readonly string[]).includes(item));
    setConditions(rest.includes(value) ? rest.filter((v) => v !== value) : [...rest, value]);
  }

  function changeConsent(isGiven: boolean) {
    setHasHealthConsent(isGiven);
    if (!isGiven) setConditions(["prefer_not_to_say"]);
  }

  async function save() {
    if (!goal || !experience || !equipment) return;
    const done = await run(async () =>
      unwrap(
        await api.PUT("/api/v1/training/profile", {
          body: {
            goal,
            experience,
            days_per_week: Number(days),
            equipment,
            conditions,
            health_consent: hasHealthConsent,
          },
        }),
      ),
    );
    if (!done) return;
    if (done.needs_doctor) setSaved(done);
    else reloadTo("/home");
  }

  if (saved) {
    return (
      <>
        <PageHeader title={t("questions.saved")} />
        <Card className="stack">
          <Banner tone="warn">{t("questions.see_doctor")}</Banner>
          <div>
            <Button variant="primary" onClick={() => reloadTo("/home")}>
              {t("questions.continue")}
            </Button>
          </div>
        </Card>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title={t("questions.title")}
        subtitle={t("questions.step", { step: String(step), total: String(STEPS) })}
      />
      <Card className="stack">
        {step === 1 && (
          <Choice
            legend={t("questions.goal")}
            name="goal"
            values={GOALS}
            chosen={goal}
            labelFor={(value) => t(`questions.goal_${value}`)}
            onChoose={(value) => setGoal(value)}
          />
        )}
        {step === 2 && (
          <Choice
            legend={t("questions.experience")}
            name="experience"
            values={EXPERIENCE}
            chosen={experience}
            labelFor={(value) => t(`questions.experience_${value}`)}
            onChoose={(value) => setExperience(value)}
          />
        )}
        {step === 3 && (
          <Choice
            legend={t("questions.days")}
            name="days"
            values={DAYS}
            chosen={days}
            labelFor={(value) => t("questions.days_value", { days: value })}
            onChoose={(value) => setDays(value)}
          />
        )}
        {step === 4 && (
          <Choice
            legend={t("questions.equipment")}
            name="equipment"
            values={EQUIPMENT}
            chosen={equipment}
            labelFor={(value) => t(`questions.equipment_${value}`)}
            onChoose={(value) => setEquipment(value)}
          />
        )}
        {step === 5 && (
          <>
            <CheckboxField
              label={t("questions.health_consent")}
              checked={hasHealthConsent}
              onChange={(e) => changeConsent(e.target.checked)}
            />
            <fieldset className={styles.choices}>
              <legend className={styles.legend}>{t("questions.conditions")}</legend>
              <p className="muted small">{t("questions.conditions_hint")}</p>
              {[...CONDITIONS, ...ALONE].map((value) => {
                const isLocked = !hasHealthConsent && value !== "prefer_not_to_say";
                return (
                  <label key={value} className={styles.choice}>
                    <input
                      type="checkbox"
                      checked={conditions.includes(value)}
                      disabled={isLocked}
                      onChange={() => toggleCondition(value)}
                    />
                    <span>{t(`questions.condition_${value}`)}</span>
                  </label>
                );
              })}
            </fieldset>
          </>
        )}
        <FormError error={error} />
        <div className="row">
          {step > 1 && (
            <Button variant="secondary" onClick={() => setStep(step - 1)} disabled={isBusy}>
              {t("questions.back")}
            </Button>
          )}
          {step < STEPS ? (
            <Button
              variant="primary"
              onClick={() => setStep(step + 1)}
              disabled={!answered[step - 1]}
            >
              {t("questions.next")}
            </Button>
          ) : (
            <Button
              variant="primary"
              onClick={() => void save()}
              disabled={isBusy || conditions.length === 0}
            >
              {isBusy ? t("common.saving") : t("questions.finish")}
            </Button>
          )}
        </div>
      </Card>
    </>
  );
}

function Choice<T extends string>({
  legend,
  name,
  values,
  chosen,
  labelFor,
  onChoose,
}: {
  legend: string;
  name: string;
  values: readonly T[];
  chosen: string;
  labelFor: (value: T) => string;
  onChoose: (value: T) => void;
}) {
  return (
    <fieldset className={styles.choices}>
      <legend className={styles.legend}>{legend}</legend>
      {values.map((value) => (
        <label key={value} className={styles.choice}>
          <input
            type="radio"
            name={name}
            value={value}
            checked={chosen === value}
            onChange={() => onChoose(value)}
          />
          <span>{labelFor(value)}</span>
        </label>
      ))}
    </fieldset>
  );
}
