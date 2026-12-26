"""Shoulder exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8)."""

from app.modules.training.library.poses import SEATED, SEATED_ROOT, STAND, exercise, key, merge, move, pose

DUMBBELLS = {"kind": "dumbbells", "hold": "hands"}

# The bar's path in an overhead press, worked out so the forearms stay upright: from the
# collarbone, past the forehead, to straight arms overhead.
PRESS_RACK = merge(STAND, shoulder=(5, 20, -30), elbow=(155, -90))
PRESS_FOREHEAD = merge(STAND, shoulder=(50, 55, -20), elbow=(140, -90))
PRESS_ABOVE_HEAD = merge(STAND, shoulder=(125, 30, 20), elbow=(85, -90))
PRESS_LOCKOUT = merge(STAND, shoulder=(170, 22, 0), elbow=(6, -90))

OVERHEAD_PRESS = exercise(
    "overhead-press",
    "Overhead press",
    part="shoulders",
    pattern="vertical_push",
    level="intermediate",
    equipment=["barbell"],
    main=["front_delts", "side_delts"],
    helpers=["triceps", "traps", "abs"],
    stresses=["shoulder", "lower_back"],
    steps=[
        "Stand with the bar resting on the front of your shoulders, hands just wider than shoulder-width.",
        "Squeeze your glutes and stomach so your body is solid.",
        "Press the bar straight up, moving your head back slightly to let it pass.",
        "Finish with the bar over the middle of your feet, then lower it to your shoulders.",
    ],
    feel="The front and sides of your shoulders, and the back of your arms.",
    avoid=["Leaning back to push the bar up.", "Pressing the bar forward instead of up.", "Flaring your ribs."],
    watch=("lower_back", "Lower back: don't lean back."),
    movement=move(
        key(0, PRESS_RACK),
        key(0.15, PRESS_FOREHEAD),
        key(0.3, PRESS_ABOVE_HEAD),
        key(0.5, PRESS_LOCKOUT),
        key(0.7, PRESS_ABOVE_HEAD),
        key(0.85, PRESS_FOREHEAD),
        tempo=3.2,
        props=[{"kind": "barbell", "hold": "hands"}],
        view=(60, 8),
        close_view=(90, 5),  # side on: from the front the raised arm hides the deltoid
    ),
)

SEATED_DUMBBELL_PRESS = exercise(
    "seated-dumbbell-press",
    "Seated dumbbell press",
    part="shoulders",
    pattern="vertical_push",
    level="beginner",
    equipment=["dumbbell", "bench"],
    main=["front_delts", "side_delts"],
    helpers=["triceps"],
    stresses=["shoulder"],
    steps=[
        "Sit on a bench with the back upright and a dumbbell in each hand at shoulder height.",
        "Keep your back against the pad and palms facing forward.",
        "Press the weights up until your arms are straight over your shoulders.",
        "Lower them slowly back to shoulder height.",
    ],
    feel="The front and sides of your shoulders.",
    avoid=["Arching your back off the pad.", "Banging the weights together at the top.", "Lowering too fast."],
    watch=("core", "Stomach: tight, so you don't lean back."),
    movement=move(
        key(0, merge(SEATED, shoulder=(0, 85, -90), elbow=(90, 0))),
        key(0.5, merge(SEATED, shoulder=(0, 160, -90), elbow=(10, 0))),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        pos=SEATED_ROOT,
        props=[DUMBBELLS, {"kind": "bench", "pos": [0.0, 0.45, -0.1], "incline": 85}],
        view=(30, 10),
        close_view=(50, 10),
    ),
)

LATERAL_RAISE = exercise(
    "lateral-raise",
    "Lateral raise",
    part="shoulders",
    pattern="shoulder_raise",
    level="beginner",
    equipment=["dumbbell"],
    main=["side_delts"],
    helpers=["traps"],
    stresses=["shoulder"],
    steps=[
        "Stand with a light dumbbell in each hand at your sides.",
        "With a slight bend in your elbows, raise the weights out to the sides to shoulder height.",
        "Pause, then lower them slowly.",
    ],
    feel="The outside of your shoulders.",
    avoid=["Lifting above shoulder height.", "Shrugging your shoulders.", "Swinging the weights up."],
    watch=("neck", "Neck and traps: don't shrug up."),
    movement=move(
        key(0, merge(STAND, shoulder=(8, 12, 0), elbow=(14, 0))),
        key(0.5, merge(STAND, shoulder=(14, 86, 0), elbow=(14, 0))),
        tempo=3.0,
        props=[DUMBBELLS],
        view=(15, 6),
        close_view=(28, 28),
    ),
)

FRONT_RAISE = exercise(
    "front-raise",
    "Front raise",
    part="shoulders",
    pattern="shoulder_raise",
    level="beginner",
    equipment=["dumbbell"],
    main=["front_delts"],
    helpers=["chest"],
    stresses=["shoulder"],
    steps=[
        "Stand with a light dumbbell in each hand in front of your thighs, palms facing you.",
        "Keep your arms almost straight and raise the weights in front of you to shoulder height.",
        "Lower them slowly back to your thighs.",
    ],
    feel="The front of your shoulders.",
    avoid=["Swinging your body.", "Lifting above shoulder height.", "Locking your elbows."],
    watch=("core", "Stomach: tight, so you don't swing."),
    movement=move(
        key(0, merge(STAND, shoulder=(5, 8, 0), elbow=(8, -90))),
        key(0.5, merge(STAND, shoulder=(90, 8, 0), elbow=(8, -90))),
        tempo=3.0,
        props=[DUMBBELLS],
        view=(60, 6),
        close_view=(40, 8),
    ),
)

BENT_OVER = pose(spine=(5, 0, 0), hip=(75, 6, 8), knee=18, ankle=-8)

REVERSE_FLY = exercise(
    "reverse-fly",
    "Bent-over reverse fly",
    part="shoulders",
    pattern="shoulder_raise",
    level="beginner",
    equipment=["dumbbell"],
    main=["rear_delts"],
    helpers=["upper_back", "traps"],
    steps=[
        "Hold light dumbbells and hinge forward with a flat back until your chest faces the floor.",
        "Let the weights hang under your shoulders, palms facing each other.",
        "With a slight bend in your elbows, raise the weights out to the sides.",
        "Squeeze your shoulder blades together, then lower slowly.",
    ],
    feel="The back of your shoulders and between your shoulder blades.",
    avoid=["Standing up as you lift.", "Using momentum.", "Shrugging toward your ears."],
    watch=("lower_back", "Back flat while you lean forward."),
    movement=move(
        key(0, merge(BENT_OVER, shoulder=(70, 8, 0), elbow=(15, 0))),
        key(0.5, merge(BENT_OVER, shoulder=(70, 85, 0), elbow=(15, 0))),
        tempo=3.0,
        rot=(65, 0, 0),
        props=[DUMBBELLS],
        view=(30, 20),
    ),
)

FACE_PULL = exercise(
    "face-pull",
    "Face pull",
    part="shoulders",
    pattern="horizontal_pull",
    level="intermediate",
    equipment=["cable"],
    main=["rear_delts"],
    helpers=["upper_back"],
    steps=[
        "Set a rope on a pulley at face height and hold an end in each hand.",
        "Step back until your arms are straight in front of you.",
        "Pull the rope toward your face, elbows high and wide.",
        "Turn your hands back at the end, then let the rope return slowly.",
    ],
    feel="The back of your shoulders and your upper back.",
    avoid=["Pulling down to your chest.", "Leaning back.", "Letting the rope pull your arms forward fast."],
    watch=("elbows", "Elbows: high and wide."),
    movement=move(
        key(0, merge(STAND, shoulder=(88, 10, 0), elbow=(6, -90))),
        key(0.5, merge(STAND, shoulder=(15, 75, -50), elbow=(110, 0))),
        tempo=3.0,
        props=[{"kind": "cable", "from": {"pos": [0.0, 1.6, 0.95]}, "to": "hands"}],
        view=(60, 12),
    ),
)

DUMBBELL_SHRUG = exercise(
    "dumbbell-shrug",
    "Dumbbell shrug",
    part="shoulders",
    pattern="shrug",
    level="beginner",
    equipment=["dumbbell"],
    main=["traps"],
    helpers=["forearms"],
    steps=[
        "Stand tall with a heavy dumbbell in each hand at your sides.",
        "Lift your shoulders straight up toward your ears.",
        "Hold for a moment, then lower them slowly.",
    ],
    feel="The top of your shoulders and the sides of your neck.",
    avoid=["Rolling your shoulders in circles.", "Bending your elbows.", "Pushing your head forward."],
    watch=("elbows", "Elbows: straight, don't pull with your arms."),
    movement=move(
        key(0, merge(STAND, shoulder=(0, 8, 0), elbow=(2, 0))),
        key(0.5, merge(STAND, shoulder=(0, 8, 0), elbow=(2, 0), shrug=1)),
        tempo=2.4,
        props=[DUMBBELLS],
        view=(20, 5),
    ),
)

REVERSE_PEC_DECK = exercise(
    "reverse-pec-deck",
    "Reverse pec deck",
    part="shoulders",
    pattern="shoulder_raise",
    level="beginner",
    equipment=["machine"],
    main=["rear_delts"],
    helpers=["upper_back"],
    stresses=["shoulder"],
    steps=[
        "Sit facing the machine with your chest against the pad.",
        "Hold the handles in front of you at shoulder height, arms nearly straight.",
        "Open your arms out wide until they are in line with your body.",
        "Bring the handles back slowly to the front.",
    ],
    feel="The backs of your shoulders and between your shoulder blades.",
    avoid=["Shrugging your shoulders up.", "Bending your elbows to pull.", "Swinging the handles back."],
    watch=("neck", "Neck and traps: don't shrug up."),
    movement=move(
        key(0, merge(SEATED, spine=(6, 0, 0), shoulder=(86, 8, 0), elbow=(12, 0))),
        key(0.5, merge(SEATED, spine=(6, 0, 0), shoulder=(6, 86, 0), elbow=(12, 90))),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        squeeze=0.5,
        pos=SEATED_ROOT,
        props=[
            {"kind": "machine", "model": "pec_deck", "at": "pelvis", "offset": [0.0, -0.11, 0.0], "rot": [0, 180, 0]}
        ],
        view=(150, 15),
        close_view=(165, 25),
        plant_feet=True,
    ),
)

UPRIGHT_ROW = exercise(
    "upright-row",
    "Upright row",
    part="shoulders",
    pattern="shoulder_raise",
    level="intermediate",
    equipment=["barbell"],
    main=["side_delts"],
    helpers=["traps", "biceps"],
    stresses=["shoulder"],
    steps=[
        "Stand tall holding a light bar in front of your thighs, hands about shoulder-width apart.",
        "Lift the bar straight up close to your body, leading with your elbows.",
        "Stop when your elbows reach shoulder height.",
        "Lower the bar slowly back to your thighs.",
    ],
    feel="The sides of your shoulders and the top of your back.",
    avoid=["Lifting your elbows above your shoulders.", "Swinging the bar up.", "Letting the bar drift away from you."],
    watch=("elbows", "Elbows: stop at shoulder height."),
    movement=move(
        key(0, merge(STAND, shoulder=(6, 14, 0), elbow=(6, -90))),
        key(0.5, merge(STAND, shoulder=(18, 80, 60), elbow=(120, -90))),
        tempo=3.0,
        props=[{"kind": "barbell", "hold": "hands", "length": 1.5, "path": "vertical"}],
        view=(35, 8),
        close_view=(30, 15),
    ),
)

SHOULDERS = [
    OVERHEAD_PRESS,
    SEATED_DUMBBELL_PRESS,
    LATERAL_RAISE,
    FRONT_RAISE,
    REVERSE_FLY,
    FACE_PULL,
    DUMBBELL_SHRUG,
    REVERSE_PEC_DECK,
    UPRIGHT_ROW,
]
