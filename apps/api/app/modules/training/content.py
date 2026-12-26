"""The shape of library exercises and templates (B10: "seed data, checked by a schema").

The 3D player reads the same shape (`packages/exercise-3d/src/movement/movement.ts`). Checking it
here means a correction from the platform administrator (EXL-9) can never break the player.
"""

from itertools import pairwise
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BodyPart = Literal["chest", "back", "shoulders", "arms", "legs", "core", "cardio"]
Pattern = Literal[
    "squat",
    "hinge",
    "lunge",
    "leg_isolation",
    "calves",
    "glutes",
    "horizontal_push",
    "vertical_push",
    "chest_fly",
    "horizontal_pull",
    "vertical_pull",
    "shoulder_raise",
    "shrug",
    "biceps",
    "triceps",
    "core_flexion",
    "core_stability",
    "core_rotation",
    "cardio",
]
Level = Literal["beginner", "intermediate", "advanced"]
Equipment = Literal[
    "bodyweight", "barbell", "dumbbell", "kettlebell", "bench", "cable", "machine", "pullup_bar", "mat", "box"
]
Muscle = Literal[
    "chest",
    "front_delts",
    "side_delts",
    "rear_delts",
    "biceps",
    "triceps",
    "forearms",
    "traps",
    "upper_back",
    "lats",
    "lower_back",
    "abs",
    "obliques",
    "glutes",
    "hip_flexors",
    "quads",
    "hamstrings",
    "adductors",
    "abductors",
    "calves",
]
WatchPart = Literal[
    "lower_back", "upper_back", "neck", "shoulders", "elbows", "wrists", "hips", "knees", "ankles", "core"
]
# Part A: a stated injury leaves out exercises that load that joint.
Stress = Literal["knee", "shoulder", "lower_back"]

JOINT_SIZES = {
    "spine": 3,
    "chest": 3,
    "neck": 3,
    "shoulder": 3,
    "elbow": 2,
    "wrist": 1,
    "hip": 3,
    "knee": 1,
    "ankle": 1,
    "shrug": 1,
}
SIDED = {"shoulder", "elbow", "wrist", "hip", "knee", "ankle", "shrug"}

Vec3 = Annotated[list[float], Field(min_length=3, max_length=3)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RootPose(Strict):
    pos: Vec3 | None = None
    rot: Vec3 | None = None


class Key(Strict):
    at: float = Field(ge=0, lt=1)
    pose: dict[str, list[float]]
    root: RootPose | None = None
    # Moves the whole body after the hold is applied: the air time of a jump, in metres.
    lift: Vec3 | None = None

    @field_validator("pose")
    @classmethod
    def known_joints(cls, pose: dict[str, list[float]]) -> dict[str, list[float]]:
        for name, values in pose.items():
            side, _, joint = name.partition("_") if name[:2] in ("l_", "r_") else ("", "", name)
            if joint not in JOINT_SIZES or (side and joint not in SIDED):
                raise ValueError(f"unknown joint {name}")
            if not 1 <= len(values) <= JOINT_SIZES[joint]:
                raise ValueError(f"{name} takes up to {JOINT_SIZES[joint]} numbers")
            if any(abs(v) > 200 for v in values):
                raise ValueError(f"{name} angle out of range")
        return pose


Anchor = Literal["feet", "l_foot", "r_foot", "hands", "pelvis", "chest", "head"]


class Place(Strict):
    pos: Vec3 | None = None
    at: Anchor | None = None
    offset: Vec3 | None = None
    rot: Vec3 | None = None
    # Height set outright, such as a bench top at 0.42 m.
    y: float | None = Field(default=None, ge=0, le=3)


class HeldBarbell(Strict):
    kind: Literal["barbell"]
    hold: Literal["hands", "back", "front"]
    length: float | None = Field(default=None, ge=0.8, le=2.4)
    # "vertical": the bar only moves up and down over where it starts (a deadlift over the
    # middle of the foot); the arms reach for it.
    path: Literal["vertical"] | None = None
    # Half the distance between the hands on a bar carried on the back or front, metres.
    grip: float | None = Field(default=None, ge=0.15, le=0.6)


class HeldDumbbells(Strict):
    kind: Literal["dumbbells"]
    hold: Literal["hands"]


class HeldDumbbell(Strict):
    kind: Literal["dumbbell"]
    hold: Literal["chest", "r_hand", "l_hand", "hands"]


class HeldKettlebell(Strict):
    kind: Literal["kettlebell"]
    hold: Literal["hands"]


class Bench(Place):
    kind: Literal["bench"]
    incline: float | None = Field(default=None, ge=0, le=90)
    length: float | None = Field(default=None, ge=0.4, le=2)
    height: float | None = Field(default=None, ge=0.1, le=1)


class Box(Place):
    kind: Literal["box"]
    size: Vec3


class Bar(Place):
    kind: Literal["bar"]
    length: float | None = Field(default=None, ge=0.3, le=2.4)
    posts: bool | None = None


class Cable(Strict):
    kind: Literal["cable"]
    origin: Place = Field(alias="from")
    # An ankle cuff clips to "r_foot" or "l_foot" (cable kickbacks).
    to: Literal["hands", "r_hand", "l_hand", "r_foot", "l_foot"]

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Mat(Strict):
    kind: Literal["mat"]


MachineModel = Literal[
    "chest_press",
    "pec_deck",
    "hip_abduction",
    "hip_adduction",
    "preacher",
    "back_extension",
    "treadmill",
    "bike",
    "rower",
    "ab_wheel",
    "leg_press",
]


class Machine(Place):
    """A gym machine; its moving parts follow the body (the player's `machines.ts`)."""

    kind: Literal["machine"]
    model: MachineModel


class Pad(Strict):
    kind: Literal["pad"]
    follow: Literal["shins", "calves", "feet", "thighs"]
    size: Vec3


Prop = Annotated[
    HeldBarbell | HeldDumbbells | HeldDumbbell | HeldKettlebell | Bench | Box | Bar | Cable | Mat | Pad | Machine,
    Field(discriminator="kind"),
]


class Root(Strict):
    pos: Vec3 = [0.0, 0.95, 0.0]
    rot: Vec3 = [0.0, 0.0, 0.0]


class Floor(Strict):
    """Points kept on a surface by tipping the body about the locked point (push-up toes)."""

    points: Literal["feet", "knees", "upper_back", "hands"]
    y: float = Field(default=0.0, ge=0, le=1.5)


class PlantedHand(Strict):
    side: Literal["l", "r", "both"]
    y: float = Field(ge=0, le=1.5)


class Movement(Strict):
    lock: Literal["feet", "l_foot", "hands", "pelvis", "knees", "none"] = "feet"
    ground: float | None = 0.0
    floor: Floor | None = None
    tempo_s: float = Field(default=3.0, ge=0.5, le=12)
    # Where in the loop the main muscle is shortest; null for a held position (plank).
    squeeze_at: float | None = Field(default=0.5, ge=0, le=1)
    root: Root = Root()
    keys: list[Key] = Field(min_length=2, max_length=12)
    props: list[Prop] = []
    view: Annotated[list[float], Field(min_length=2, max_length=2)] = [35.0, 10.0]
    # The close-up's own camera direction, so the working muscle is clearly seen.
    close_view: Annotated[list[float], Field(min_length=2, max_length=2)] | None = None
    # Feet stay where the first pose puts them, the legs reaching for them (lying on a bench).
    plant_feet: bool | None = None
    # One hand rests on a bench or box at height y: it stays where the first pose puts it.
    plant_hand: PlantedHand | None = None
    # "rep" lifts and lowers with pauses; "cycle" repeats at an even pace; "hold" breathes.
    rhythm: Literal["rep", "cycle", "hold"] | None = None

    @model_validator(mode="after")
    def keys_in_order(self) -> "Movement":
        times = [key.at for key in self.keys]
        if times[0] != 0 or any(b <= a for a, b in pairwise(times)):
            raise ValueError("keys start at 0 and go forward in time")
        return self


class ExerciseContent(Strict):
    """Everything a person sees about one exercise (EXL-2 to EXL-4, EXL-11)."""

    name: str = Field(min_length=2, max_length=60)
    body_part: BodyPart
    pattern: Pattern
    level: Level
    equipment: list[Equipment] = Field(min_length=1, max_length=4)
    # 'seconds' for held positions and timed cardio; sets of reps otherwise.
    unit: Literal["reps", "seconds"] = "reps"
    muscles_main: list[Muscle] = Field(min_length=1, max_length=3)
    muscles_helper: list[Muscle] = Field(max_length=5)
    stresses: list[Stress] = Field(max_length=3)
    steps: list[Annotated[str, Field(min_length=3, max_length=200)]] = Field(min_length=2, max_length=8)
    feel: str = Field(min_length=3, max_length=200)
    avoid: list[Annotated[str, Field(min_length=3, max_length=200)]] = Field(min_length=1, max_length=5)
    watch_part: WatchPart
    watch_text: str = Field(min_length=3, max_length=80)
    movement: Movement


class TemplateDay(Strict):
    name: str = Field(min_length=2, max_length=40)
    slots: list[Pattern] = Field(min_length=2, max_length=10)


class TemplateContent(Strict):
    """A reviewed weekly template (USR-10, APP-7): days of movement patterns."""

    name: str = Field(min_length=2, max_length=60)
    description: str = Field(min_length=3, max_length=200)
    days_per_week: int = Field(ge=1, le=6)
    experience: list[Literal["new", "under_a_year", "over_a_year"]] = Field(min_length=1)
    days: list[TemplateDay] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def one_entry_per_day(self) -> "TemplateContent":
        if len(self.days) != self.days_per_week:
            raise ValueError("one day entry for each training day")
        return self
