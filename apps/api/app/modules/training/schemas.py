from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.training.content import BodyPart, ExerciseContent, Level, Muscle, Pattern, TemplateDay
from app.modules.training.content import Equipment as LibraryEquipment

Goal = Literal["lose_weight", "build_muscle", "general_fitness", "strength"]
Experience = Literal["new", "under_a_year", "over_a_year"]
Equipment = Literal["full_gym", "dumbbells", "none"]


class FitnessProfileIn(BaseModel):
    goal: Goal
    experience: Experience
    days_per_week: int = Field(ge=1, le=7)
    equipment: Equipment
    conditions: list[str] = Field(min_length=1, max_length=10)
    # B11: health answers are kept only with this separate consent.
    health_consent: bool = False


class FitnessProfileOut(BaseModel):
    goal: Goal
    experience: Experience
    days_per_week: int
    equipment: Equipment
    conditions: list[str]
    has_health_consent: bool
    # Part A: these answers get no automatic plan; the person is asked to see a doctor.
    needs_doctor: bool


class HealthConsentIn(BaseModel):
    is_given: bool


# --- Exercise library (EXL-1 to EXL-13) ----------------------------------------------------

Slug = Annotated[str, Field(pattern=r"^[a-z0-9-]+$", max_length=80)]


class ExerciseSummary(BaseModel):
    slug: str
    name: str
    body_part: BodyPart
    pattern: Pattern
    level: Level
    equipment: list[LibraryEquipment]
    unit: Literal["reps", "seconds"]
    muscles_main: list[Muscle]
    muscles_helper: list[Muscle]


class ExerciseDetail(BaseModel):
    slug: str
    version: int
    content: ExerciseContent
    similar: list[ExerciseSummary]


class ReviewExercise(BaseModel):
    slug: str
    status: Literal["waiting", "approved"]
    # EXL-9: a correction to an approved exercise, which people do not see yet.
    is_correction: bool
    version: int
    content: ExerciseContent


class TemplateOut(BaseModel):
    slug: str
    status: Literal["waiting", "approved"]
    name: str
    description: str
    days_per_week: int
    experience: list[Experience]
    days: list[TemplateDay]


class ReviewList(BaseModel):
    exercises: list[ReviewExercise]
    templates: list[TemplateOut]


class CorrectionIn(BaseModel):
    content: ExerciseContent


class LibraryChange(BaseModel):
    slug: str
    status: Literal["waiting", "approved"]
    is_correction: bool
    version: int


# --- Schedules (USR-10, USR-11, APP-7) -----------------------------------------------------


class ScheduleItemIn(BaseModel):
    exercise: Slug
    sets: int = Field(ge=1, le=10)
    reps: int | None = Field(default=None, ge=1, le=100)
    seconds: int | None = Field(default=None, ge=5, le=600)
    rest_s: int = Field(default=60, ge=0, le=600)

    @model_validator(mode="after")
    def reps_or_seconds(self) -> "ScheduleItemIn":
        if (self.reps is None) == (self.seconds is None):
            raise ValueError("give either reps or seconds")
        return self


class ScheduleDayIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    items: list[ScheduleItemIn] = Field(max_length=15)


class ScheduleIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    days: list[ScheduleDayIn] = Field(min_length=1, max_length=7)
    # The version this edit started from; 0 for a first schedule.
    version: int = Field(ge=0)
    # True when the person builds a schedule from scratch instead of editing one.
    is_own: bool = False


class FromTemplateIn(BaseModel):
    slug: Slug


class LogSet(BaseModel):
    exercise: Slug
    reps: int | None = Field(default=None, ge=0, le=200)
    seconds: int | None = Field(default=None, ge=0, le=3600)
    weight_g: int | None = Field(default=None, ge=0, le=500_000)


class NextStep(BaseModel):
    """Part A step 5: the small increase to try next time."""

    weight_g: int | None = None
    reps: int | None = None
    seconds: int | None = None


class ScheduleItemOut(BaseModel):
    exercise: str
    name: str
    sets: int
    reps: int | None
    seconds: int | None
    rest_s: int
    next: NextStep | None
    # The sets of this exercise in the latest workout that had it ("Last time").
    last: list[LogSet]


class ScheduleDayOut(BaseModel):
    name: str
    items: list[ScheduleItemOut]


class ScheduleOut(BaseModel):
    name: str
    source: Literal["suggested", "template", "own"]
    version: int
    # Part A step 5: sessions were missed lately, so this week should be lighter.
    easier_week: bool
    days: list[ScheduleDayOut]


# --- Workout logs and measurements (USR-12, APP-4) -----------------------------------------


class LogIn(BaseModel):
    performed_on: date
    day_name: str | None = Field(default=None, max_length=40)
    sets: list[LogSet] = Field(min_length=1, max_length=200)
    finished_at: datetime | None = None


class LogOut(BaseModel):
    id: UUID
    performed_on: date
    day_name: str | None
    sets: list[LogSet]
    finished_at: datetime | None


class MeasurementIn(BaseModel):
    weight_g: int | None = Field(default=None, ge=20_000, le=400_000)
    waist_mm: int | None = Field(default=None, ge=300, le=2500)
    chest_mm: int | None = Field(default=None, ge=300, le=2500)
    arm_mm: int | None = Field(default=None, ge=100, le=1000)
    hips_mm: int | None = Field(default=None, ge=300, le=2500)
    thigh_mm: int | None = Field(default=None, ge=200, le=1500)


class MeasurementOut(MeasurementIn):
    measured_on: date


# --- Stats (USR-13) ------------------------------------------------------------------------


class DoneOfPlanned(BaseModel):
    done: int
    planned: int


class SetNumbers(BaseModel):
    weight_g: int
    reps: int
    seconds: int


class ExerciseProgress(BaseModel):
    exercise: str
    name: str
    sessions: int
    best: SetNumbers
    latest: SetNumbers
    last_on: date


class WeightPoint(BaseModel):
    measured_on: date
    weight_g: int


class StatsOut(BaseModel):
    today: date
    week: DoneOfPlanned
    month: DoneOfPlanned
    streak_weeks: int
    exercises: list[ExerciseProgress]
    muscle_days: dict[str, int]
    weight: list[WeightPoint]
