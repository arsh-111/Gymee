"""Weekly templates (USR-10, APP-7): days made of movement patterns. The schedule rules
fill each pattern with a reviewed exercise that suits the person's level, equipment and
injuries. Drafts until a trainer approves them, like exercises (EXL-8)."""

from typing import Any

PUSH = ["horizontal_push", "vertical_push", "chest_fly", "shoulder_raise", "triceps"]
PULL = ["vertical_pull", "horizontal_pull", "horizontal_pull", "shrug", "biceps"]
LEGS = ["squat", "hinge", "lunge", "leg_isolation", "calves", "core_flexion"]
UPPER = ["horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull", "biceps", "triceps"]
LOWER = ["squat", "hinge", "lunge", "glutes", "calves", "core_stability"]


def template(
    slug: str, name: str, description: str, experience: list[str], days: list[tuple[str, list[str]]]
) -> dict[str, Any]:
    return {
        "slug": slug,
        "content": {
            "name": name,
            "description": description,
            "days_per_week": len(days),
            "experience": experience,
            "days": [{"name": day, "slots": slots} for day, slots in days],
        },
    }


EVERYONE = ["new", "under_a_year", "over_a_year"]

TEMPLATES = [
    template(
        "full-body-1",
        "Full body, once a week",
        "One session that works every major muscle.",
        EVERYONE,
        [("Full body", ["squat", "hinge", "horizontal_push", "horizontal_pull", "vertical_push", "core_stability"])],
    ),
    template(
        "full-body-2",
        "Full body, twice a week",
        "Two different full-body sessions with at least a day between them.",
        EVERYONE,
        [
            ("Full body A", ["squat", "horizontal_push", "horizontal_pull", "glutes", "core_flexion"]),
            ("Full body B", ["hinge", "vertical_push", "vertical_pull", "lunge", "core_stability"]),
        ],
    ),
    template(
        "full-body-3",
        "Full body, three days",
        "Three full-body sessions a week: the classic start for the first year.",
        ["new", "under_a_year"],
        [
            ("Full body A", ["squat", "horizontal_push", "horizontal_pull", "core_stability"]),
            ("Full body B", ["hinge", "vertical_push", "vertical_pull", "lunge", "core_flexion"]),
            ("Full body C", ["squat", "horizontal_push", "horizontal_pull", "glutes", "core_rotation"]),
        ],
    ),
    template(
        "push-pull-legs-3",
        "Push, pull, legs",
        "Each session trains one group of muscles hard, for people training over a year.",
        ["over_a_year"],
        [("Push", PUSH), ("Pull", PULL), ("Legs", LEGS)],
    ),
    template(
        "upper-lower-4",
        "Upper and lower, four days",
        "Upper body and lower body each trained twice a week.",
        EVERYONE,
        [
            ("Upper A", UPPER),
            ("Lower A", LOWER),
            (
                "Upper B",
                ["vertical_push", "vertical_pull", "horizontal_push", "horizontal_pull", "shoulder_raise", "triceps"],
            ),
            ("Lower B", ["hinge", "squat", "leg_isolation", "glutes", "calves", "core_flexion"]),
        ],
    ),
    template(
        "push-pull-legs-upper-lower-5",
        "Push, pull, legs, upper, lower",
        "Five sessions: a push-pull-legs week finished with upper and lower days.",
        ["under_a_year", "over_a_year"],
        [("Push", PUSH), ("Pull", PULL), ("Legs", LEGS), ("Upper", UPPER), ("Lower", LOWER)],
    ),
    template(
        "push-pull-legs-6",
        "Push, pull, legs twice",
        "Six sessions for experienced people; keep one full rest day a week.",
        ["over_a_year"],
        [
            ("Push A", PUSH),
            ("Pull A", PULL),
            ("Legs A", LEGS),
            ("Push B", ["vertical_push", "horizontal_push", "chest_fly", "shoulder_raise", "triceps"]),
            ("Pull B", ["horizontal_pull", "vertical_pull", "shoulder_raise", "biceps", "core_rotation"]),
            ("Legs B", ["hinge", "squat", "lunge", "glutes", "calves", "core_stability"]),
        ],
    ),
]
