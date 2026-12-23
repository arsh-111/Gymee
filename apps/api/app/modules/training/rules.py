"""The five questions, suggested schedules and progression (USR-10, Part A "How the training
schedule is suggested"). Pure rules: no database, no clock."""

from dataclasses import dataclass
from typing import Any

GOALS = ("lose_weight", "build_muscle", "general_fitness", "strength")
EXPERIENCE = ("new", "under_a_year", "over_a_year")
EQUIPMENT = ("full_gym", "dumbbells", "none")
CONDITIONS = (
    "knee",
    "shoulder",
    "lower_back",
    "heart_condition",
    "recent_surgery",
    "pregnancy",
    "chest_pain",
    "other",
)
# Answers that stand on their own and cannot be combined with a condition.
STANDALONE = ("none", "prefer_not_to_say")
# Part A: anyone reporting these is asked to see a doctor first and gets no automatic plan.
SEE_A_DOCTOR = frozenset({"heart_condition", "recent_surgery", "pregnancy", "chest_pain"})


def conditions_problem(conditions: list[str]) -> str | None:
    """Why this answer to question 5 cannot be saved, or None."""
    if not conditions:
        return "Choose at least one answer."
    if len(set(conditions)) != len(conditions):
        return "Choose each answer once."
    if any(c not in CONDITIONS + STANDALONE for c in conditions):
        return "Unknown answer."
    if len(conditions) > 1 and any(c in STANDALONE for c in conditions):
        return "'None' and 'Prefer not to say' are answered on their own."
    return None


def needs_doctor(conditions: list[str]) -> bool:
    return bool(SEE_A_DOCTOR.intersection(conditions))


def needs_health_consent(conditions: list[str]) -> bool:
    """B11: health answers need separate consent. Only "prefer not to say" tells us nothing."""
    return conditions != ["prefer_not_to_say"]


# --- Suggested schedules (Part A "How the training schedule is suggested") ---------------

LEVEL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2}
# Step 3: exercises that suit the experience level.
LEVELS_FOR = {
    "new": frozenset({"beginner"}),
    "under_a_year": frozenset({"beginner", "intermediate"}),
    "over_a_year": frozenset({"beginner", "intermediate", "advanced"}),
}
PREFERRED_LEVEL = {"new": "beginner", "under_a_year": "intermediate", "over_a_year": "intermediate"}
# Step 3: what each equipment answer makes available. None means a full gym: anything.
EQUIPMENT_FOR: dict[str, frozenset[str] | None] = {
    "full_gym": None,
    "dumbbells": frozenset({"dumbbell", "bodyweight", "mat"}),
    "none": frozenset({"bodyweight", "mat"}),
}
GYM_KIT = frozenset({"barbell", "dumbbell", "kettlebell", "cable", "machine"})
# Small, single-joint movements get a few more repetitions.
ISOLATION = frozenset(
    {"biceps", "triceps", "shoulder_raise", "chest_fly", "calves", "leg_isolation", "shrug", "core_flexion"}
)
MAX_TEMPLATE_DAYS = 6


@dataclass(frozen=True)
class LibraryItem:
    """What the schedule rules need to know about one approved exercise."""

    slug: str
    body_part: str
    pattern: str
    level: str
    equipment: tuple[str, ...]
    unit: str
    stresses: tuple[str, ...]


@dataclass(frozen=True)
class Answers:
    goal: str
    experience: str
    days_per_week: int
    equipment: str
    conditions: tuple[str, ...]


@dataclass(frozen=True)
class TemplateInfo:
    slug: str
    days_per_week: int
    experience: tuple[str, ...]


def is_suitable(item: LibraryItem, answers: Answers) -> bool:
    """Step 3: right level, equipment the person has, and no conflict with a stated injury."""
    available = EQUIPMENT_FOR[answers.equipment]
    return (
        item.level in LEVELS_FOR[answers.experience]
        and (available is None or set(item.equipment) <= available)
        and not set(item.stresses) & set(answers.conditions)
    )


def choose_template(templates: list[TemplateInfo], answers: Answers) -> TemplateInfo | None:
    """Step 2: the template with the most training days the person asked for, among those
    meant for their experience. Seven days get a six-day template: one day stays for rest."""
    wanted = min(answers.days_per_week, MAX_TEMPLATE_DAYS)
    fitting = [t for t in templates if answers.experience in t.experience and t.days_per_week <= wanted]
    return max(fitting, key=lambda t: (t.days_per_week, t.slug), default=None)


def prescription(answers: Answers, item: LibraryItem) -> dict[str, int | None]:
    """Step 3: sets, repetitions (or seconds for held positions and timed cardio) and rest,
    by goal and experience."""
    sets = 2 if answers.experience == "new" and answers.goal != "strength" else 3
    if answers.goal in ("strength", "build_muscle") and answers.experience == "over_a_year":
        sets = 4
    if item.unit == "seconds":
        seconds = {"new": 20, "under_a_year": 30, "over_a_year": 45}[answers.experience]
        return {"sets": 3, "reps": None, "seconds": seconds, "rest_s": 45}
    reps = {"strength": 6, "build_muscle": 10, "lose_weight": 12, "general_fitness": 10}[answers.goal]
    if answers.experience == "new":
        reps = max(reps, 10)
    if item.pattern in ISOLATION:
        reps += 2
    rest = {"strength": 150, "build_muscle": 90}.get(answers.goal, 60)
    return {"sets": sets, "reps": reps, "seconds": None, "rest_s": rest}


def _fits_slot(item: LibraryItem, slot: str) -> bool:
    if slot == "cardio":
        return item.pattern == "cardio" or item.body_part == "cardio"
    return item.pattern == slot and item.body_part != "cardio"


def _preference(item: LibraryItem, answers: Answers, uses: dict[str, int]) -> tuple[int, int, int, str]:
    """Least used this week first, then the person's own kit, then the usual level for
    their experience, then by name so the same answers always give the same schedule."""
    available = EQUIPMENT_FOR[answers.equipment]
    kit = GYM_KIT if available is None else available - {"bodyweight", "mat"}
    uses_kit = 1 if set(item.equipment) & kit else 0
    level_gap = abs(LEVEL_RANK[item.level] - LEVEL_RANK[PREFERRED_LEVEL[answers.experience]])
    return (uses.get(item.slug, 0), -uses_kit, level_gap, item.slug)


def fill_days(days: list[dict[str, Any]], items: list[LibraryItem], answers: Answers) -> list[dict[str, Any]]:
    """Step 3: put one suitable exercise in each slot of each day, spreading the choices
    over the week. A slot with no suitable exercise is left out (no pull-up bar, no pull).
    Losing weight adds a cardio slot to every day."""
    suitable = [item for item in items if is_suitable(item, answers)]
    uses: dict[str, int] = {}
    filled = []
    for day in days:
        slots = list(day["slots"]) + (["cardio"] if answers.goal == "lose_weight" else [])
        chosen: list[dict[str, Any]] = []
        for slot in slots:
            taken = {entry["exercise"] for entry in chosen}
            options = [item for item in suitable if _fits_slot(item, slot) and item.slug not in taken]
            if not options:
                continue
            pick = min(options, key=lambda item: _preference(item, answers, uses))
            uses[pick.slug] = uses.get(pick.slug, 0) + 1
            chosen.append({"exercise": pick.slug, **prescription(answers, pick)})
        filled.append({"name": day["name"], "items": chosen})
    return filled


# --- Progression (Part A step 5) ----------------------------------------------------------


@dataclass(frozen=True)
class Steps:
    weight_g: int
    reps: int
    seconds: int


def next_step(item: dict[str, Any], last_sets: list[dict[str, Any]], steps: Steps) -> dict[str, int] | None:
    """A small increase once every planned set of an exercise hit its target last time:
    more weight if it was loaded, otherwise more repetitions or seconds. None otherwise."""
    if len(last_sets) < item["sets"]:
        return None
    if item.get("seconds"):
        if all((s.get("seconds") or 0) >= item["seconds"] for s in last_sets):
            return {"seconds": item["seconds"] + steps.seconds}
        return None
    target = item.get("reps") or 0
    if not all((s.get("reps") or 0) >= target for s in last_sets):
        return None
    heaviest = max((s.get("weight_g") or 0) for s in last_sets)
    if heaviest > 0:
        return {"weight_g": heaviest + steps.weight_g}
    return {"reps": target + steps.reps}


def is_easier_week(planned_per_week: int, done_in_window: int, window_days: int, missed_limit: int) -> bool:
    """An easier week after missed sessions: planned sessions in the last days (up to 7),
    less those done, reaching the limit. A schedule younger than a week is judged on its
    own days only, so a new person is never told they missed sessions."""
    planned = planned_per_week * min(window_days, 7) // 7
    return planned - done_in_window >= missed_limit
