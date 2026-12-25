"""Core exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8)."""

from app.modules.training.library.poses import LYING_BENT, MAT, exercise, key, merge, move, on_floor, pose

CRUNCH = exercise(
    "crunch",
    "Crunch",
    part="core",
    pattern="core_flexion",
    level="beginner",
    equipment=["mat"],
    main=["abs"],
    helpers=[],
    steps=[
        "Lie on your back with knees bent, feet flat and arms reaching toward your knees.",
        "Breathe out and curl your head and shoulders off the floor, sliding your hands up your thighs.",
        "Pause, then lower slowly without resting your head.",
    ],
    feel="The front of your stomach.",
    avoid=["Pulling on your neck.", "Swinging up with momentum.", "Lifting your lower back off the floor."],
    watch=("neck", "Neck: relaxed, don't pull it."),
    movement=on_floor(
        key(0, merge(LYING_BENT, shoulder=(25, 12, 0), elbow=(8, 0))),
        key(
            0.5,
            merge(LYING_BENT, shoulder=(40, 12, 0), elbow=(8, 0), spine=(22, 0, 0), chest=(14, 0, 0), neck=(15, 0, 0)),
        ),
        tempo=2.6,
    ),
)

REVERSE_CRUNCH = exercise(
    "reverse-crunch",
    "Reverse crunch",
    part="core",
    pattern="core_flexion",
    level="intermediate",
    equipment=["mat"],
    main=["abs"],
    helpers=["hip_flexors"],
    stresses=["lower_back"],
    steps=[
        "Lie on your back with arms by your sides and knees bent above your hips.",
        "Curl your hips off the floor, bringing your knees toward your chest.",
        "Lower your hips slowly back to the floor.",
    ],
    feel="The lower part of your stomach.",
    avoid=["Swinging your legs to get up.", "Pushing hard with your hands.", "Dropping your hips back down."],
    watch=("lower_back", "Roll up and down one bone at a time."),
    movement=on_floor(
        key(0, pose(hip=(90, 6, 0), knee=90, ankle=20, shoulder=(5, 15, 0))),
        key(
            0.5,
            pose(hip=(110, 6, 0), knee=100, ankle=20, spine=(25, 0, 0), shoulder=(5, 15, 0)),
            pos=(0.0, 0.15, 0.0),
            rot=(-115, 0, 0),
        ),
        tempo=2.8,
        floor=("upper_back", 0.0),
    ),
)

PLANK = exercise(
    "plank",
    "Plank",
    part="core",
    pattern="core_stability",
    level="beginner",
    equipment=["mat"],
    unit="seconds",
    main=["abs"],
    helpers=["lower_back", "glutes"],
    steps=[
        "Rest on your forearms with elbows under your shoulders.",
        "Step your feet back and lift your body into a straight line.",
        "Squeeze your glutes and stomach and breathe steadily for the set time.",
    ],
    feel="Your stomach, working to keep you straight.",
    avoid=["Hips sagging.", "Holding your breath.", "Looking up and straining your neck."],
    watch=("lower_back", "Lower back: flat, don't let it sag."),
    movement=move(
        key(0, pose(shoulder=(77, 8, 0), elbow=(90, 90), spine=(0, 0, 0))),
        key(0.5, pose(shoulder=(77, 8, 0), elbow=(90, 90), spine=(2, 0, 0))),
        lock="hands",
        ground=0.02,
        floor=("feet", 0.0),
        tempo=4.0,
        squeeze=None,
        pos=(0.0, 0.35, 0.0),
        rot=(77, 0, 0),
        props=[MAT],
        view=(80, 18),
    ),
)

SIDE_PLANK_HOLD = pose(r_shoulder=(0, 74, 0), r_elbow=(90, 0), l_shoulder=(0, 105, 0), l_elbow=(4, 0))

SIDE_PLANK = exercise(
    "side-plank",
    "Side plank",
    part="core",
    pattern="core_stability",
    level="intermediate",
    equipment=["mat"],
    unit="seconds",
    main=["obliques"],
    helpers=["abs", "glutes", "side_delts"],
    stresses=["shoulder"],
    steps=[
        "Lie on your side with your elbow under your shoulder and feet stacked.",
        "Lift your hips so your body is straight from head to feet.",
        "Reach your top arm to the ceiling and breathe steadily for the set time.",
        "Lower slowly, then switch sides.",
    ],
    feel="The side of your stomach nearest the floor.",
    avoid=["Hips dropping toward the floor.", "Rolling forward or back.", "Elbow away from under your shoulder."],
    watch=("hips", "Hips high, body in one line."),
    movement=move(
        key(0, SIDE_PLANK_HOLD),
        key(0.5, merge(SIDE_PLANK_HOLD, spine=(0, -3, 0))),
        lock="pelvis",
        ground=None,
        tempo=4.0,
        squeeze=None,
        pos=(0.0, 0.36, 0.0),
        rot=(0, 0, 74),
        view=(5, 10),
    ),
)

DEAD_BUG_START = pose(shoulder=(90, 10, 0), elbow=(4, 0), hip=(90, 6, 0), knee=90)

DEAD_BUG = exercise(
    "dead-bug",
    "Dead bug",
    part="core",
    pattern="core_stability",
    level="beginner",
    equipment=["mat"],
    main=["abs"],
    helpers=["hip_flexors"],
    steps=[
        "Lie on your back with arms pointing at the ceiling and knees bent above your hips.",
        "Press your lower back into the floor.",
        "Slowly stretch one arm overhead and the opposite leg out straight, just above the floor.",
        "Bring them back and repeat with the other arm and leg.",
    ],
    feel="Deep in your stomach, holding your back flat.",
    avoid=["Lower back arching off the floor.", "Moving fast.", "Holding your breath."],
    watch=("lower_back", "Lower back: pressed into the floor."),
    movement=on_floor(
        key(0, DEAD_BUG_START),
        key(0.25, merge(DEAD_BUG_START, l_shoulder=(170, 10, 0), r_hip=(12, 6, 0), r_knee=5)),
        key(0.5, DEAD_BUG_START),
        key(0.75, merge(DEAD_BUG_START, r_shoulder=(170, 10, 0), l_hip=(12, 6, 0), l_knee=5)),
        tempo=4.0,
        squeeze=None,
        view=(70, 25),
        rhythm="cycle",
    ),
)

ON_ALL_FOURS = pose(hip=(73, 6, 0), knee=90, ankle=80, shoulder=(73, 8, 0), elbow=(4, 0))

BIRD_DOG = exercise(
    "bird-dog",
    "Bird dog",
    part="core",
    pattern="core_stability",
    level="beginner",
    equipment=["mat"],
    main=["lower_back"],
    helpers=["glutes", "abs"],
    steps=[
        "Kneel on all fours, hands under your shoulders and knees under your hips.",
        "Stretch one arm forward and the opposite leg back until both are level with your body.",
        "Hold for a breath without letting your hips tip.",
        "Return to all fours and switch sides.",
    ],
    feel="Your lower back, glutes and stomach working together.",
    avoid=["Lifting your leg higher than your hip.", "Twisting your hips open.", "Rushing."],
    watch=("core", "Stomach: tight, hips stay level."),
    movement=move(
        key(0, ON_ALL_FOURS),
        key(0.25, merge(ON_ALL_FOURS, r_shoulder=(163, 8, 0), l_hip=(-17, 6, 0), l_knee=0, l_ankle=20)),
        key(0.5, ON_ALL_FOURS),
        key(0.75, merge(ON_ALL_FOURS, l_shoulder=(163, 8, 0), r_hip=(-17, 6, 0), r_knee=0, r_ankle=20)),
        lock="pelvis",
        ground=None,
        tempo=4.4,
        squeeze=None,
        pos=(0.0, 0.5, 0.0),
        rot=(73, 0, 0),
        props=[MAT],
        view=(80, 15),
        rhythm="cycle",
    ),
)

LEG_RAISE = exercise(
    "leg-raise",
    "Lying leg raise",
    part="core",
    pattern="core_flexion",
    level="intermediate",
    equipment=["mat"],
    main=["abs"],
    helpers=["hip_flexors"],
    stresses=["lower_back"],
    steps=[
        "Lie on your back with legs straight and arms by your sides.",
        "Press your lower back into the floor.",
        "Keeping your legs straight, raise them until they point at the ceiling.",
        "Lower them slowly, stopping just above the floor.",
    ],
    feel="The lower part of your stomach.",
    avoid=["Lower back arching as your legs come down.", "Swinging your legs.", "Resting them on the floor."],
    watch=("lower_back", "Lower back: pressed into the floor."),
    movement=on_floor(
        key(0, pose(hip=(5, 4, 0), ankle=20, shoulder=(5, 15, 0))),
        key(0.5, pose(hip=(85, 4, 0), knee=5, ankle=20, shoulder=(5, 15, 0))),
        tempo=3.4,
    ),
)

HANG = {"shoulder": [4.0, 158.0, 0.0], "elbow": [4.0, -80.0]}

HANGING_KNEE_RAISE = exercise(
    "hanging-knee-raise",
    "Hanging knee raise",
    part="core",
    pattern="core_flexion",
    level="intermediate",
    equipment=["pullup_bar"],
    main=["abs"],
    helpers=["hip_flexors", "forearms"],
    stresses=["shoulder"],
    steps=[
        "Hang from a pull-up bar with straight arms.",
        "Pull your shoulders down slightly so you are not hanging loose.",
        "Bring your knees up toward your chest, curling your hips.",
        "Lower your legs slowly without swinging.",
    ],
    feel="Your lower stomach.",
    avoid=["Swinging to get your knees up.", "Dropping your legs fast.", "Leaning back as you lift."],
    watch=("upper_back", "Lats: tight, so you don't swing."),
    movement=move(
        key(0, merge(HANG, hip=(5, 0, 0), knee=10, ankle=20)),
        key(0.5, merge(HANG, hip=(100, 0, 0), knee=100, ankle=20, spine=(15, 0, 0))),
        lock="hands",
        ground=None,
        tempo=3.0,
        pos=(0.0, 1.15, 0.0),
        props=[{"kind": "bar", "at": "hands", "length": 1.3}],
        view=(75, 8),
    ),
)

TWIST_SIT = pose(hip=(100, 8, 0), knee=100, shoulder=(55, -15, 0), elbow=(70, 0))

RUSSIAN_TWIST = exercise(
    "russian-twist",
    "Russian twist",
    part="core",
    pattern="core_rotation",
    level="intermediate",
    equipment=["mat"],
    main=["obliques"],
    helpers=["abs", "hip_flexors"],
    stresses=["lower_back"],
    steps=[
        "Sit with knees bent and heels on the floor, then lean back until you feel your stomach work.",
        "Hold your hands together in front of your chest.",
        "Turn your shoulders to one side, then the other, keeping your hips still.",
    ],
    feel="The sides of your stomach.",
    avoid=["Rounding your back.", "Swinging only your arms.", "Twisting faster than you can control."],
    watch=("lower_back", "Chest up; turn from the ribs."),
    movement=move(
        key(0, TWIST_SIT),
        key(0.25, merge(TWIST_SIT, spine=(0, 0, 28), chest=(0, 0, 14))),
        key(0.5, TWIST_SIT),
        key(0.75, merge(TWIST_SIT, spine=(0, 0, -28), chest=(0, 0, -14))),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        squeeze=None,
        pos=(0.0, 0.126, 0.0),
        rot=(-40, 0, 0),
        props=[MAT],
        view=(20, 20),
        rhythm="cycle",
    ),
)

BIKE = pose(spine=(22, 0, 0), chest=(10, 0, 0), shoulder=(140, 65, 0), elbow=(125, 0))

BICYCLE_CRUNCH = exercise(
    "bicycle-crunch",
    "Bicycle crunch",
    part="core",
    pattern="core_rotation",
    level="intermediate",
    equipment=["mat"],
    main=["obliques", "abs"],
    helpers=["hip_flexors"],
    steps=[
        "Lie on your back with hands lightly behind your head and shoulders off the floor.",
        "Bring one knee in while you stretch the other leg out.",
        "Turn your opposite elbow toward the bent knee.",
        "Switch sides in a slow pedalling motion.",
    ],
    feel="The sides and front of your stomach.",
    avoid=["Pulling your head with your hands.", "Pedalling too fast.", "Letting your lower back arch."],
    watch=("neck", "Hands only support your head; do not pull."),
    movement=on_floor(
        key(0, merge(BIKE, hip=(55, 6, 0), knee=50)),
        key(0.25, merge(BIKE, spine=(22, 0, 25), l_hip=(100, 6, 0), l_knee=95, r_hip=(15, 6, 0), r_knee=8)),
        key(0.5, merge(BIKE, hip=(55, 6, 0), knee=50)),
        key(0.75, merge(BIKE, spine=(22, 0, -25), r_hip=(100, 6, 0), r_knee=95, l_hip=(15, 6, 0), l_knee=8)),
        tempo=2.4,
        squeeze=None,
        view=(60, 30),
        rhythm="cycle",
    ),
)

CABLE_CRUNCH = exercise(
    "cable-crunch",
    "Cable crunch",
    part="core",
    pattern="core_flexion",
    level="intermediate",
    equipment=["cable"],
    main=["abs"],
    helpers=[],
    steps=[
        "Kneel facing a high pulley and hold the rope beside your head.",
        "Keep your hips still and curl your chest down toward your knees.",
        "Squeeze your stomach at the bottom.",
        "Uncurl slowly back to the start.",
    ],
    feel="The front of your stomach.",
    avoid=["Sitting back on your heels to pull the weight.", "Pulling with your arms.", "Rushing up."],
    watch=("hips", "Hip flexors: curl your back, don't sit down."),
    movement=move(
        # Kneeling: shins flat behind, thighs upright, hands beside the head.
        key(0, pose(hip=(18, 8, 0), knee=100, ankle=35, spine=(8, 0, 0), shoulder=(150, 22, 0), elbow=(135, 0))),
        key(
            0.5,
            pose(
                hip=(30, 8, 0),
                knee=110,
                ankle=35,
                spine=(45, 0, 0),
                chest=(22, 0, 0),
                shoulder=(150, 22, 0),
                elbow=(135, 0),
            ),
        ),
        lock="knees",
        ground=0.0,
        tempo=3.0,
        squeeze=0.5,
        props=[{"kind": "cable", "from": {"pos": [0.0, 2.05, 0.5]}, "to": "hands"}],
        view=(85, 12),
        close_view=(45, 0),
    ),
)

AB_WHEEL = exercise(
    "ab-wheel",
    "Ab wheel rollout",
    part="core",
    pattern="core_stability",
    level="advanced",
    equipment=["mat"],
    main=["abs"],
    helpers=["lats", "front_delts"],
    stresses=["lower_back", "shoulder"],
    steps=[
        "Kneel on a mat holding the wheel on the floor under your shoulders.",
        "Brace your stomach and roll the wheel forward, letting your body straighten.",
        "Go only as far as you can keep your lower back from sagging.",
        "Pull the wheel back toward your knees using your stomach.",
    ],
    feel="Your whole stomach, working hard to hold you straight.",
    avoid=[
        "Letting your lower back sag.",
        "Rolling out further than you can control.",
        "Bending at the hips to come back.",
    ],
    watch=("lower_back", "Lower back: don't let it sag."),
    movement=move(
        # Worked out so the shins stay flat on the floor: knee bend = 90 - body tilt + hip
        # bend, while the arms stay over the wheel.
        key(0, pose(hip=(55, 6, 0), knee=90, ankle=40, shoulder=(52, 10, 0), elbow=(4, 0)), rot=(55, 0, 0)),
        key(0.5, pose(hip=(4, 6, 0), knee=22, ankle=40, shoulder=(150, 10, 0), elbow=(4, 0)), rot=(72, 0, 0)),
        lock="knees",
        ground=0.0,
        tempo=3.6,
        squeeze=0.5,
        rot=(55, 0, 0),
        props=[MAT, {"kind": "machine", "model": "ab_wheel", "pos": [0.0, 0.0, 0.0]}],
        view=(90, 10),
        close_view=(60, -2),
    ),
)

DUMBBELL_SIDE_BEND = exercise(
    "dumbbell-side-bend",
    "Dumbbell side bend",
    part="core",
    pattern="core_rotation",
    level="beginner",
    equipment=["dumbbell"],
    main=["obliques"],
    helpers=[],
    steps=[
        "Stand tall with a dumbbell in your right hand, arm straight by your side.",
        "Bend sideways to the right, sliding the weight down your leg.",
        "Use the left side of your waist to pull yourself back up and a little past straight.",
        "Swap hands after your set.",
    ],
    feel="The sides of your waist.",
    avoid=["Leaning forward or back.", "Twisting your shoulders.", "Using a weight so heavy you lose your balance."],
    watch=("lower_back", "Lower back: bend sideways only."),
    movement=move(
        key(
            0,
            pose(
                hip=(0, 6, 8),
                spine=(0, -14, 0),
                chest=(0, -8, 0),
                l_shoulder=(0, 8, 0),
                r_shoulder=(0, 6, 0),
                l_elbow=(60, 0),
            ),
        ),
        key(
            0.5,
            pose(
                hip=(0, 6, 8),
                spine=(0, 10, 0),
                chest=(0, 6, 0),
                l_shoulder=(0, 8, 0),
                r_shoulder=(0, 6, 0),
                l_elbow=(60, 0),
            ),
        ),
        tempo=3.0,
        squeeze=0.5,
        props=[{"kind": "dumbbell", "hold": "r_hand"}],
        view=(10, 8),
        close_view=(20, 6),
    ),
)

CORE = [
    CRUNCH,
    REVERSE_CRUNCH,
    PLANK,
    SIDE_PLANK,
    DEAD_BUG,
    BIRD_DOG,
    LEG_RAISE,
    HANGING_KNEE_RAISE,
    RUSSIAN_TWIST,
    BICYCLE_CRUNCH,
    CABLE_CRUNCH,
    AB_WHEEL,
    DUMBBELL_SIDE_BEND,
]
