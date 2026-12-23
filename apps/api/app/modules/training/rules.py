"""The five questions (USR-10, Part A "How the training schedule is suggested"). Pure rules."""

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
