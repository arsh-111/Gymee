"""Cardio exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8).

The burpee moves the whole body between the floor and the air, so it holds nothing still
(`lock="none"`) and gives each key's pelvis position, solved so the feet and hands land
on the floor where they were.
"""

from app.modules.training.library.poses import exercise, key, merge, move, pose

JUMPING_JACK = exercise(
    "jumping-jack",
    "Jumping jack",
    part="cardio",
    pattern="cardio",
    level="beginner",
    equipment=["bodyweight"],
    unit="seconds",
    main=["side_delts"],
    helpers=["calves", "abductors"],
    stresses=["knee"],
    steps=[
        "Stand with feet together and arms by your sides.",
        "Jump your feet out wide while swinging your arms overhead.",
        "Jump back to the start and keep a steady rhythm.",
    ],
    feel="Your legs and shoulders, and your heart rate rising.",
    avoid=["Landing on your heels.", "Locking your knees when you land."],
    watch=("knees", "Knees: soft landing, slightly bent."),
    movement=move(
        key(0, pose(hip=(0, 2, 6), shoulder=(0, 8, 0), knee=6)),
        key(0.5, pose(hip=(0, 20, 12), shoulder=(0, 165, 0), elbow=(10, 0), knee=8)),
        tempo=1.2,
        view=(20, 6),
        rhythm="cycle",
    ),
)

PUSH_UP_TOP = pose(shoulder=(62, 14, 0), elbow=(4, 90))

MOUNTAIN_CLIMBER = exercise(
    "mountain-climber",
    "Mountain climber",
    part="cardio",
    pattern="cardio",
    level="intermediate",
    equipment=["bodyweight"],
    unit="seconds",
    main=["abs"],
    helpers=["hip_flexors", "quads", "front_delts"],
    stresses=["shoulder"],
    steps=[
        "Start at the top of a push-up with hands under your shoulders.",
        "Drive one knee toward your chest, then switch legs quickly.",
        "Keep your hips low and your back flat the whole time.",
    ],
    feel="Your stomach and shoulders, and your heart rate rising.",
    avoid=["Hips bouncing up high.", "Hands creeping forward.", "Holding your breath."],
    watch=("shoulders", "Front shoulders: shoulders over your hands."),
    movement=move(
        key(0, merge(PUSH_UP_TOP, l_hip=(120, 6, 0), l_knee=145, l_ankle=40)),
        key(0.25, PUSH_UP_TOP),
        key(0.5, merge(PUSH_UP_TOP, r_hip=(120, 6, 0), r_knee=145, r_ankle=40)),
        key(0.75, PUSH_UP_TOP),
        lock="hands",
        ground=0.02,
        floor=("feet", 0.0),
        tempo=1.2,
        squeeze=None,
        pos=(0.0, 0.45, 0.0),
        rot=(62, 0, 0),
        view=(80, 18),
        rhythm="cycle",
    ),
)

BURPEE_STAND = pose(hip=(0, 4, 8), shoulder=(0, 8, 0))
BURPEE_SQUAT = pose(spine=(15, 0, 0), hip=(145, 18, 15), knee=150, ankle=-25, shoulder=(58, 10, 0), elbow=(4, 0))
BURPEE_PLANK = pose(hip=(0, 4, 6), knee=0, ankle=0, shoulder=(72, 12, 0), elbow=(4, 0))
BURPEE_JUMP = pose(hip=(0, 4, 8), ankle=30, shoulder=(170, 15, 0), elbow=(6, 0))

BURPEE = exercise(
    "burpee",
    "Burpee",
    part="cardio",
    pattern="cardio",
    level="intermediate",
    equipment=["bodyweight"],
    main=["quads"],
    helpers=["chest", "abs", "glutes"],
    stresses=["knee", "shoulder"],
    steps=[
        "Stand with feet shoulder-width apart.",
        "Squat down and put your hands on the floor in front of your feet.",
        "Jump your feet back into the top of a push-up.",
        "Jump your feet back in toward your hands.",
        "Stand and jump up, reaching your arms overhead.",
    ],
    feel="Your whole body, and your heart rate climbing fast.",
    avoid=["Letting your hips sag in the plank.", "Landing stiff-legged.", "Rounding your back as you squat."],
    watch=("lower_back", "Lower back: don't let your hips sag."),
    movement=move(
        key(0, BURPEE_STAND, pos=(0.0, 0.993, 0.0), rot=(0, 0, 0)),
        key(0.18, BURPEE_SQUAT, pos=(0.0, 0.346, -0.074), rot=(40, 0, 0)),
        key(0.38, BURPEE_PLANK, pos=(0.0, 0.489, -0.123), rot=(72, 0, 0)),
        key(0.56, BURPEE_SQUAT, pos=(0.0, 0.346, -0.074), rot=(40, 0, 0)),
        key(0.76, BURPEE_JUMP, pos=(0.0, 0.993, 0.0), rot=(0, 0, 0), lift=(0, 0.3, 0)),
        lock="none",
        ground=None,
        tempo=3.2,
        squeeze=None,
        view=(80, 12),
        rhythm="cycle",
    ),
)

KNEE_UP_LEFT = pose(
    l_hip=(85, 6, 0),
    l_knee=95,
    l_ankle=20,
    r_hip=(-5, 6, 0),
    r_knee=8,
    r_ankle=15,
    l_shoulder=(-30, 8, 0),
    r_shoulder=(50, 8, 0),
    elbow=(90, 0),
)
KNEE_UP_RIGHT = pose(
    r_hip=(85, 6, 0),
    r_knee=95,
    r_ankle=20,
    l_hip=(-5, 6, 0),
    l_knee=8,
    l_ankle=15,
    r_shoulder=(-30, 8, 0),
    l_shoulder=(50, 8, 0),
    elbow=(90, 0),
)
FEET_PASSING = pose(hip=(10, 6, 0), knee=15, ankle=15, shoulder=(10, 8, 0), elbow=(90, 0))

HIGH_KNEES = exercise(
    "high-knees",
    "High knees",
    part="cardio",
    pattern="cardio",
    level="beginner",
    equipment=["bodyweight"],
    unit="seconds",
    main=["hip_flexors", "quads"],
    helpers=["calves", "abs"],
    stresses=["knee"],
    steps=[
        "Stand tall with feet hip-width apart.",
        "Run on the spot, driving each knee up to hip height.",
        "Pump your arms and land lightly on the balls of your feet.",
    ],
    feel="The front of your hips and thighs, and your heart rate rising.",
    avoid=["Leaning back.", "Landing flat-footed and heavy.", "Letting your knees stay low."],
    watch=("core", "Stand tall; knees up, not body down."),
    movement=move(
        key(0, KNEE_UP_LEFT),
        key(0.25, FEET_PASSING, lift=(0, 0.04, 0)),
        key(0.5, KNEE_UP_RIGHT),
        key(0.75, FEET_PASSING, lift=(0, 0.04, 0)),
        lock="none",
        ground=0.0,
        tempo=0.9,
        squeeze=None,
        view=(70, 8),
        rhythm="cycle",
    ),
)

KETTLEBELL_SWING = exercise(
    "kettlebell-swing",
    "Kettlebell swing",
    part="cardio",
    pattern="hinge",
    level="intermediate",
    equipment=["kettlebell"],
    main=["glutes"],
    helpers=["hamstrings", "lower_back"],
    stresses=["lower_back"],
    steps=[
        "Stand with feet a little wider than your hips, holding the kettlebell with both hands.",
        "Hinge at your hips and swing the bell back between your legs.",
        "Snap your hips forward to swing it up to chest height, arms relaxed.",
        "Let it fall back between your legs and hinge into the next swing.",
    ],
    feel="Your glutes and the backs of your thighs, and your heart rate rising.",
    avoid=["Lifting the bell with your arms.", "Squatting instead of hinging.", "Rounding your back."],
    watch=("lower_back", "Lower back: keep it flat."),
    movement=move(
        key(
            0,
            pose(spine=(5, 0, 0), hip=(75, 14, 12), knee=25, ankle=-5, shoulder=(30, -8, 0), elbow=(2, 0)),
            rot=(55, 0, 0),
        ),
        key(0.5, pose(hip=(0, 14, 12), knee=4, ankle=-4, shoulder=(90, -8, 0), elbow=(2, 0)), rot=(0, 0, 0)),
        tempo=1.6,
        props=[{"kind": "kettlebell", "hold": "hands"}],
        view=(80, 10),
    ),
)

JUMP_SQUAT = exercise(
    "jump-squat",
    "Jump squat",
    part="cardio",
    pattern="squat",
    level="intermediate",
    equipment=["bodyweight"],
    main=["quads", "glutes"],
    helpers=["calves"],
    stresses=["knee"],
    steps=[
        "Stand with feet shoulder-width apart.",
        "Squat down, swinging your arms back.",
        "Jump straight up as high as you can, arms reaching up.",
        "Land softly with bent knees and go straight into the next squat.",
    ],
    feel="Your thighs and glutes, and your heart rate rising.",
    avoid=["Landing with straight legs.", "Knees caving in on landing.", "Pausing too long between jumps."],
    watch=("knees", "Soft knees on landing, over your toes."),
    movement=move(
        key(
            0,
            pose(spine=(20, 0, 0), hip=(105, 15, 15), knee=115, ankle=-25, shoulder=(-30, 10, 0), elbow=(10, 0)),
            rot=(15, 0, 0),
        ),
        key(
            0.4,
            pose(hip=(0, 8, 12), knee=2, ankle=35, shoulder=(150, 15, 0), elbow=(10, 0)),
            rot=(0, 0, 0),
            lift=(0, 0.3, 0),
        ),
        key(0.6, pose(hip=(20, 10, 12), knee=30, ankle=-10, shoulder=(40, 10, 0), elbow=(20, 0)), rot=(0, 0, 0)),
        tempo=1.8,
        squeeze=0.4,
        view=(75, 8),
    ),
)

DUMBBELL_THRUSTER = exercise(
    "dumbbell-thruster",
    "Dumbbell thruster",
    part="cardio",
    pattern="squat",
    level="intermediate",
    equipment=["dumbbell"],
    main=["quads", "front_delts"],
    helpers=["glutes", "triceps", "side_delts"],
    stresses=["knee", "shoulder"],
    steps=[
        "Stand holding a dumbbell at each shoulder, palms facing in.",
        "Squat down until your thighs are about level, chest up.",
        "Drive up out of the squat and use that push to press the weights overhead.",
        "Bring the weights back to your shoulders as you sink into the next squat.",
    ],
    feel="Your thighs and shoulders, and your heart rate rising.",
    avoid=["Pressing before you stand up.", "Letting your elbows drop in the squat.", "Arching your back overhead."],
    watch=("lower_back", "Ribs down when the weights are overhead."),
    movement=move(
        key(
            0,
            pose(spine=(15, 0, 0), hip=(110, 15, 15), knee=125, ankle=-27, shoulder=(40, 20, 0), elbow=(145, 0)),
            rot=(12, 0, 0),
        ),
        key(0.5, pose(hip=(0, 10, 12), knee=2, ankle=-2, shoulder=(172, 15, 0), elbow=(6, 0)), rot=(0, 0, 0)),
        tempo=2.4,
        props=[{"kind": "dumbbells", "hold": "hands"}],
        view=(55, 8),
    ),
)

CARDIO = [
    JUMPING_JACK,
    MOUNTAIN_CLIMBER,
    BURPEE,
    HIGH_KNEES,
    KETTLEBELL_SWING,
    JUMP_SQUAT,
    DUMBBELL_THRUSTER,
]
