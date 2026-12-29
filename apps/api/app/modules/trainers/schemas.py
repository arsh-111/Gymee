from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

Share = Literal["training", "measurements", "health", "diet"]
Arrangement = Literal["none", "fixed", "share", "both"]


# --- Profiles (TRN-1, TRN-9) -----------------------------------------------------------


class TrainerIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    mobile: str = Field(min_length=10, max_length=20)
    speciality: str = Field(min_length=1, max_length=120)
    joined_on: date


class Certificate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    issuer: str = Field(min_length=1, max_length=120)
    expires_on: date | None = None


class TrainerPublic(BaseModel):
    id: UUID
    name: str
    speciality: str
    photo_url: str | None
    introduction: str | None
    experience_years: int | None
    languages: list[str]
    available_hours: str | None
    gender: str | None
    certificates: list[Certificate]


class TrainerOut(TrainerPublic):
    mobile: str
    joined_on: date
    pay_arrangement: Arrangement
    fixed_monthly_paise: int | None
    share_percent: int | None
    fee_paise: int | None
    fee_months: int | None
    upi_id: str | None
    status: Literal["invited", "profile_incomplete", "active", "left"]
    missing: list[str]
    emergency_name: str | None
    emergency_mobile: str | None
    trainees: int
    version: int


class TrainerAdded(BaseModel):
    trainer: TrainerOut
    link: str


class TrainerInvitation(BaseModel):
    link: str


class ProfileIn(BaseModel):
    version: int
    introduction: str | None = Field(default=None, max_length=600)
    experience_years: int | None = Field(default=None, ge=0, le=60)
    languages: list[str] | None = Field(default=None, max_length=10)
    available_hours: str | None = Field(default=None, max_length=200)
    gender: Literal["female", "male", "other"] | None = None
    emergency_name: str | None = Field(default=None, max_length=120)
    emergency_mobile: str | None = Field(default=None, max_length=20)
    certificates: list[Certificate] | None = Field(default=None, max_length=20)
    # TRN-4, TRN-5: the usual training fee and period, and the trainer's own UPI ID.
    fee_paise: int | None = Field(default=None, gt=0, le=10_000_000)
    fee_months: int | None = Field(default=None, ge=1, le=12)
    upi_id: str | None = Field(default=None, max_length=320)


class LeaveIn(BaseModel):
    move_to: UUID | None = None


class LeaveResult(BaseModel):
    ended: int
    moved: int


# --- Engagements (TRN-3, USR-14) -------------------------------------------------------


class PickableMember(BaseModel):
    member_id: UUID
    name: str
    has_account: bool
    state: Literal["proposed", "active"] | None


class ProposeIn(BaseModel):
    member_id: UUID


class SharesIn(BaseModel):
    shares: list[Share] = Field(max_length=4)


class EngagementOut(BaseModel):
    id: UUID
    status: Literal["proposed", "active", "declined", "ended"]
    shares: list[Share]
    proposed_at: datetime
    accepted_at: datetime | None
    ended_at: datetime | None
    end_reason: str | None
    version: int


class Progress(BaseModel):
    done: int
    missed: int
    to_do: int


FeeStatus = Literal["no_fee", "paid_up", "due_soon", "overdue"]


class TraineeRow(EngagementOut):
    member_id: UUID
    member_name: str
    progress: Progress | None
    fee_status: FeeStatus | None


class OwnEngagement(EngagementOut):
    trainer: TrainerPublic


# --- Assignments (TRN-10 to TRN-13, APP-5) ---------------------------------------------


class ExerciseTargets(BaseModel):
    exercise: str = Field(min_length=1, max_length=80)
    sets: int = Field(ge=1, le=20)
    reps: int | None = Field(default=None, ge=1, le=100)
    seconds: int | None = Field(default=None, ge=5, le=3600)
    weight_g: int | None = Field(default=None, ge=0, le=500_000)
    # 0 is Monday, as in Python's date.weekday().
    weekday: int = Field(ge=0, le=6)
    note: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def reps_or_seconds(self) -> Self:
        """TRN-10: an exercise is counted in repetitions or held for seconds, never both."""
        if (self.reps is None) == (self.seconds is None):
            raise ValueError("Give repetitions or seconds.")
        return self


class ExerciseItemIn(ExerciseTargets):
    kind: Literal["exercise"]


class TaskItemIn(BaseModel):
    kind: Literal["task"]
    title: str = Field(min_length=1, max_length=120)
    due_on: date
    note: str | None = Field(default=None, max_length=300)


class AssignIn(BaseModel):
    items: list[ExerciseItemIn | TaskItemIn] = Field(min_length=1, max_length=30)
    # TRN-13: also keep the exercises as a template with this name.
    save_as: str | None = Field(default=None, min_length=1, max_length=80)


class AssignmentOut(BaseModel):
    id: UUID
    engagement_id: UUID
    trainer_name: str
    kind: Literal["exercise", "task"]
    exercise: str | None
    exercise_name: str | None
    sets: int | None
    reps: int | None
    seconds: int | None
    weight_g: int | None
    title: str | None
    note: str | None
    due_on: date
    state: Literal["done", "missed", "to_do"]
    done_at: datetime | None
    comment: str | None


class AssignmentList(BaseModel):
    items: list[AssignmentOut]
    progress: Progress


class CheckIn(BaseModel):
    is_done: bool
    comment: str | None = Field(default=None, max_length=300)


class AssignmentTemplateItem(ExerciseTargets):
    exercise_name: str = ""


class AssignmentTemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    items: list[ExerciseTargets] = Field(min_length=1, max_length=30)


class AssignmentTemplateOut(BaseModel):
    id: UUID
    name: str
    items: list[AssignmentTemplateItem]
    updated_at: datetime


class AssignTemplateIn(BaseModel):
    engagement_ids: list[UUID] = Field(min_length=1, max_length=100)


class AssignTemplateResult(BaseModel):
    trainees: int
    items: int


# --- One trainee for their trainer (TRN-6 Release 1 part, TRN-12, USR-14) ---------------


class TraineeVisit(BaseModel):
    visit_on: date
    started_at: datetime
    ended_at: datetime | None
    minutes: int | None


class TraineeProductivity(BaseModel):
    percent: int | None
    visited_days: int
    open_days: int
    group: str | None


class TraineeAttendance(BaseModel):
    visits: list[TraineeVisit]
    productivity: TraineeProductivity


class SharedItem(BaseModel):
    exercise: str
    name: str
    sets: int
    reps: int | None
    seconds: int | None


class SharedDay(BaseModel):
    name: str
    items: list[SharedItem]


class SharedSchedule(BaseModel):
    name: str
    days: list[SharedDay]


class SharedCount(BaseModel):
    done: int
    planned: int


class SharedStats(BaseModel):
    week: SharedCount
    month: SharedCount
    streak_weeks: int


class SharedMeasurement(BaseModel):
    measured_on: date
    weight_g: int | None
    waist_mm: int | None
    chest_mm: int | None
    arm_mm: int | None
    hips_mm: int | None
    thigh_mm: int | None


class SharedProfile(BaseModel):
    goal: str
    experience: str
    days_per_week: int
    equipment: str
    conditions: list[str]
    needs_doctor: bool


class SharedOverview(BaseModel):
    """Only what the person shares (USR-14); None for what they keep to themselves."""

    schedule: SharedSchedule | None
    stats: SharedStats | None
    measurements: list[SharedMeasurement] | None
    profile: SharedProfile | None


# --- Training fees (TRN-2, TRN-4 to TRN-6, TRN-8, DSH-4) ----------------------------


class ArrangementIn(BaseModel):
    arrangement: Arrangement
    fixed_monthly_paise: int | None = Field(default=None, gt=0, le=100_000_000)
    share_percent: int | None = Field(default=None, ge=1, le=100)


class TraineeFeeIn(BaseModel):
    fee_paise: int = Field(gt=0, le=10_000_000)
    fee_months: int = Field(ge=1, le=12)
    starts_on: date | None = None


class TrainerPaymentIn(BaseModel):
    periods: int = Field(default=1, ge=1, le=12)
    method: Literal["cash", "upi"]
    reference: str | None = Field(default=None, max_length=60)
    paid_on: date
    idempotency_key: str = Field(min_length=8, max_length=80)


class VoidIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class TrainerPaymentOut(BaseModel):
    id: UUID
    amount_paise: int
    method: Literal["cash", "upi"]
    reference: str | None
    paid_on: date
    period_starts_on: date
    period_ends_on: date
    receipt_number: str
    is_voided: bool
    void_reason: str | None


class TrainingFee(BaseModel):
    engagement_id: UUID
    trainer_name: str
    fee_paise: int | None
    fee_months: int | None
    fee_starts_on: date | None
    next_due_on: date | None
    status: FeeStatus
    receiver: Literal["trainer", "gym"]
    upi_link: str | None
    payments: list[TrainerPaymentOut]


class TrainerCollection(BaseModel):
    trainer_id: UUID
    name: str
    arrangement: Arrangement
    receiver: Literal["trainer", "gym"]
    collected_paise: int
    payments: int
    gym_pays_paise: int


class Collections(BaseModel):
    month: date
    trainers: list[TrainerCollection]
    collected_paise: int
    gym_pays_paise: int


# --- Diet plans (APP-6) --------------------------------------------------------------


class DietPreferences(BaseModel):
    food_preference: Literal["vegetarian", "eggetarian", "non_vegetarian", "vegan"]
    allergies: str = Field(default="", max_length=300)
    foods_avoided: str = Field(default="", max_length=300)


class DietPreferencesIn(DietPreferences):
    # B11: allergies are kept only with the separate consent for health answers.
    health_consent: bool = False


class Meal(BaseModel):
    meal: Literal["early_morning", "breakfast", "mid_morning", "lunch", "evening", "dinner", "before_bed"]
    foods: str = Field(min_length=1, max_length=400)
    note: str | None = Field(default=None, max_length=200)


class DietPlanIn(BaseModel):
    meals: list[Meal] = Field(min_length=1, max_length=7)
    note: str | None = Field(default=None, max_length=600)


class DietPlanOut(BaseModel):
    id: UUID
    trainer_name: str
    meals: list[Meal]
    note: str | None
    created_at: datetime


class Diet(BaseModel):
    plan: DietPlanOut | None
    preferences: DietPreferences | None


class TraineeView(BaseModel):
    engagement: EngagementOut
    member_name: str
    # Gym data, for an active trainee only (Part A roles: attendance of own trainees).
    attendance: TraineeAttendance | None
    shared: SharedOverview | None
    assignments: AssignmentList | None
    fees: TrainingFee | None
    diet: Diet | None
