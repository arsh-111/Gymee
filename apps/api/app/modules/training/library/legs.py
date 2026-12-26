"""Leg exercises (EXL-1). Every pose is a draft until a trainer approves it (EXL-8).

Split stances were solved numerically so both feet stay planted: the front foot is held
still (`lock="l_foot"`) and the back foot's angles put it on the floor, or on the bench
for the Bulgarian split squat, in every key.
"""

from typing import Any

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
    main=["quads"],
    helpers=["glutes", "hamstrings", "lower_back"],
    stresses=["knee", "lower_back"],
    steps=[
        "Rest the bar on your upper back, not your neck, and grip it just outside your shoulders.",
        "Stand with feet shoulder-width apart, toes turned slightly out.",
        "Breathe in, brace your stomach and sit down between your heels until your thighs are level.",
        "Push the floor away to stand up, keeping your chest up.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Knees falling inward.", "Heels lifting off the floor.", "Rounding your lower back at the bottom."],
    watch=("knees", "Knees: in line with your toes."),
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
    watch=("knees", "Knees: in line with your toes."),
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
    main=["quads"],
    helpers=["glutes", "abs"],
    stresses=["knee"],
    steps=[
        "Hold one dumbbell upright against your chest with both hands.",
        "Stand with feet a little wider than your hips, toes slightly out.",
        "Sit down between your heels, keeping the weight close and your chest up.",
        "Push through your feet to stand back up.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Letting the weight pull you forward.", "Knees caving in.", "Heels lifting."],
    watch=("knees", "Knees: in line with your toes."),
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
    main=["quads"],
    helpers=["glutes"],
    stresses=["knee"],
    steps=[
        "Stand with feet shoulder-width apart, toes slightly out.",
        "Reach your arms forward and sit your hips back and down.",
        "Go as low as you can with your heels down and back flat.",
        "Stand back up, squeezing your glutes at the top.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Knees caving in.", "Heels lifting.", "Rounding your back."],
    watch=("knees", "Knees: in line with your toes."),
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
    helpers=["glutes", "hamstrings"],
    stresses=["knee"],
    steps=[
        "Sit with your back flat on the pad and feet hip-width apart on the plate.",
        "Release the safety handles and lower the plate until your knees are bent about 90 degrees.",
        "Push through your whole foot to straighten your legs, without locking your knees.",
    ],
    feel="The front of your thighs.",
    avoid=["Lowering so far that your hips lift off the seat.", "Locking your knees straight.", "Knees caving in."],
    watch=("knees", "Knees: don't lock them hard."),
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
            {"kind": "machine", "model": "leg_press", "at": "pelvis"},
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
    main=["hamstrings"],
    helpers=["glutes", "lower_back"],
    stresses=["lower_back"],
    steps=[
        "Stand holding the bar in front of your thighs, feet hip-width apart.",
        "Soften your knees and push your hips back, sliding the bar down your legs.",
        "Stop when you feel a strong stretch in the backs of your thighs, back still flat.",
        "Drive your hips forward to stand tall.",
    ],
    feel="A stretch in the backs of your thighs, then your glutes as you stand.",
    avoid=["Rounding your back to reach lower.", "Bending your knees into a squat.", "Letting the bar drift forward."],
    watch=("lower_back", "Lower back: keep it flat."),
    movement=move(
        key(0, RDL_TOP),
        key(0.5, RDL_BOTTOM, rot=(55, 0, 0)),
        tempo=3.6,
        squeeze=0.0,
        props=[{"kind": "barbell", "hold": "hands"}],
        view=(30, 12),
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
    main=["quads"],
    helpers=["glutes", "hamstrings"],
    stresses=["knee"],
    steps=[
        "Stand tall holding a dumbbell in each hand at your sides.",
        "Step forward with one foot and lower until both knees are bent.",
        "Push through your front foot to step back to standing.",
        "Switch legs each rep.",
    ],
    feel="The front of your thighs and your glutes.",
    avoid=["Front knee pushing far past your toes.", "Leaning forward.", "Wobbling side to side."],
    watch=("knees", "Knees: front knee over your foot."),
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
    main=["quads"],
    helpers=["glutes", "hamstrings"],
    stresses=["knee"],
    steps=[
        "Stand a long stride in front of a bench and rest the top of your back foot on it.",
        "Hold a dumbbell in each hand and keep your chest up.",
        "Bend your front knee to lower until your front thigh is about level.",
        "Push through your front foot to rise, then switch legs after the set.",
    ],
    feel="The front of your thigh and the glute of your front leg.",
    avoid=["Standing too close to the bench.", "Front heel lifting.", "Pushing off the back foot."],
    watch=("knees", "Knees: front knee over your foot."),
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
    main=["quads"],
    helpers=["glutes", "hamstrings"],
    stresses=["knee"],
    steps=[
        "Stand facing a sturdy box or step and put one whole foot on it.",
        "Push through that foot to stand up on the box; bring the other foot up.",
        "Step back down with the same foot you brought up last, under control.",
        "Finish the set, then switch the leading leg.",
    ],
    feel="The front of your thigh and the glute of the leg on the box.",
    avoid=["Pushing off the bottom foot.", "Using a box so high your hip rises above your knee.", "Dropping down."],
    watch=("knees", "Knees: in line with your toes."),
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
    helpers=[],
    stresses=["knee"],
    steps=[
        "Sit with your back against the pad and the roller in front of your lower shins.",
        "Hold the handles at your sides.",
        "Straighten your legs to lift the roller until your knees are almost straight.",
        "Lower it slowly.",
    ],
    feel="The front of your thighs.",
    avoid=["Kicking the weight up.", "Lifting your hips off the seat.", "Letting the weight drop."],
    watch=("knees", "Knees: lower slowly to protect them."),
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
    watch=("hips", "Glutes: hips stay down on the pad."),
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
    helpers=[],
    steps=[
        "Stand with the balls of your feet on the edge of a step, heels hanging off.",
        "Hold something for balance and let your heels drop below the step.",
        "Rise up onto your toes as high as you can.",
        "Pause at the top, then lower slowly.",
    ],
    feel="Your calves.",
    avoid=["Bouncing at the bottom.", "Bending your knees to push up.", "Rushing the reps."],
    watch=("ankles", "Ankles: straight up, don't roll out."),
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
    helpers=[],
    steps=[
        "Sit with the balls of your feet on the foot block and the pad on your thighs.",
        "Release the safety and let your heels drop.",
        "Push up onto your toes as high as you can.",
        "Lower slowly until you feel a stretch.",
    ],
    feel="The lower part of your calves.",
    avoid=["Bouncing.", "Doing short, quick reps.", "Pushing with your hands."],
    watch=("ankles", "Ankles: don't roll outwards."),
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
    helpers=["hamstrings"],
    steps=[
        "Lie on your back with knees bent and feet flat, hip-width apart.",
        "Press your arms into the floor and squeeze your glutes.",
        "Lift your hips until your body is straight from shoulders to knees.",
        "Hold for a moment, then lower slowly.",
    ],
    feel="Your glutes.",
    avoid=["Arching your lower back at the top.", "Pushing through your toes.", "Letting your knees fall in."],
    watch=("lower_back", "Lower back: don't over-arch at the top."),
    movement=move(
        key(0, merge(LYING_BENT, shoulder=(10, 15, 0))),
        key(0.5, pose(hip=(5, 8, 0), knee=91, ankle=25, shoulder=(-11, 15, 0)), rot=(-111, 0, 0)),
        floor=("upper_back", 0.0),
        tempo=2.8,
        rot=(-90, 0, 0),
        props=[MAT],
        view=(80, 15),
        close_view=(95, 4),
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
    watch=("lower_back", "Lower back: don't over-arch at the top."),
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
        close_view=(95, 4),
    ),
)

# Sitting on a hip machine whose back leans 20 degrees: thighs level, shins down.
HIP_MACHINE_SIT = {"hip": [70.0, 6.0, 0.0], "knee": [90.0]}
HIP_MACHINE_ROOT = (0.0, 0.555, 0.0)


def on_hip_machine(model: str, *keys: dict[str, Any], close_view: tuple[int, int] = (70, 22)) -> dict[str, Any]:
    """Seated on the hip abduction or adduction machine, back against its reclined pad."""
    return move(
        *keys,
        lock="pelvis",
        ground=None,
        tempo=3.0,
        squeeze=0.5,
        pos=HIP_MACHINE_ROOT,
        rot=(-20, 0, 0),
        props=[{"kind": "machine", "model": model, "at": "pelvis", "offset": [0.0, -0.11, 0.0]}],
        view=(25, 25),
        close_view=close_view,
        plant_hand=("both", 0.55),
    )


HIP_ABDUCTION = exercise(
    "hip-abduction",
    "Hip abduction",
    part="legs",
    pattern="glutes",
    level="beginner",
    equipment=["machine"],
    main=["abductors"],
    helpers=["glutes"],
    steps=[
        "Sit in the machine with your back against the pad and the pads on the outside of your knees.",
        "Push your knees out against the pads as far as is comfortable.",
        "Hold for a moment.",
        "Let your knees come back together slowly.",
    ],
    feel="The outside of your hips and the side of your glutes.",
    avoid=["Leaning forward off the pad.", "Letting the weight slam back.", "Bouncing at the end."],
    watch=("lower_back", "Lower back: stay against the pad."),
    movement=on_hip_machine(
        "hip_abduction",
        key(0, merge(HIP_MACHINE_SIT, shoulder=(12, 20, 0), elbow=(30, 0))),
        key(0.5, merge(HIP_MACHINE_SIT, hip=(70, 40, 0), shoulder=(12, 20, 0), elbow=(30, 0))),
        # From behind the side: the outer hip is under the knee pad when seen from the front or the side.
        close_view=(110, 30),
    ),
)

HIP_ADDUCTION = exercise(
    "hip-adduction",
    "Hip adduction",
    part="legs",
    pattern="leg_isolation",
    level="beginner",
    equipment=["machine"],
    main=["adductors"],
    helpers=[],
    steps=[
        "Sit in the machine with your back against the pad and the pads on the inside of your knees.",
        "Squeeze your knees together against the pads.",
        "Hold for a moment.",
        "Let your legs open slowly back out.",
    ],
    feel="Your inner thighs.",
    avoid=["Opening wider than is comfortable.", "Letting the weight pull your legs apart fast.", "Leaning forward."],
    watch=("lower_back", "Lower back: stay against the pad."),
    movement=on_hip_machine(
        "hip_adduction",
        key(0, merge(HIP_MACHINE_SIT, hip=(70, 40, 0), shoulder=(12, 20, 0), elbow=(30, 0))),
        key(0.5, merge(HIP_MACHINE_SIT, shoulder=(12, 20, 0), elbow=(30, 0))),
    ),
)

CABLE_GLUTE_KICKBACK = exercise(
    "cable-glute-kickback",
    "Cable glute kickback",
    part="legs",
    pattern="glutes",
    level="beginner",
    equipment=["cable"],
    main=["glutes"],
    helpers=["hamstrings"],
    stresses=["lower_back"],
    steps=[
        "Strap a cuff round your right ankle and clip it to a low pulley in front of you.",
        "Hold the machine, lean forward a little and stand on your left leg.",
        "Kick your right leg straight back, squeezing your glute.",
        "Bring it forward slowly, then swap legs after your set.",
    ],
    feel="The glute of the leg that kicks back.",
    avoid=["Arching your back to kick higher.", "Swinging the leg.", "Twisting your hips open."],
    watch=("lower_back", "Lower back: don't arch to kick higher."),
    movement=move(
        key(
            0,
            pose(
                spine=(14, 0, 0),
                l_hip=(14, 4, 6),
                l_knee=8,
                r_hip=(30, 2, 0),
                r_knee=25,
                shoulder=(68, 10, 0),
                elbow=(12, -90),
            ),
        ),
        key(
            0.5,
            pose(
                spine=(14, 0, 0),
                l_hip=(14, 4, 6),
                l_knee=8,
                r_hip=(-22, 2, 0),
                r_knee=8,
                shoulder=(68, 10, 0),
                elbow=(12, -90),
            ),
        ),
        lock="l_foot",
        tempo=3.0,
        squeeze=0.5,
        rot=(8, 0, 0),
        props=[{"kind": "cable", "from": {"pos": [-0.1, 0.12, 0.62]}, "to": "r_foot"}],
        view=(95, 10),
        close_view=(150, 15),
        plant_hand=("both", 1.0),
    ),
)

WALL_SIT = exercise(
    "wall-sit",
    "Wall sit",
    part="legs",
    pattern="squat",
    level="beginner",
    equipment=["bodyweight"],
    unit="seconds",
    main=["quads"],
    helpers=["glutes"],
    stresses=["knee"],
    steps=[
        "Stand with your back flat against a wall and walk your feet forward.",
        "Slide down until your thighs are level with the floor and your knees are over your ankles.",
        "Keep your back against the wall and breathe steadily.",
        "Hold for the time set, then slide back up.",
    ],
    feel="The front of your thighs, burning more the longer you hold.",
    avoid=["Letting your knees go past your toes.", "Pushing on your thighs with your hands.", "Holding your breath."],
    watch=("knees", "Knees: above your ankles."),
    movement=move(
        key(0, pose(hip=(88, 8, 4), knee=88, ankle=-2, shoulder=(8, 12, 0), elbow=(10, 0))),
        key(0.5, pose(hip=(88, 8, 4), knee=88, ankle=-2, shoulder=(8, 12, 0), elbow=(10, 0))),
        tempo=4.5,
        squeeze=None,
        props=[{"kind": "box", "at": "pelvis", "offset": [0.0, 0.0, -0.21], "y": 0.0, "size": [1.4, 2.1, 0.1]}],
        view=(70, 10),
        close_view=(40, 12),
        rhythm="hold",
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
    HIP_ABDUCTION,
    HIP_ADDUCTION,
    CABLE_GLUTE_KICKBACK,
    WALL_SIT,
]
