"""Leg exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8).

Split stances were solved numerically so both feet stay planted: the front foot is held
still (`lock="l_foot"`) and the back foot's angles put it on the floor, or on the bench
for the Bulgarian split squat, in every key.
"""

from app.modules.training.library.poses import (
    BAR_ON_BACK,
    FRONT_RACK,
    LYING_BENT,
    MAT,
    STAND,
    exercise,
    key,
    merge,
    move,
    pose,
)

DUMBBELLS = {"kind": "dumbbells", "hold": "hands"}

BACK_SQUAT = exercise(
    "barbell-back-squat",
    "Barbell back squat",
    part="legs",
    pattern="squat",
    level="intermediate",
    equipment=["barbell"],
    main=["quads", "glutes"],
    helpers=["adductors", "lower_back", "hamstrings"],
    stresses=["knee", "lower_back"],
    steps=[
        "Rest the bar on your upper back, not your neck, and grip it just outside your shoulders.",
        "Stand with feet shoulder-width apart, toes turned slightly out.",
        "Breathe in, brace your stomach and sit down between your heels until your thighs are level.",
        "Push the floor away to stand up, keeping your chest up.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Knees falling inward.", "Heels lifting off the floor.", "Rounding your lower back at the bottom."],
    watch=("knees", "Knees follow your toes, never cave in."),
    movement=move(
        key(0, merge(STAND, BAR_ON_BACK, hip=(0, 10, 15))),
        key(
            0.5,
            merge(BAR_ON_BACK, spine=(28, 0, 0), hip=(112, 16, 15), knee=125, ankle=-28, neck=(-20, 0, 0)),
            rot=(15, 0, 0),
        ),
        tempo=3.6,
        squeeze=0.0,
        props=[{"kind": "barbell", "hold": "back"}],
        view=(40, 8),
    ),
)

FRONT_SQUAT = exercise(
    "front-squat",
    "Front squat",
    part="legs",
    pattern="squat",
    level="advanced",
    equipment=["barbell"],
    main=["quads"],
    helpers=["glutes", "abs", "upper_back"],
    stresses=["knee", "lower_back"],
    steps=[
        "Rest the bar on the front of your shoulders, arms crossed with each hand on the opposite shoulder.",
        "Stand with feet shoulder-width apart, toes slightly out.",
        "Sit straight down, keeping your chest tall and elbows up.",
        "Stand back up by pushing through your whole foot.",
    ],
    feel="The front of your thighs, and your upper back holding the bar.",
    avoid=["Letting your elbows drop.", "Rounding forward at the bottom.", "Heels coming up."],
    watch=("elbows", "Elbows up so the bar stays on your shoulders."),
    movement=move(
        key(0, merge(STAND, FRONT_RACK, hip=(0, 10, 15))),
        key(0.5, merge(FRONT_RACK, spine=(15, 0, 0), hip=(110, 16, 15), knee=130, ankle=-28), rot=(8, 0, 0)),
        tempo=3.6,
        squeeze=0.0,
        props=[{"kind": "barbell", "hold": "front"}],
        view=(40, 8),
    ),
)

# Both hands cup the top of the dumbbell held upright against the chest.
GOBLET_HOLD = {"shoulder": [20.0, 30.0, 50.0], "elbow": [130.0, 0.0]}

GOBLET_SQUAT = exercise(
    "goblet-squat",
    "Goblet squat",
    part="legs",
    pattern="squat",
    level="beginner",
    equipment=["dumbbell"],
    main=["quads", "glutes"],
    helpers=["adductors", "abs"],
    stresses=["knee"],
    steps=[
        "Hold one dumbbell upright against your chest with both hands.",
        "Stand with feet a little wider than your hips, toes slightly out.",
        "Sit down between your heels, keeping the weight close and your chest up.",
        "Push through your feet to stand back up.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Letting the weight pull you forward.", "Knees caving in.", "Heels lifting."],
    watch=("knees", "Knees push out over your toes."),
    movement=move(
        key(0, merge(STAND, GOBLET_HOLD, hip=(0, 12, 18))),
        key(0.5, merge(GOBLET_HOLD, spine=(18, 0, 0), hip=(115, 22, 20), knee=130, ankle=-25), rot=(10, 0, 0)),
        tempo=3.2,
        squeeze=0.0,
        props=[{"kind": "dumbbell", "hold": "chest"}],
        view=(40, 8),
    ),
)

BODYWEIGHT_SQUAT = exercise(
    "bodyweight-squat",
    "Bodyweight squat",
    part="legs",
    pattern="squat",
    level="beginner",
    equipment=["bodyweight"],
    main=["quads", "glutes"],
    helpers=["adductors", "hamstrings"],
    stresses=["knee"],
    steps=[
        "Stand with feet shoulder-width apart, toes slightly out.",
        "Reach your arms forward and sit your hips back and down.",
        "Go as low as you can with your heels down and back flat.",
        "Stand back up, squeezing your glutes at the top.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Knees caving in.", "Heels lifting.", "Rounding your back."],
    watch=("knees", "Knees follow your toes."),
    movement=move(
        key(0, merge(STAND, shoulder=(10, 6, 0))),
        key(
            0.5,
            pose(spine=(20, 0, 0), hip=(110, 15, 15), knee=120, ankle=-25, shoulder=(85, 10, 0)),
            rot=(15, 0, 0),
        ),
        tempo=3.0,
        squeeze=0.0,
        view=(40, 8),
    ),
)

SUMO_HOLD = {"elbow": [4.0, 0.0]}

SUMO_SQUAT = exercise(
    "sumo-squat",
    "Sumo squat",
    part="legs",
    pattern="squat",
    level="beginner",
    equipment=["dumbbell"],
    main=["adductors", "glutes"],
    helpers=["quads"],
    stresses=["knee"],
    steps=[
        "Stand with feet wide and toes turned out, holding one dumbbell between your legs.",
        "Keep your chest up and bend your knees out over your toes.",
        "Lower until your thighs are about level.",
        "Push through your heels to stand up.",
    ],
    feel="Your inner thighs and glutes.",
    avoid=["Knees falling inward.", "Leaning forward.", "Bouncing at the bottom."],
    watch=("knees", "Knees point the same way as your toes."),
    movement=move(
        key(0, merge(SUMO_HOLD, hip=(0, 15, 30), shoulder=(5, -12, 0))),
        key(
            0.5,
            merge(SUMO_HOLD, spine=(10, 0, 0), hip=(95, 22, 30), knee=105, ankle=-15, shoulder=(20, -12, 0)),
            rot=(5, 0, 0),
        ),
        tempo=3.2,
        squeeze=0.0,
        props=[{"kind": "dumbbell", "hold": "hands"}],
        view=(20, 8),
    ),
)

LEG_PRESS = exercise(
    "leg-press",
    "Leg press",
    part="legs",
    pattern="squat",
    level="beginner",
    equipment=["machine"],
    main=["quads"],
    helpers=["glutes", "adductors"],
    stresses=["knee"],
    steps=[
        "Sit with your back flat on the pad and feet hip-width apart on the plate.",
        "Release the safety handles and lower the plate until your knees are bent about 90 degrees.",
        "Push through your whole foot to straighten your legs, without locking your knees.",
    ],
    feel="The front of your thighs.",
    avoid=["Lowering so far that your hips lift off the seat.", "Locking your knees straight.", "Knees caving in."],
    watch=("knees", "Knees soft at the top, never snapped straight."),
    movement=move(
        key(0, pose(hip=(70, 10, 10), knee=18, ankle=-10, shoulder=(10, 20, 0), elbow=(40, 0))),
        key(0.5, pose(hip=(122, 14, 10), knee=100, ankle=-25, shoulder=(10, 20, 0), elbow=(40, 0))),
        lock="pelvis",
        ground=None,
        tempo=3.2,
        squeeze=0.0,
        pos=(0.0, 0.56, 0.12),
        rot=(-42, 0, 0),
        props=[
            {"kind": "bench", "pos": [0.0, 0.45, 0.05], "incline": 48},
            {"kind": "pad", "follow": "feet", "size": [0.62, 0.03, 0.5]},
        ],
        view=(78, 15),
    ),
)

# Romanian deadlift: hips push back with shins upright and knees soft.
RDL_TOP = merge(STAND, shoulder=(0, 8, 0), elbow=(2, -90))
RDL_BOTTOM = pose(spine=(8, 0, 0), hip=(75, 6, 8), knee=20, ankle=0, shoulder=(63, 8, 0), elbow=(2, -90))

ROMANIAN_DEADLIFT = exercise(
    "romanian-deadlift",
    "Romanian deadlift",
    part="legs",
    pattern="hinge",
    level="intermediate",
    equipment=["barbell"],
    main=["hamstrings", "glutes"],
    helpers=["lower_back", "forearms"],
    stresses=["lower_back"],
    steps=[
        "Stand holding the bar in front of your thighs, feet hip-width apart.",
        "Soften your knees and push your hips back, sliding the bar down your legs.",
        "Stop when you feel a strong stretch in the backs of your thighs, back still flat.",
        "Drive your hips forward to stand tall.",
    ],
    feel="A stretch in the backs of your thighs, then your glutes as you stand.",
    avoid=["Rounding your back to reach lower.", "Bending your knees into a squat.", "Letting the bar drift forward."],
    watch=("lower_back", "Flat back; the hips move, not the spine."),
    movement=move(
        key(0, RDL_TOP),
        key(0.5, RDL_BOTTOM, rot=(55, 0, 0)),
        tempo=3.6,
        squeeze=0.0,
        props=[{"kind": "barbell", "hold": "hands"}],
        view=(80, 10),
    ),
)

DUMBBELL_ROMANIAN_DEADLIFT = exercise(
    "dumbbell-romanian-deadlift",
    "Dumbbell Romanian deadlift",
    part="legs",
    pattern="hinge",
    level="beginner",
    equipment=["dumbbell"],
    main=["hamstrings", "glutes"],
    helpers=["lower_back", "forearms"],
    stresses=["lower_back"],
    steps=[
        "Stand holding a dumbbell in each hand in front of your thighs.",
        "Soften your knees and push your hips back, letting the weights slide down your legs.",
        "Go until you feel a stretch in the backs of your thighs, keeping your back flat.",
        "Squeeze your glutes to stand back up.",
    ],
    feel="The backs of your thighs and your glutes.",
    avoid=["Rounding your back.", "Squatting down instead of hinging.", "Looking up at the ceiling."],
    watch=("lower_back", "Back flat, weights close to your legs."),
    movement=move(
        key(0, RDL_TOP),
        key(0.5, RDL_BOTTOM, rot=(55, 0, 0)),
        tempo=3.4,
        squeeze=0.0,
        props=[DUMBBELLS],
        view=(80, 10),
    ),
)

# Left foot forward. Back-foot angles solved for a 0.9 m stance (toe to front ball).
SPLIT_TOP = pose(l_hip=(24, 6, 0), l_knee=6, l_ankle=18, r_hip=(-10, 6, 0), r_knee=44, r_ankle=25)
SPLIT_BOTTOM = pose(spine=(6, 0, 0), l_hip=(85, 6, 0), l_knee=95, l_ankle=-10, r_hip=(17, 6, 0), r_knee=114, r_ankle=5)

SPLIT_SQUAT = exercise(
    "split-squat",
    "Split squat",
    part="legs",
    pattern="lunge",
    level="beginner",
    equipment=["bodyweight"],
    main=["quads", "glutes"],
    helpers=["hamstrings", "adductors"],
    stresses=["knee"],
    steps=[
        "Stand in a long stride, front foot flat and back heel raised.",
        "Keep your body upright and bend both knees to lower straight down.",
        "Stop just before your back knee touches the floor.",
        "Push through your front foot to rise, then switch legs after the set.",
    ],
    feel="The front of your thighs and the glute of your front leg.",
    avoid=["Front knee caving inward.", "Leaning far forward.", "Front heel lifting."],
    watch=("knees", "Front knee stays over your foot."),
    movement=move(
        key(0, SPLIT_TOP),
        key(0.5, SPLIT_BOTTOM),
        lock="l_foot",
        tempo=3.2,
        squeeze=0.0,
        view=(80, 8),
    ),
)

STEP_BACK = pose(l_hip=(20, 6, 0), l_knee=25, l_ankle=-5, r_hip=(-25, 6, 0), r_knee=70, r_ankle=20)

REVERSE_LUNGE = exercise(
    "reverse-lunge",
    "Reverse lunge",
    part="legs",
    pattern="lunge",
    level="beginner",
    equipment=["bodyweight"],
    main=["quads", "glutes"],
    helpers=["hamstrings", "adductors"],
    stresses=["knee"],
    steps=[
        "Stand tall with feet hip-width apart.",
        "Take a long step back with one foot and lower until both knees are bent.",
        "Push through your front foot to step back to standing.",
        "Repeat on the same leg, or switch legs each rep.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Front knee caving inward.", "Taking too short a step.", "Slamming your back knee down."],
    watch=("knees", "Front knee stays over your middle toes."),
    movement=move(
        key(0, STAND),
        key(0.2, STEP_BACK),
        key(0.5, SPLIT_BOTTOM),
        key(0.8, STEP_BACK),
        lock="l_foot",
        tempo=3.4,
        squeeze=0.0,
        view=(80, 8),
    ),
)

# A forward lunge, mirrored: the left foot stays planted as the back foot.
STEP_FORWARD = pose(r_hip=(50, 6, 0), r_knee=60, r_ankle=10, l_hip=(-5, 6, 0), l_knee=5, l_ankle=5)
LUNGE_BOTTOM = pose(spine=(6, 0, 0), r_hip=(85, 6, 0), r_knee=95, r_ankle=-10, l_hip=(17, 6, 0), l_knee=114, l_ankle=5)

DUMBBELL_LUNGE = exercise(
    "dumbbell-lunge",
    "Dumbbell lunge",
    part="legs",
    pattern="lunge",
    level="intermediate",
    equipment=["dumbbell"],
    main=["quads", "glutes"],
    helpers=["hamstrings", "adductors", "forearms"],
    stresses=["knee"],
    steps=[
        "Stand tall holding a dumbbell in each hand at your sides.",
        "Step forward with one foot and lower until both knees are bent.",
        "Push through your front foot to step back to standing.",
        "Switch legs each rep.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Front knee pushing far past your toes.", "Leaning forward.", "Wobbling side to side."],
    watch=("knees", "Front knee tracks over your foot."),
    movement=move(
        key(0, STAND),
        key(0.2, STEP_FORWARD),
        key(0.5, LUNGE_BOTTOM),
        key(0.8, STEP_FORWARD),
        lock="l_foot",
        tempo=3.4,
        squeeze=0.0,
        props=[DUMBBELLS],
        view=(80, 8),
    ),
)

# Left foot forward, right laces on a bench behind; solved for a 1.0 m reach.
BULGARIAN_TOP = pose(spine=(4, 0, 0), l_hip=(14, 6, 0), l_knee=4, l_ankle=10, r_hip=(-10, 6, 0), r_knee=87, r_ankle=40)
BULGARIAN_BOTTOM = pose(
    spine=(12, 0, 0), l_hip=(84, 6, 0), l_knee=92, l_ankle=-8, r_hip=(0, 6, 0), r_knee=135, r_ankle=40
)

BULGARIAN_SPLIT_SQUAT = exercise(
    "bulgarian-split-squat",
    "Bulgarian split squat",
    part="legs",
    pattern="lunge",
    level="intermediate",
    equipment=["dumbbell", "bench"],
    main=["quads", "glutes"],
    helpers=["adductors", "hamstrings"],
    stresses=["knee"],
    steps=[
        "Stand a long stride in front of a bench and rest the top of your back foot on it.",
        "Hold a dumbbell in each hand and keep your chest up.",
        "Bend your front knee to lower until your front thigh is about level.",
        "Push through your front foot to rise, then switch legs after the set.",
    ],
    feel="The front of your thigh and the glute of your front leg.",
    avoid=["Standing too close to the bench.", "Front heel lifting.", "Pushing off the back foot."],
    watch=("knees", "Front knee in line with your foot."),
    movement=move(
        key(0, BULGARIAN_TOP),
        key(0.5, BULGARIAN_BOTTOM),
        lock="l_foot",
        tempo=3.4,
        squeeze=0.0,
        props=[
            DUMBBELLS,
            {"kind": "bench", "at": "r_foot", "offset": [0.0, 0.0, -0.08], "y": 0.44, "rot": [0, 90, 0], "length": 0.8},
        ],
        view=(80, 8),
    ),
)

STEP_UP_START = pose(spine=(12, 0, 0), l_hip=(80, 6, 0), l_knee=110, l_ankle=-30, r_hip=(-4, 6, 0), r_knee=4, r_ankle=4)
STEP_UP_MIDDLE = pose(spine=(8, 0, 0), l_hip=(35, 6, 0), l_knee=40, l_ankle=-5, r_hip=(30, 6, 0), r_knee=60, r_ankle=10)

STEP_UP = exercise(
    "step-up",
    "Step-up",
    part="legs",
    pattern="lunge",
    level="beginner",
    equipment=["box"],
    main=["quads", "glutes"],
    helpers=["hamstrings", "calves"],
    stresses=["knee"],
    steps=[
        "Stand facing a sturdy box or step and put one whole foot on it.",
        "Push through that foot to stand up on the box; bring the other foot up.",
        "Step back down with the same foot you brought up last, under control.",
        "Finish the set, then switch the leading leg.",
    ],
    feel="The front of your thigh and the glute of the leg on the box.",
    avoid=["Pushing off the bottom foot.", "Using a box so high your hip rises above your knee.", "Dropping down."],
    watch=("knees", "Knee on the box stays over your foot."),
    movement=move(
        key(0, STEP_UP_START),
        key(0.25, STEP_UP_MIDDLE),
        key(0.5, pose(l_hip=(0, 6, 0), l_knee=2, l_ankle=-2, r_hip=(0, 6, 0), r_knee=2, r_ankle=-2)),
        key(0.75, STEP_UP_MIDDLE),
        lock="l_foot",
        ground=0.45,
        tempo=3.6,
        props=[{"kind": "box", "at": "l_foot", "offset": [-0.1, 0.0, 0.02], "y": 0.0, "size": [0.6, 0.45, 0.4]}],
        view=(80, 8),
    ),
)

LEG_EXTENSION = exercise(
    "leg-extension",
    "Leg extension",
    part="legs",
    pattern="leg_isolation",
    level="beginner",
    equipment=["machine"],
    main=["quads"],
    stresses=["knee"],
    steps=[
        "Sit with your back against the pad and the roller in front of your lower shins.",
        "Hold the handles at your sides.",
        "Straighten your legs to lift the roller until your knees are almost straight.",
        "Lower it slowly.",
    ],
    feel="The front of your thighs.",
    avoid=["Kicking the weight up.", "Lifting your hips off the seat.", "Letting the weight drop."],
    watch=("knees", "Smooth and slow; no snapping straight."),
    movement=move(
        key(0, pose(spine=(-8, 0, 0), hip=(90, 6, 0), knee=90, ankle=-5, shoulder=(10, 22, 0), elbow=(35, 0))),
        key(0.5, pose(spine=(-8, 0, 0), hip=(90, 6, 0), knee=5, ankle=-5, shoulder=(10, 22, 0), elbow=(35, 0))),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        pos=(0.0, 0.62, 0.0),
        props=[
            {"kind": "box", "pos": [0.0, 0.0, 0.08], "size": [0.45, 0.52, 0.48]},
            {"kind": "box", "pos": [0.0, 0.52, -0.25], "size": [0.45, 0.6, 0.06]},
            {"kind": "pad", "follow": "shins", "size": [0.4, 0.08, 0.08]},
        ],
        view=(80, 12),
    ),
)

LEG_CURL = exercise(
    "leg-curl",
    "Lying leg curl",
    part="legs",
    pattern="leg_isolation",
    level="beginner",
    equipment=["machine"],
    main=["hamstrings"],
    helpers=["calves"],
    steps=[
        "Lie face down with your knees just past the end of the bench and the roller behind your ankles.",
        "Hold the handles and keep your hips pressed into the pad.",
        "Bend your knees to pull the roller toward your glutes.",
        "Lower it slowly until your legs are almost straight.",
    ],
    feel="The backs of your thighs.",
    avoid=["Lifting your hips off the pad.", "Swinging the weight.", "Letting it drop at the end."],
    watch=("hips", "Hips stay down on the pad."),
    movement=move(
        key(0, pose(knee=5, ankle=10, shoulder=(160, 25, 0), elbow=(90, 0))),
        key(0.5, pose(knee=110, ankle=10, shoulder=(160, 25, 0), elbow=(90, 0))),
        lock="pelvis",
        ground=None,
        tempo=3.0,
        pos=(0.0, 0.62, 0.0),
        rot=(90, 0, 0),
        props=[
            {"kind": "bench", "pos": [0.0, 0.52, 0.15], "length": 1.2, "height": 0.52},
            {"kind": "pad", "follow": "calves", "size": [0.4, 0.08, 0.08]},
        ],
        view=(80, 15),
    ),
)

STANDING_CALF_RAISE = exercise(
    "standing-calf-raise",
    "Standing calf raise",
    part="legs",
    pattern="calves",
    level="beginner",
    equipment=["bodyweight", "box"],
    main=["calves"],
    steps=[
        "Stand with the balls of your feet on the edge of a step, heels hanging off.",
        "Hold something for balance and let your heels drop below the step.",
        "Rise up onto your toes as high as you can.",
        "Pause at the top, then lower slowly.",
    ],
    feel="Your calves.",
    avoid=["Bouncing at the bottom.", "Bending your knees to push up.", "Rushing the reps."],
    watch=("ankles", "Rise straight up over your big toes."),
    movement=move(
        key(0, merge(STAND, ankle=-15)),
        key(0.5, merge(STAND, ankle=35)),
        ground=0.12,
        tempo=2.4,
        props=[{"kind": "box", "at": "feet", "offset": [0.0, 0.0, 0.08], "y": 0.0, "size": [0.6, 0.165, 0.25]}],
        view=(75, 8),
    ),
)

SEATED_CALF_RAISE = exercise(
    "seated-calf-raise",
    "Seated calf raise",
    part="legs",
    pattern="calves",
    level="beginner",
    equipment=["machine"],
    main=["calves"],
    steps=[
        "Sit with the balls of your feet on the foot block and the pad on your thighs.",
        "Release the safety and let your heels drop.",
        "Push up onto your toes as high as you can.",
        "Lower slowly until you feel a stretch.",
    ],
    feel="The lower part of your calves.",
    avoid=["Bouncing.", "Doing short, quick reps.", "Pushing with your hands."],
    watch=("ankles", "Full range: deep stretch, high squeeze."),
    movement=move(
        key(0, pose(hip=(90, 6, 0), knee=90, ankle=-10, shoulder=(10, 10, 0), elbow=(70, 0))),
        key(0.5, pose(hip=(98.5, 6, 0), knee=91.2, ankle=30, shoulder=(10, 10, 0), elbow=(70, 0))),
        lock="pelvis",
        ground=None,
        tempo=2.4,
        pos=(0.0, 0.611, 0.0),
        props=[
            {"kind": "box", "pos": [0.0, 0.0, 0.0], "size": [0.4, 0.5, 0.4]},
            {"kind": "box", "at": "feet", "offset": [0.0, 0.0, 0.03], "y": 0.0, "size": [0.5, 0.08, 0.16]},
            {"kind": "pad", "follow": "thighs", "size": [0.45, 0.07, 0.12]},
        ],
        view=(80, 10),
    ),
)

GLUTE_BRIDGE = exercise(
    "glute-bridge",
    "Glute bridge",
    part="legs",
    pattern="glutes",
    level="beginner",
    equipment=["mat"],
    main=["glutes"],
    helpers=["hamstrings", "lower_back"],
    steps=[
        "Lie on your back with knees bent and feet flat, hip-width apart.",
        "Press your arms into the floor and squeeze your glutes.",
        "Lift your hips until your body is straight from shoulders to knees.",
        "Hold for a moment, then lower slowly.",
    ],
    feel="Your glutes.",
    avoid=["Arching your lower back at the top.", "Pushing through your toes.", "Letting your knees fall in."],
    watch=("hips", "Lift with your glutes, not your lower back."),
    movement=move(
        key(0, merge(LYING_BENT, shoulder=(10, 15, 0))),
        key(0.5, pose(hip=(5, 8, 0), knee=91, ankle=25, shoulder=(-11, 15, 0)), rot=(-111, 0, 0)),
        floor=("upper_back", 0.0),
        tempo=2.8,
        rot=(-90, 0, 0),
        props=[MAT],
        view=(80, 15),
    ),
)

HIP_THRUST = exercise(
    "hip-thrust",
    "Barbell hip thrust",
    part="legs",
    pattern="glutes",
    level="intermediate",
    equipment=["barbell", "bench"],
    main=["glutes"],
    helpers=["hamstrings", "quads"],
    steps=[
        "Sit on the floor with your upper back against a bench and a padded bar across your hips.",
        "Plant your feet flat, hip-width apart, knees bent.",
        "Drive through your heels to lift your hips until your body is level from shoulders to knees.",
        "Squeeze your glutes at the top, then lower slowly.",
    ],
    feel="Your glutes.",
    avoid=["Arching your back to get higher.", "Feet too far away.", "Letting your knees fall in."],
    watch=("hips", "Ribs down; finish with your glutes."),
    movement=move(
        key(0, pose(hip=(70, 10, 8), knee=113.5, ankle=14, shoulder=(5, 25, 0), elbow=(20, -90)), rot=(-57.4, 0, 0)),
        key(0.5, pose(hip=(0, 10, 8), knee=90, ankle=0, shoulder=(5, 25, 0), elbow=(20, -90)), rot=(-90, 0, 0)),
        floor=("upper_back", 0.38),
        tempo=3.0,
        props=[
            {"kind": "bench", "pos": [0.0, 0.38, -0.55], "rot": [0, 90, 0], "height": 0.38},
            {"kind": "barbell", "hold": "hands"},
        ],
        view=(80, 12),
    ),
)

LEGS = [
    BACK_SQUAT,
    FRONT_SQUAT,
    GOBLET_SQUAT,
    BODYWEIGHT_SQUAT,
    SUMO_SQUAT,
    LEG_PRESS,
    ROMANIAN_DEADLIFT,
    DUMBBELL_ROMANIAN_DEADLIFT,
    SPLIT_SQUAT,
    REVERSE_LUNGE,
    DUMBBELL_LUNGE,
    BULGARIAN_SPLIT_SQUAT,
    STEP_UP,
    LEG_EXTENSION,
    LEG_CURL,
    STANDING_CALF_RAISE,
    SEATED_CALF_RAISE,
    GLUTE_BRIDGE,
    HIP_THRUST,
]
