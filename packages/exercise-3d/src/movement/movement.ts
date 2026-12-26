/**
 * Exercise movement data (B10, EXL-2) and the pure maths that plays it. An exercise is a
 * loop of key poses given as joint angles in degrees; the player moves smoothly through them.
 * The same shape is checked on the server (`training/content.py`), so the platform
 * administrator can correct a movement without a release (EXL-9).
 */

export type Vec3 = [number, number, number];

/** Joints and what their numbers mean. Side joints take `l_`/`r_`, or no prefix for both. */
export const JOINT_SIZES = {
  spine: 3, // [forward bend, side bend to the right, twist to the left]
  chest: 3, // same as spine, for the upper back
  neck: 3, // same as spine
  shoulder: 3, // [forward raise, raise out to the side, turn inward]
  elbow: 2, // [bend, palm turned forward]
  wrist: 1, // [bend toward the palm]
  hip: 3, // [forward raise, out to the side, toes turned out]
  knee: 1, // [bend]
  ankle: 1, // [toes pointed down; negative is shin toward the toes]
  shrug: 1, // [0 to 1, shoulders raised]
} as const;

export type JointName = keyof typeof JOINT_SIZES;
export type Pose = Record<string, number[]>;
// Optional numbers arrive as null from the server (the stored content lists every field).
export type RootPose = { pos?: Vec3 | null; rot?: Vec3 | null };
/** `lift` raises or moves the whole body after the hold is applied: the air time of a jump. */
export type Key = { at: number; pose: Pose; root?: RootPose | null; lift?: Vec3 | null };
export type Anchor = "feet" | "l_foot" | "r_foot" | "hands" | "pelvis" | "chest" | "head";
/** Where fixed equipment goes: a point, or an anchor of the first pose plus an offset;
 * `y` sets the height outright (a bench top at 0.42 m). */
export type Place = {
  pos?: Vec3 | null;
  at?: Anchor | null;
  offset?: Vec3 | null;
  rot?: Vec3 | null;
  y?: number | null;
};
export type Prop =
  | {
      kind: "barbell";
      hold: "hands" | "back" | "front";
      length?: number | null;
      /** "vertical": the bar keeps its first-frame place and only moves up and down (a
       * deadlift over the middle of the foot); the arms reach for it. */
      path?: "vertical" | null;
      /** Half the distance between the hands on the bar, in metres (a bar on the back). */
      grip?: number | null;
    }
  | { kind: "dumbbells"; hold: "hands" }
  | { kind: "dumbbell"; hold: "chest" | "r_hand" | "l_hand" | "hands" }
  | { kind: "kettlebell"; hold: "hands" }
  | ({
      kind: "bench";
      incline?: number | null;
      length?: number | null;
      height?: number | null;
    } & Place)
  | ({ kind: "box"; size: Vec3 } & Place)
  | ({ kind: "bar"; length?: number | null; posts?: boolean | null } & Place)
  | { kind: "cable"; from: Place; to: "hands" | "r_hand" | "l_hand" | "r_foot" | "l_foot" }
  | { kind: "mat" }
  | { kind: "pad"; follow: "shins" | "calves" | "feet" | "thighs"; size: Vec3 }
  | ({ kind: "machine"; model: MachineModel } & Place);

/** The gym machines the player can draw (see `equipment/machines.ts`). */
export type MachineModel =
  | "chest_press"
  | "pec_deck"
  | "hip_abduction"
  | "hip_adduction"
  | "preacher"
  | "back_extension"
  | "treadmill"
  | "bike"
  | "rower"
  | "ab_wheel"
  | "leg_press";

export type Movement = {
  /** What stays put while the body moves: the feet on the floor, hands on a bar, or the
   * pelvis on a bench. "none" moves the whole body by the keys' root (jumps). */
  lock: "feet" | "l_foot" | "hands" | "pelvis" | "knees" | "none";
  /** Height the locked feet or hands are put at in the first pose; null leaves the root as given. */
  ground: number | null;
  /** Points kept on a surface every frame by tipping the body about the locked point:
   * toes on the floor in a push-up, upper back on the floor in a glute bridge. */
  floor?: { points: "feet" | "knees" | "upper_back" | "hands"; y: number } | null;
  tempo_s: number;
  /** Where in the loop (0 to 1) the main muscle is shortest: red there, blue opposite
   * (EXL-3). Null for a held position such as a plank: squeezed throughout. */
  squeeze_at: number | null;
  root: { pos: Vec3; rot: Vec3 };
  keys: Key[];
  props: Prop[];
  /** Camera direction in degrees: around the figure (0 = front) and above it. */
  view: [number, number];
  /** The close-up's own direction, chosen so the working muscle is clearly seen. */
  close_view?: [number, number] | null;
  /** Feet stay where the first pose puts them on the floor, the legs reaching for them
   * (lying on a bench with the feet down). */
  plant_feet?: boolean | null;
  /** One hand rests on a bench or box: it stays where the first pose puts it, at height
   * `y` (metres), the arm reaching for it (the free hand in a one-arm row). */
  plant_hand?: { side: "l" | "r" | "both"; y: number } | null;
  /** "rep": lift and lower with pauses (the default); "cycle": a repeating movement at an
   * even pace (treadmill, jumping jack); "hold": a still position that breathes (plank). */
  rhythm?: "rep" | "cycle" | "hold" | null;
};

const SIDES = ["l", "r"] as const;
export type Side = (typeof SIDES)[number];

/** The value of one joint on one side, filling unset joints and numbers with zero. */
export function jointValue(pose: Pose, joint: JointName, side?: Side): number[] {
  const size = JOINT_SIZES[joint];
  const raw = (side ? pose[`${side}_${joint}`] : undefined) ?? pose[joint] ?? [];
  return Array.from({ length: size }, (_, i) => raw[i] ?? 0);
}

export type Frame = {
  joints: Record<string, number[]>;
  root: { pos: Vec3; rot: Vec3 };
  lift: Vec3;
};

/** The key `j` steps along the loop (any integer) and its time, counting whole loops. */
function keyAround(keys: Key[], j: number): { key: Key; time: number } {
  const n = keys.length;
  const index = ((j % n) + n) % n;
  return { key: keys[index], time: keys[index].at + Math.floor(j / n) };
}

/** Slope at a key from the slopes either side: flat where the movement turns back, and
 * never steep enough to overshoot (Fritsch-Carlson), so a squat never dips below its key. */
function tangent(before: number, after: number): number {
  if (before * after <= 0) return 0;
  const limit = 3 * Math.min(Math.abs(before), Math.abs(after));
  const mean = (before + after) / 2;
  return Math.sign(mean) * Math.min(Math.abs(mean), limit);
}

/**
 * One channel (a joint's numbers, the root, the lift) at `phase`, on a smooth path through
 * the keys: it slows to a stop where the movement turns back, as a real lift does, and
 * flows through the in-between keys of longer movements (a burpee) without stopping.
 */
function along(keys: Key[], phase: number, sample: (key: Key) => number[]): number[] {
  const p = ((phase % 1) + 1) % 1;
  let i = keys.length - 1;
  while (i > 0 && keys[i].at > p) i--;
  const [k0, k1, k2, k3] = [i - 1, i, i + 1, i + 2].map((j) => keyAround(keys, j));
  const [v0, v1, v2, v3] = [k0, k1, k2, k3].map((k) => sample(k.key));
  const span = k2.time - k1.time;
  const s = (p - k1.time) / span;
  const [h00, h10, h01, h11] = [
    2 * s ** 3 - 3 * s ** 2 + 1,
    s ** 3 - 2 * s ** 2 + s,
    -2 * s ** 3 + 3 * s ** 2,
    s ** 3 - s ** 2,
  ];
  return v1.map((_, c) => {
    const before = (v1[c] - v0[c]) / (k1.time - k0.time);
    const middle = (v2[c] - v1[c]) / span;
    const after = (v3[c] - v2[c]) / (k3.time - k2.time);
    const m1 = tangent(before, middle);
    const m2 = tangent(middle, after);
    return h00 * v1[c] + h10 * span * m1 + h01 * v2[c] + h11 * span * m2;
  });
}

const ALL_JOINTS = Object.keys(JOINT_SIZES) as JointName[];
const SIDED: JointName[] = ["shoulder", "elbow", "wrist", "hip", "knee", "ankle", "shrug"];

/** Every joint's angles, the root and the lift at `phase` (0 to 1, looping). */
export function frameAt(movement: Movement, phase: number): Frame {
  const { keys, root } = movement;
  const joints: Record<string, number[]> = {};
  for (const joint of ALL_JOINTS) {
    if (SIDED.includes(joint)) {
      for (const side of SIDES) {
        joints[`${side}_${joint}`] = along(keys, phase, (key) => jointValue(key.pose, joint, side));
      }
    } else {
      joints[joint] = along(keys, phase, (key) => jointValue(key.pose, joint));
    }
  }
  const vec = (values: number[]): Vec3 => [values[0], values[1], values[2]];
  return {
    joints,
    root: {
      pos: vec(along(keys, phase, (key) => key.root?.pos ?? root.pos)),
      rot: vec(along(keys, phase, (key) => key.root?.rot ?? root.rot)),
    },
    lift: vec(along(keys, phase, (key) => key.lift ?? [0, 0, 0])),
  };
}

/** EXL-3: 1 when the main muscle is squeezed (red), 0 when stretched (blue). */
export function squeezeAmount(movement: Movement, phase: number): number {
  if (movement.squeeze_at === null) return 1;
  return 0.5 + 0.5 * Math.cos(2 * Math.PI * (phase - movement.squeeze_at));
}

/** Blend two colours given as 0xRRGGBB. */
export function mixColour(a: number, b: number, t: number): number {
  const channel = (shift: number) => {
    const [from, to] = [(a >> shift) & 0xff, (b >> shift) & 0xff];
    return Math.round(from + (to - from) * t) << shift;
  };
  return channel(16) | channel(8) | channel(0);
}
