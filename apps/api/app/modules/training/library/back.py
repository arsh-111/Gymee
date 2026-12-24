"""Back exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8)."""

from app.modules.training.library.poses import MAT, SEATED, SEATED_ROOT, exercise, key, merge, move, pose

HANG_WIDE = {"shoulder": [4.0, 158.0, 0.0], "elbow": [4.0, -80.0]}
PULL_UP_BAR = {"kind": "bar", "at": "hands", "length": 1.3}

PULL_UP = exercise(
    "pull-up",
    "Pull-up",
    part="back",
    pattern="vertical_pull",
    level="intermediate",
    equipment=["pullup_bar"],
    main=["lats"],
    helpers=["biceps", "upper_back"],
    stresses=["shoulder"],
    steps=[
        "Hang from the bar with hands a little wider than your shoulders, palms facing away.",
        "Pull your shoulders down and back before you bend your arms.",
        "Pull until your chin is over the bar.",
        "Lower yourself slowly until your arms are straight.",
    ],
    feel="The sides of your back, under your arms.",
    avoid=["Swinging or kicking your legs.", "Stopping halfway down.", "Shrugging your shoulders up to your ears."],
    watch=("core", "Stomach: tight, so you don't swing."),
    movement=move(
        key(0, merge(HANG_WIDE, hip=(12, 0, 0), knee=40, ankle=20)),
        key(0.5, pose(shoulder=(-12, 62, 0), elbow=(122, -80), hip=(18, 0, 0), knee=45, ankle=20, spine=(-6, 0, 0))),
        lock="hands",
        ground=None,
        tempo=3.4,
        pos=(0.0, 1.15, 0.0),
        props=[PULL_UP_BAR],
        view=(205, 8),
    ),
)

CHIN_UP = exercise(
    "chin-up",
    "Chin-up",
    part="back",
    pattern="vertical_pull",
    level="intermediate",
    equipment=["pullup_bar"],
    main=["lats"],
    helpers=["biceps", "upper_back"],
    stresses=["shoulder"],
    steps=[
        "Hang from the bar with hands shoulder-width apart, palms facing you.",
        "Pull your shoulders down, then pull your chest toward the bar.",
        "Stop when your chin is over the bar.",
        "Lower yourself slowly until your arms are straight.",
    ],
    feel="The sides of your back and the front of your upper arms.",
    avoid=["Kicking to get up.", "Dropping fast on the way down.", "Craning your neck to reach the bar."],
    watch=("core", "Stomach: tight, so you don't swing."),
    movement=move(
        key(0, pose(shoulder=(165, 8, 0), elbow=(4, 90), hip=(12, 0, 0), knee=40, ankle=20)),
        key(0.5, pose(shoulder=(8, 16, 0), elbow=(135, 90), hip=(18, 0, 0), knee=45, ankle=20, spine=(-8, 0, 0))),
        lock="hands",
        ground=None,
        tempo=3.4,
        pos=(0.0, 1.15, 0.0),
        props=[PULL_UP_BAR],
        view=(155, 8),
    ),
)

LAT_PULLDOWN = exercise(
    "lat-pulldown",
    "Lat pulldown",
    part="back",
    pattern="vertical_pull",
    level="beginner",
    equipment=["cable", "machine"],
    main=["lats"],
    helpers=["biceps", "upper_back"],
    stresses=["shoulder"],
    steps=[
        "Sit with your thighs under the pad and grip the bar wider than your shoulders.",
        "Lean back a little and pull the bar down to the top of your chest.",
        "Squeeze your shoulder blades down and together at the bottom.",
        "Let the bar rise slowly until your arms are straight.",
    ],
    feel="The sides of your back, under your arms.",
    avoid=["Pulling the bar behind your neck.", "Leaning far back to move the weight.", "Letting the bar snap up."],
    watch=("neck", "Neck and traps: don't shrug up."),
    movement=move(
        key(0, merge(SEATED, HANG_WIDE)),
        key(0.5, merge(SEATED, shoulder=(-12, 62, 0), elbow=(122, -80), spine=(-10, 0, 0))),
        lock="pelvis",
        ground=None,
        tempo=3.2,
        pos=SEATED_ROOT,
        props=[
            {"kind": "box", "pos": [0.0, 0.0, 0.05], "size": [0.4, 0.45, 0.4]},
            {"kind": "pad", "follow": "thighs", "size": [0.45, 0.07, 0.12]},
            {"kind": "cable", "from": {"pos": [0.0, 2.25, 0.1]}, "to": "hands"},
        ],
        view=(60, 10),
    ),
)

SEATED_CABLE_ROW = exercise(
    "seated-cable-row",
    "Seated cable row",
    part="back",
    pattern="horizontal_pull",
    level="beginner",
    equipment=["cable", "machine"],
    main=["upper_back"],
    helpers=["lats", "biceps"],
    stresses=["lower_back"],
    steps=[
        "Sit with your feet on the plate and knees slightly bent, holding the handle with arms straight.",
        "Sit tall, then pull the handle to your stomach, squeezing your shoulder blades together.",
        "Let your arms straighten slowly without rounding your back.",
    ],
    feel="The middle of your back and the sides of your back.",
    avoid=["Rocking back to pull the weight.", "Rounding your lower back as you reach.", "Shrugging."],
    watch=("lower_back", "Lower back: upright, no rocking."),
    movement=move(
        key(0, pose(shoulder=(82, 6, 0), elbow=(4, 0), spine=(14, 0, 0), hip=(84, 6, 0), knee=22, ankle=-15)),
        key(0.5, pose(shoulder=(-22, 12, 0), elbow=(104, 0), spine=(-4, 0, 0), hip=(84, 6, 0), knee=22, ankle=-15)),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        pos=(0.0, 0.32, 0.0),
        props=[
            {"kind": "box", "pos": [0.0, 0.0, 0.25], "size": [0.36, 0.21, 0.95]},
            {"kind": "box", "at": "feet", "offset": [0.0, -0.15, 0.1], "size": [0.5, 0.35, 0.05]},
            {"kind": "cable", "from": {"at": "feet", "offset": [0.0, 0.1, 0.3]}, "to": "hands"},
        ],
        view=(82, 14),
    ),
)

ROW_HINGE = pose(spine=(5, 0, 0), hip=(65, 6, 8), knee=22, ankle=-7)

BARBELL_ROW = exercise(
    "barbell-row",
    "Barbell row",
    part="back",
    pattern="horizontal_pull",
    level="intermediate",
    equipment=["barbell"],
    main=["upper_back"],
    helpers=["lats", "biceps", "lower_back"],
    stresses=["lower_back"],
    steps=[
        "Hold the bar with an overhand grip just wider than your shoulders.",
        "Bend your knees slightly and hinge forward with a flat back until your chest faces the floor at an angle.",
        "Pull the bar to your lower ribs, leading with your elbows.",
        "Lower it slowly until your arms are straight.",
    ],
    feel="The middle of your back and behind your shoulders.",
    avoid=["Rounding your back.", "Standing up as you pull.", "Jerking the bar up with your hips."],
    watch=("lower_back", "Lower back: keep it flat."),
    movement=move(
        key(0, merge(ROW_HINGE, shoulder=(55, 10, 0), elbow=(4, -90))),
        key(0.5, merge(ROW_HINGE, shoulder=(-25, 18, 0), elbow=(100, -90))),
        tempo=3.0,
        rot=(50, 0, 0),
        props=[{"kind": "barbell", "hold": "hands"}],
        view=(30, 12),
    ),
)

ONE_ARM_HINGE = pose(spine=(5, 0, 0), hip=(80, 8, 8), knee=20, ankle=-10, l_shoulder=(75, 8, 0), l_elbow=(4, 0))

DUMBBELL_ROW = exercise(
    "dumbbell-row",
    "One-arm dumbbell row",
    part="back",
    pattern="horizontal_pull",
    level="beginner",
    equipment=["dumbbell", "bench"],
    main=["lats"],
    helpers=["upper_back", "biceps"],
    steps=[
        "Put your left hand on a bench and hinge forward with a flat back, feet hip-width apart.",
        "Hold a dumbbell in your right hand with your arm hanging straight down.",
        "Pull the weight up toward your hip, keeping your elbow close to your body.",
        "Lower it slowly, then switch sides after the set.",
    ],
    feel="The side of your back on the pulling arm.",
    avoid=["Twisting your body to lift the weight.", "Rounding your back.", "Pulling toward your chest."],
    watch=("lower_back", "Lower back: flat, no twisting."),
    movement=move(
        key(0, merge(ONE_ARM_HINGE, r_shoulder=(75, 8, 0), r_elbow=(4, 0))),
        key(0.5, merge(ONE_ARM_HINGE, r_shoulder=(0, 12, 0), r_elbow=(100, 0))),
        tempo=3.0,
        rot=(70, 0, 0),
        props=[
            {"kind": "dumbbell", "hold": "r_hand"},
            {"kind": "bench", "pos": [0.25, 0.42, 0.7], "length": 0.9, "height": 0.42},
        ],
        view=(70, 15),
        plant_hand=("l", 0.44),
    ),
)

DEADLIFT = exercise(
    "deadlift",
    "Deadlift",
    part="back",
    pattern="hinge",
    level="advanced",
    equipment=["barbell"],
    main=["glutes"],
    helpers=["hamstrings", "lower_back", "traps"],
    stresses=["lower_back"],
    steps=[
        "Stand with the bar over the middle of your feet, feet hip-width apart.",
        "Hinge down and grip the bar just outside your legs; shins touch the bar.",
        "Flatten your back, brace your stomach and push the floor away to stand up.",
        "Keep the bar close to your legs, then lower it the same way with control.",
    ],
    feel="Your glutes, the backs of your thighs and your lower back.",
    avoid=["Rounding your back.", "Letting the bar drift away from your legs.", "Leaning back at the top."],
    watch=("lower_back", "Lower back: keep it flat all the way."),
    movement=move(
        key(
            0,
            pose(
                spine=(5, 0, 0),
                neck=(-30, 0, 0),
                hip=(136, 10, 12),
                knee=75,
                ankle=2,
                shoulder=(64, 8, 0),
                elbow=(2, -90),
            ),
            rot=(59, 0, 0),
        ),
        key(0.5, pose(hip=(0, 6, 12), knee=2, ankle=-2, shoulder=(0, 8, 0), elbow=(2, -90)), rot=(0, 0, 0)),
        tempo=3.6,
        props=[{"kind": "barbell", "hold": "hands"}],
        view=(80, 10),
    ),
)

SUPERMAN = exercise(
    "superman",
    "Superman",
    part="back",
    pattern="hinge",
    level="beginner",
    equipment=["mat"],
    main=["lower_back"],
    helpers=["glutes", "upper_back"],
    stresses=["lower_back"],
    steps=[
        "Lie face down on a mat with your arms stretched out in front of you.",
        "Lift your arms, chest and legs a few centimetres off the floor at the same time.",
        "Hold for a breath, then lower slowly.",
    ],
    feel="Your lower back and glutes.",
    avoid=["Throwing your head back.", "Lifting so high it pinches your lower back.", "Holding your breath."],
    watch=("neck", "Look at the floor; neck in line with your back."),
    movement=move(
        key(0, pose(shoulder=(170, 12, 0), elbow=(4, 0), ankle=70)),
        key(
            0.5,
            pose(
                shoulder=(175, 12, 0),
                elbow=(4, 0),
                spine=(-14, 0, 0),
                chest=(-8, 0, 0),
                neck=(-6, 0, 0),
                hip=(-15, 4, 0),
                ankle=70,
            ),
        ),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        pos=(0.0, 0.11, 0.0),
        rot=(90, 0, 0),
        props=[MAT],
        view=(80, 15),
        close_view=(150, 55),
    ),
)

SLIGHT_HINGE = pose(hip=(25, 6, 8), knee=10, ankle=-5)

STRAIGHT_ARM_PULLDOWN = exercise(
    "straight-arm-pulldown",
    "Straight-arm pulldown",
    part="back",
    pattern="vertical_pull",
    level="intermediate",
    equipment=["cable"],
    main=["lats"],
    helpers=["triceps", "abs"],
    stresses=["shoulder"],
    steps=[
        "Face a high pulley holding a straight bar with arms out in front at head height.",
        "Hinge forward slightly with soft knees and a flat back.",
        "Keeping your arms almost straight, sweep the bar down to your thighs.",
        "Let it rise slowly back to head height.",
    ],
    feel="The sides of your back.",
    avoid=["Bending your elbows to push the bar down.", "Rounding your shoulders forward.", "Rocking your body."],
    watch=("elbows", "Elbows: keep them almost straight."),
    movement=move(
        key(0, merge(SLIGHT_HINGE, shoulder=(105, 12, 0), elbow=(10, -90))),
        key(0.5, merge(SLIGHT_HINGE, shoulder=(10, 12, 0), elbow=(10, -90))),
        tempo=3.0,
        rot=(20, 0, 0),
        props=[{"kind": "cable", "from": {"pos": [0.0, 2.1, 0.8]}, "to": "hands"}],
        view=(75, 10),
    ),
)

INVERTED_ROW = exercise(
    "inverted-row",
    "Inverted row",
    part="back",
    pattern="horizontal_pull",
    level="beginner",
    equipment=["bodyweight", "barbell"],
    main=["upper_back", "lats"],
    helpers=["biceps", "rear_delts", "abs"],
    steps=[
        "Set a bar at about waist height and lie under it, holding it with straight arms.",
        "Keep your body straight from heels to head, heels on the floor.",
        "Pull your chest up to the bar, squeezing your shoulder blades together.",
        "Lower yourself slowly until your arms are straight.",
    ],
    feel="The middle of your back.",
    avoid=["Letting your hips sag.", "Pulling with your neck.", "Dropping down quickly."],
    watch=("hips", "Hips stay up in a straight line."),
    movement=move(
        key(0, pose(shoulder=(120, 14, 0), elbow=(4, -90))),
        key(0.5, pose(shoulder=(-15, 30, 0), elbow=(100, -90))),
        lock="hands",
        ground=0.95,
        floor=("feet", 0.0),
        tempo=3.0,
        pos=(0.0, 0.6, 0.0),
        rot=(-60, 0, 0),
        props=[{"kind": "bar", "at": "hands", "length": 1.4}],
        view=(80, 10),
    ),
)

BACK_EXTENSION = exercise(
    "back-extension",
    "Back extension",
    part="back",
    pattern="hinge",
    level="beginner",
    equipment=["machine"],
    main=["lower_back"],
    helpers=["glutes", "hamstrings"],
    stresses=["lower_back"],
    steps=[
        "Set the pad so it sits just below the front of your hips, and hook your heels under the roller.",
        "Cross your arms over your chest and let your body hang straight.",
        "Bend forward at the hips, keeping your back flat, until you feel a stretch in your hamstrings.",
        "Lift your body back up until it is in one straight line with your legs.",
    ],
    feel="Your lower back, glutes and the backs of your thighs.",
    avoid=["Swinging up fast.", "Lifting past a straight line.", "Rounding your upper back."],
    watch=("hips", "Glutes: squeeze to finish the lift."),
    movement=move(
        # The legs stay on the machine at 45 degrees; the body turns over the hip pad, so the
        # hip bend and the body's tilt change together.
        key(0, pose(hip=(0, 4, 0), spine=(-4, 0, 0), shoulder=(40, 6, 70), elbow=(125, 0)), rot=(45, 0, 0)),
        key(0.5, pose(hip=(75, 4, 0), spine=(14, 0, 0), shoulder=(40, 6, 70), elbow=(125, 0)), rot=(120, 0, 0)),
        lock="feet",
        ground=None,
        tempo=3.0,
        squeeze=0.0,
        pos=(0.0, 0.95, 0.0),
        rot=(45, 0, 0),
        props=[{"kind": "machine", "model": "back_extension", "at": "pelvis", "offset": [0.0, -0.11, 0.04]}],
        view=(90, 10),
        close_view=(150, 20),
    ),
)

BACK = [
    PULL_UP,
    CHIN_UP,
    LAT_PULLDOWN,
    SEATED_CABLE_ROW,
    BARBELL_ROW,
    DUMBBELL_ROW,
    DEADLIFT,
    SUPERMAN,
    STRAIGHT_ARM_PULLDOWN,
    INVERTED_ROW,
    BACK_EXTENSION,
]
