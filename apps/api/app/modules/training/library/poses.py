"""Small helpers for writing exercises as data. Angles are degrees; see `content.py` for
what each joint's numbers mean. All poses are drafts until a trainer approves them (B10)."""

from collections.abc import Sequence
from typing import Any

Angles = float | Sequence[float]


def pose(**joints: Angles) -> dict[str, list[float]]:
    """A pose from joint angles. `shoulder=` sets both sides; `l_shoulder=` one side."""
    return {name: [float(v)] if isinstance(v, int | float) else [float(x) for x in v] for name, v in joints.items()}


def key(
    at: float,
    joints: dict[str, list[float]],
    *,
    pos: Sequence[float] | None = None,
    rot: Sequence[float] | None = None,
    lift: Sequence[float] | None = None,
) -> dict[str, Any]:
    made: dict[str, Any] = {"at": at, "pose": joints}
    if lift is not None:
        made["lift"] = [float(x) for x in lift]
    if pos is not None or rot is not None:
        made["root"] = {k: [float(x) for x in v] for k, v in (("pos", pos), ("rot", rot)) if v is not None}
    return made


def move(
    *keys: dict[str, Any],
    lock: str = "feet",
    ground: float | None = 0.0,
    floor: tuple[str, float] | None = None,
    tempo: float = 3.0,
    squeeze: float | None = 0.5,
    pos: Sequence[float] = (0.0, 0.95, 0.0),
    rot: Sequence[float] = (0.0, 0.0, 0.0),
    props: Sequence[dict[str, Any]] = (),
    view: Sequence[float] = (35.0, 10.0),
    close_view: Sequence[float] | None = None,
    plant_feet: bool | None = None,
    rhythm: str | None = None,
    plant_hand: tuple[str, float] | None = None,
) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if close_view is not None:
        extra["close_view"] = [float(x) for x in close_view]
    if plant_feet:
        extra["plant_feet"] = True
    if rhythm is not None:
        extra["rhythm"] = rhythm
    if plant_hand is not None:
        extra["plant_hand"] = {"side": plant_hand[0], "y": plant_hand[1]}
    return {
        **extra,
        "lock": lock,
        "ground": ground,
        "floor": {"points": floor[0], "y": floor[1]} if floor else None,
        "tempo_s": tempo,
        "squeeze_at": squeeze,
        "root": {"pos": [float(x) for x in pos], "rot": [float(x) for x in rot]},
        "keys": list(keys),
        "props": list(props),
        "view": [float(x) for x in view],
    }


def exercise(
    slug: str,
    name: str,
    *,
    part: str,
    pattern: str,
    level: str,
    equipment: Sequence[str],
    main: Sequence[str],
    helpers: Sequence[str] = (),
    stresses: Sequence[str] = (),
    steps: Sequence[str],
    feel: str,
    avoid: Sequence[str],
    watch: tuple[str, str],
    movement: dict[str, Any],
    unit: str = "reps",
) -> dict[str, Any]:
    return {
        "slug": slug,
        "content": {
            "name": name,
            "body_part": part,
            "pattern": pattern,
            "level": level,
            "equipment": list(equipment),
            "unit": unit,
            "muscles_main": list(main),
            "muscles_helper": list(helpers),
            "stresses": list(stresses),
            "steps": list(steps),
            "feel": feel,
            "avoid": list(avoid),
            "watch_part": watch[0],
            "watch_text": watch[1],
            "movement": movement,
        },
    }


# Standing tall, feet under the hips, toes slightly out, arms by the sides.
STAND = {"hip": [0.0, 4.0, 8.0]}
# Lying face up on a flat bench whose top is 0.44 m high, feet flat on the floor.
BENCH_LIE = {"hip": [-6.0, 12.0, 8.0], "knee": [84.0]}
BENCH_ROOT = (0.0, 0.55, 0.0)
FLAT_BENCH = {"kind": "bench", "pos": [0.0, 0.44, -0.45], "length": 1.2}
# Hands holding a bar across the upper back, elbows down and back.
BAR_ON_BACK = {"shoulder": [20.0, 30.0, -120.0], "elbow": [150.0, -60.0]}
# Arms crossed over a bar resting on the front of the shoulders, elbows high. Solved so each
# hand reaches the opposite shoulder; the figure's elbow cannot fold enough for a clean grip.
FRONT_RACK = {"shoulder": [90.0, -5.0, 90.0], "elbow": [115.0, 0.0]}
# Lying face up with knees bent and feet flat; the pelvis then sits 0.113 m off the floor.
LYING_BENT = {"hip": [50.0, 8.0, 0.0], "knee": [110.0], "ankle": [30.0]}
FLOOR_LIE_ROOT = (0.0, 0.113, 0.0)
# Sitting on a seat with thighs level and feet flat; the pelvis then sits 0.555 m up.
SEATED = {"hip": [90.0, 8.0, 0.0], "knee": [90.0]}
SEATED_ROOT = (0.0, 0.555, 0.0)
MAT = {"kind": "mat"}


def on_flat_bench(
    *keys: dict[str, Any],
    tempo: float = 3.2,
    squeeze: float | None = 0.0,
    props: Sequence[dict[str, Any]] = (),
    close_view: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Lying face up on a flat bench, feet on the floor (presses, flys, skull crushers)."""
    return move(
        *keys,
        lock="pelvis",
        ground=None,
        tempo=tempo,
        squeeze=squeeze,
        pos=BENCH_ROOT,
        rot=(-90, 0, 0),
        props=[*props, FLAT_BENCH],
        view=(68, 32),
        close_view=close_view,
    )


def on_floor(
    *keys: dict[str, Any],
    tempo: float = 3.0,
    squeeze: float | None = 0.5,
    view: Sequence[float] = (80, 15),
    floor: tuple[str, float] | None = None,
    close_view: Sequence[float] | None = None,
    rhythm: str | None = None,
) -> dict[str, Any]:
    """Lying face up on a mat with the pelvis held still (crunches, leg raises)."""
    return move(
        *keys,
        lock="pelvis",
        ground=None,
        floor=floor,
        tempo=tempo,
        squeeze=squeeze,
        pos=FLOOR_LIE_ROOT,
        rot=(-90, 0, 0),
        props=[MAT],
        view=view,
        close_view=close_view,
        rhythm=rhythm,
    )


def merge(*poses: dict[str, Any], **joints: Angles) -> dict[str, list[float]]:
    """Several partial poses together; later ones win."""
    made: dict[str, list[float]] = {}
    for part in poses:
        made.update({k: list(v) for k, v in part.items()})
    made.update(pose(**joints))
    return made
