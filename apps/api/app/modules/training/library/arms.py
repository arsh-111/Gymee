"""Arm exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8)."""

from app.modules.training.library.poses import BENCH_LIE, STAND, exercise, key, merge, move, on_flat_bench, pose

DUMBBELLS = {"kind": "dumbbells", "hold": "hands"}

BARBELL_CURL = exercise(
    "barbell-curl",
    "Barbell curl",
    part="arms",
    pattern="biceps",
    level="beginner",
    equipment=["barbell"],
    main=["biceps"],
    helpers=["forearms"],
    steps=[
        "Stand tall holding the bar with palms facing forward, hands shoulder-width apart.",
        "Keep your elbows at your sides and curl the bar up toward your shoulders.",
        "Squeeze at the top, then lower the bar slowly until your arms are straight.",
    ],
    feel="The front of your upper arms.",
    avoid=["Leaning back to swing the bar up.", "Letting your elbows drift forward.", "Dropping the bar fast."],
    watch=("elbows", "Elbows stay pinned to your sides."),
    movement=move(
        key(0, merge(STAND, shoulder=(4, 10, 0), elbow=(4, 90))),
        key(0.5, merge(STAND, shoulder=(14, 10, 0), elbow=(140, 90))),
        tempo=2.8,
        props=[{"kind": "barbell", "hold": "hands", "length": 1.5}],
        view=(50, 5),
    ),
)

DUMBBELL_CURL = exercise(
    "dumbbell-curl",
    "Dumbbell curl",
    part="arms",
    pattern="biceps",
    level="beginner",
    equipment=["dumbbell"],
    main=["biceps"],
    helpers=["forearms"],
    steps=[
        "Stand tall with a dumbbell in each hand, palms facing forward.",
        "Keep your elbows by your sides and curl the weights up toward your shoulders.",
        "Squeeze at the top, then lower slowly until your arms are straight.",
    ],
    feel="The front of your upper arms.",
    avoid=["Swinging your body to lift the weight.", "Moving your elbows forward.", "Dropping the weights quickly."],
    watch=("elbows", "Elbows stay pinned to your sides."),
    movement=move(
        key(0, merge(STAND, shoulder=(4, 6, 0), elbow=(4, 85))),
        key(0.5, merge(STAND, shoulder=(14, 6, 0), elbow=(140, 85))),
        tempo=2.8,
        props=[DUMBBELLS],
        view=(40, 5),
    ),
)

HAMMER_CURL = exercise(
    "hammer-curl",
    "Hammer curl",
    part="arms",
    pattern="biceps",
    level="beginner",
    equipment=["dumbbell"],
    main=["biceps", "forearms"],
    steps=[
        "Stand tall with a dumbbell in each hand, palms facing your thighs.",
        "Keep your palms facing in and curl the weights up toward your shoulders.",
        "Lower them slowly until your arms are straight.",
    ],
    feel="The front and outside of your upper arms and your forearms.",
    avoid=["Swinging the weights.", "Turning your wrists.", "Letting your elbows move forward."],
    watch=("wrists", "Wrists straight, thumbs pointing up."),
    movement=move(
        key(0, merge(STAND, shoulder=(4, 6, 0), elbow=(4, 0))),
        key(0.5, merge(STAND, shoulder=(14, 6, 0), elbow=(135, 0))),
        tempo=2.8,
        props=[DUMBBELLS],
        view=(60, 5),
    ),
)

CABLE_CURL = exercise(
    "cable-curl",
    "Cable curl",
    part="arms",
    pattern="biceps",
    level="beginner",
    equipment=["cable"],
    main=["biceps"],
    helpers=["forearms"],
    steps=[
        "Face a low pulley holding a straight bar with palms facing up.",
        "Stand tall with your elbows at your sides.",
        "Curl the bar up toward your shoulders.",
        "Lower it slowly until your arms are straight.",
    ],
    feel="The front of your upper arms, all the way through the movement.",
    avoid=["Leaning back.", "Letting the weight pull your elbows forward.", "Rushing the way down."],
    watch=("elbows", "Elbows stay by your sides."),
    movement=move(
        key(0, merge(STAND, shoulder=(8, 10, 0), elbow=(6, 90))),
        key(0.5, merge(STAND, shoulder=(16, 10, 0), elbow=(138, 90))),
        tempo=2.8,
        props=[{"kind": "cable", "from": {"at": "feet", "offset": [0.0, 0.1, 0.45]}, "to": "hands"}],
        view=(70, 6),
    ),
)

TRICEPS_PUSHDOWN = exercise(
    "triceps-pushdown",
    "Triceps pushdown",
    part="arms",
    pattern="triceps",
    level="beginner",
    equipment=["cable"],
    main=["triceps"],
    steps=[
        "Face a high pulley holding a bar or rope, elbows bent at your sides.",
        "Lean forward slightly and keep your elbows still.",
        "Push the bar down until your arms are straight.",
        "Let it rise slowly until your forearms pass level.",
    ],
    feel="The back of your upper arms.",
    avoid=["Letting your elbows move forward and back.", "Leaning your body over the bar.", "Shrugging."],
    watch=("elbows", "Elbows fixed at your sides."),
    movement=move(
        key(0, merge(STAND, spine=(8, 0, 0), shoulder=(-5, 8, 0), elbow=(100, -90))),
        key(0.5, merge(STAND, spine=(8, 0, 0), shoulder=(-5, 8, 0), elbow=(6, -90))),
        tempo=2.6,
        props=[{"kind": "cable", "from": {"pos": [0.0, 2.0, 0.35]}, "to": "hands"}],
        view=(75, 5),
    ),
)

OVERHEAD_TRICEPS_EXTENSION = exercise(
    "overhead-triceps-extension",
    "Overhead triceps extension",
    part="arms",
    pattern="triceps",
    level="beginner",
    equipment=["dumbbell"],
    main=["triceps"],
    stresses=["shoulder"],
    steps=[
        "Hold one dumbbell with both hands above your head, arms straight.",
        "Keep your upper arms close to your head and bend your elbows to lower the weight behind it.",
        "Straighten your arms to lift the weight back up.",
    ],
    feel="The back of your upper arms, with a stretch at the bottom.",
    avoid=["Letting your elbows flare out wide.", "Arching your lower back.", "Lowering too fast."],
    watch=("elbows", "Elbows point up and stay close to your head."),
    movement=move(
        key(0, merge(STAND, shoulder=(170, 12, 0), elbow=(10, 0))),
        key(0.5, merge(STAND, shoulder=(170, 12, 0), elbow=(130, 0))),
        tempo=3.0,
        squeeze=0.0,
        props=[{"kind": "dumbbell", "hold": "hands"}],
        view=(70, 8),
    ),
)

SKULL_CRUSHER = exercise(
    "skull-crusher",
    "Skull crusher",
    part="arms",
    pattern="triceps",
    level="intermediate",
    equipment=["barbell", "bench"],
    main=["triceps"],
    stresses=["shoulder"],
    steps=[
        "Lie on a bench holding a short bar above your chest with straight arms.",
        "Tilt your arms slightly back toward your head.",
        "Bend only your elbows to lower the bar toward your forehead.",
        "Straighten your arms to lift it back up.",
    ],
    feel="The back of your upper arms.",
    avoid=["Moving your upper arms as you lower.", "Letting your elbows flare out.", "Using too heavy a bar."],
    watch=("elbows", "Upper arms still; only the elbows bend."),
    movement=on_flat_bench(
        key(0, merge(BENCH_LIE, shoulder=(100, 10, 0), elbow=(6, -90))),
        key(0.5, merge(BENCH_LIE, shoulder=(100, 10, 0), elbow=(115, -90))),
        tempo=3.0,
        props=[{"kind": "barbell", "hold": "hands", "length": 1.2}],
    ),
)

BENCH_DIP = exercise(
    "bench-dip",
    "Bench dip",
    part="arms",
    pattern="triceps",
    level="beginner",
    equipment=["bench"],
    main=["triceps"],
    helpers=["front_delts", "chest"],
    stresses=["shoulder"],
    steps=[
        "Sit on the edge of a bench, hands beside your hips, fingers forward.",
        "Slide your hips off the bench with your feet flat and knees bent.",
        "Bend your elbows to lower your hips until your upper arms are about level.",
        "Push through your hands to straighten your arms.",
    ],
    feel="The back of your upper arms.",
    avoid=["Dropping too low.", "Letting your hips drift away from the bench.", "Shrugging your shoulders."],
    watch=("shoulders", "Shoulders down; stop before they ache."),
    movement=move(
        key(0, pose(shoulder=(-35, 12, 0), elbow=(4, 0), hip=(80, 8, 0), knee=80)),
        key(0.5, pose(shoulder=(-75, 15, 0), elbow=(90, 0), hip=(95, 8, 0), knee=95)),
        lock="hands",
        ground=0.46,
        floor=("feet", 0.0),
        tempo=2.8,
        squeeze=0.0,
        pos=(0.0, 0.7, 0.0),
        props=[{"kind": "bench", "at": "hands", "offset": [0.0, 0.0, -0.1], "y": 0.44, "rot": [0, 90, 0]}],
        view=(80, 12),
    ),
)

CLOSE_GRIP_BENCH_PRESS = exercise(
    "close-grip-bench-press",
    "Close-grip bench press",
    part="arms",
    pattern="triceps",
    level="intermediate",
    equipment=["barbell", "bench"],
    main=["triceps", "chest"],
    helpers=["front_delts"],
    stresses=["shoulder"],
    steps=[
        "Lie on the bench and grip the bar with hands about shoulder-width apart.",
        "Lift the bar out and hold it over your chest.",
        "Lower it to your lower chest, keeping your elbows close to your sides.",
        "Press it back up until your arms are straight.",
    ],
    feel="The back of your upper arms and your chest.",
    avoid=["Gripping so narrow your wrists bend.", "Flaring your elbows.", "Bouncing off your chest."],
    watch=("elbows", "Elbows tucked close to your body."),
    movement=on_flat_bench(
        key(0, merge(BENCH_LIE, shoulder=(88, 4, 0), elbow=(6, -90))),
        key(0.5, merge(BENCH_LIE, shoulder=(-12, 25, 0), elbow=(100, -90))),
        props=[{"kind": "barbell", "hold": "hands"}],
    ),
)

DIAMOND_PUSH_UP = exercise(
    "diamond-push-up",
    "Diamond push-up",
    part="arms",
    pattern="triceps",
    level="intermediate",
    equipment=["bodyweight"],
    main=["triceps", "chest"],
    helpers=["front_delts"],
    stresses=["shoulder"],
    steps=[
        "Get into a push-up position with your hands close together under your chest.",
        "Keep your body straight from head to heels.",
        "Lower your chest toward your hands, elbows close to your sides.",
        "Push back up until your arms are straight.",
    ],
    feel="The back of your upper arms and the middle of your chest.",
    avoid=["Hips sagging.", "Elbows flaring wide.", "Going only halfway down."],
    watch=("elbows", "Elbows brush your ribs on the way down."),
    movement=move(
        key(0, pose(shoulder=(65, -10, 0), elbow=(4, 90))),
        key(0.5, pose(shoulder=(-20, 15, 0), elbow=(100, 90))),
        lock="hands",
        ground=0.02,
        floor=("feet", 0.0),
        tempo=2.6,
        squeeze=0.0,
        pos=(0.0, 0.45, 0.0),
        rot=(62, 0, 0),
        view=(80, 18),
    ),
)

ARMS = [
    BARBELL_CURL,
    DUMBBELL_CURL,
    HAMMER_CURL,
    CABLE_CURL,
    TRICEPS_PUSHDOWN,
    OVERHEAD_TRICEPS_EXTENSION,
    SKULL_CRUSHER,
    BENCH_DIP,
    CLOSE_GRIP_BENCH_PRESS,
    DIAMOND_PUSH_UP,
]
