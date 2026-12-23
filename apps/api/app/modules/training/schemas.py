from typing import Literal

from pydantic import BaseModel, Field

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
