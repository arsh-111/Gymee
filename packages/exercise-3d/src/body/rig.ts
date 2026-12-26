import * as THREE from "three";
import type { BodyHeader, Vec3 } from "./format";
import { toMetres } from "./load";

/**
 * The anatomical rig. Two layers:
 *
 * 1. Pose joints: groups laid out like the movement data expects (arms and legs hanging
 *    straight down, palms facing the thighs, feet pointing forward), turned by joint angles.
 *    Their axes match the angles in `movement.ts`, so the exercise data drives them directly.
 * 2. Skin bones: what the mesh is bound to, in the model's own rest pose (palms forward).
 *    Each skin bone takes its pose joint's transform times a fixed correction from the rest
 *    pose to the neutral one. The forearm's turn is spread over two twist bones so the
 *    forearm does not wring, and helper bones take half of each big bend.
 *
 * Units are metres. The body faces +Z; its right side is at -X.
 */

export type Side = "l" | "r";
const SIDES: Side[] = ["l", "r"];
const DEG = Math.PI / 180;
const DOWN = new THREE.Vector3(0, -1, 0);
const UP = new THREE.Vector3(0, 1, 0);
const FINGERS = ["first", "second", "third", "fourth", "fifth"] as const;
/** At zero angles the arms hang this far out from the body, clear of the thighs. */
const ARM_HANG_DEG = 6;

/** One frame of joint angles (degrees) and the body's root, as `movement.ts` makes them. */
export type PoseFrame = {
  joints: Record<string, number[]>;
  root: { pos: Vec3; rot: Vec3 };
};

export type SideJoints = {
  blade: THREE.Group;
  shoulder: THREE.Group;
  elbow: THREE.Group;
  wrist: THREE.Group;
  hip: THREE.Group;
  knee: THREE.Group;
  ankle: THREE.Group;
  grip: THREE.Object3D;
  ball: THREE.Object3D;
  heel: THREE.Object3D;
  toe: THREE.Object3D;
};

export type Rig = {
  root: THREE.Group;
  spine: THREE.Group;
  chest: THREE.Group;
  neck: THREE.Group;
  head: THREE.Group;
  sides: Record<Side, SideJoints>;
  skeleton: THREE.Skeleton;
  /** Bone index by sided name ("r_thigh", "pelvis"), for skin attributes. */
  boneIndex: Map<string, number>;
  /** Sets the pose joints from a frame; call `update` after any change to the root. */
  apply: (frame: PoseFrame) => void;
  /** Moves the skin bones to follow the pose joints. Call once per drawn frame. */
  update: () => void;
  /** How far the fingers close, 0 open to 1 a full grip around a bar. */
  setGrip: (side: Side, amount: number) => void;
};

function group(parent: THREE.Object3D, at: THREE.Vector3, name: string): THREE.Group {
  const made = new THREE.Group();
  made.name = name;
  made.position.copy(at);
  parent.add(made);
  return made;
}

function point(parent: THREE.Object3D, at: THREE.Vector3): THREE.Object3D {
  const made = new THREE.Object3D();
  made.position.copy(at);
  parent.add(made);
  return made;
}

/** Turns a bone from its rest direction to `target` (both in the body's own frame). */
function straighten(from: THREE.Vector3, target: THREE.Vector3): THREE.Quaternion {
  return new THREE.Quaternion().setFromUnitVectors(from.clone().normalize(), target.clone().normalize());
}

/** Builds the rig for both sides from the body header. */
export function buildRig(header: BodyHeader): Rig {
  const m = (p: Vec3, mirror = false) => new THREE.Vector3(...toMetres(header, p, mirror));
  const bone = (name: string) => {
    const found = header.bones.find((b) => b.name === name);
    if (!found) throw new Error(`body has no bone ${name}`);
    return found;
  };
  const joint = (name: string, mirror = false) => m(header.joints[name] as Vec3, mirror);

  // Pose joints, laid out in the neutral pose.
  const root = new THREE.Group();
  root.name = "body";
  const pelvisAt = m(bone("pelvis").head);
  const spine = group(root, joint("spineBase").sub(pelvisAt), "spine");
  const chest = group(spine, joint("chestBase").sub(joint("spineBase")), "chest");
  const neck = group(chest, joint("neckBase").sub(joint("chestBase")), "neck");
  const head = group(neck, joint("headBase").sub(joint("neckBase")), "head");

  const lengths = {
    upperarm: joint("shoulder").distanceTo(joint("elbow")),
    forearm: joint("elbow").distanceTo(joint("wrist")),
    thigh: joint("hip").distanceTo(joint("knee")),
    shin: joint("knee").distanceTo(joint("ankle")),
  };

  // Rest-to-neutral corrections, worked out on the right side and mirrored for the left.
  const corrections = (side: Side) => {
    const mirror = side === "l";
    const at = (name: string) => joint(name, mirror);
    const sign = side === "r" ? -1 : 1;
    const toes = at("toes").sub(at("ankle")).setY(0);
    const handAxis = m(header.joints.wrist as Vec3, mirror).sub(m(bone("hand").tail, mirror)).negate();
    return {
      upperarm: straighten(at("elbow").sub(at("shoulder")), DOWN),
      forearm: straighten(at("wrist").sub(at("elbow")), DOWN),
      // The hand also turns a quarter (palm forward to palm facing the thigh), as the data
      // expects. Turns about the up axis; on the right side that is +90 degrees.
      hand: new THREE.Quaternion()
        .setFromAxisAngle(UP, -sign * 90 * DEG)
        .multiply(straighten(handAxis, DOWN)),
      pronation: -sign * 90 * DEG,
      thigh: straighten(at("knee").sub(at("hip")), DOWN),
      shin: straighten(at("ankle").sub(at("knee")), DOWN),
      foot: straighten(toes, new THREE.Vector3(0, 0, 1)),
    };
  };

  const fix: Record<Side, ReturnType<typeof corrections>> = { l: corrections("l"), r: corrections("r") };

  function buildSide(side: Side): SideJoints {
    const mirror = side === "l";
    const at = (name: string) => joint(name, mirror);
    const blade = group(chest, at("blade").sub(joint("chestBase")), `${side}_blade`);
    const shoulder = group(blade, at("shoulder").sub(at("blade")), `${side}_shoulder`);
    const elbow = group(shoulder, new THREE.Vector3(0, -lengths.upperarm, 0), `${side}_elbow`);
    const wrist = group(elbow, new THREE.Vector3(0, -lengths.forearm, 0), `${side}_wrist`);
    const hip = group(root, at("hip").sub(pelvisAt), `${side}_hip`);
    const knee = group(hip, new THREE.Vector3(0, -lengths.thigh, 0), `${side}_knee`);
    const ankle = group(knee, new THREE.Vector3(0, -lengths.shin, 0), `${side}_ankle`);
    // Anchors: rest-pose offsets turned into the neutral pose by the same corrections.
    const anchor = (name: keyof BodyHeader["anchors"], from: string, q: THREE.Quaternion) =>
      m(header.anchors[name], mirror).sub(at(from)).applyQuaternion(q);
    return {
      blade,
      shoulder,
      elbow,
      wrist,
      hip,
      knee,
      ankle,
      grip: point(wrist, anchor("grip", "wrist", fix[side].hand)),
      ball: point(ankle, anchor("ball", "ankle", fix[side].foot)),
      heel: point(ankle, anchor("heel", "ankle", fix[side].foot)),
      toe: point(ankle, anchor("toe", "ankle", fix[side].foot)),
    };
  }

  const sides: Record<Side, SideJoints> = { l: buildSide("l"), r: buildSide("r") };

  // Skin bones: flat (no parents); their world matrices are written in `update`.
  const names: string[] = [];
  const rest: THREE.Vector3[] = [];
  for (const b of header.bones) {
    if (b.side === "m") {
      names.push(b.name);
      rest.push(m(b.head));
    } else {
      for (const side of SIDES) {
        names.push(`${side}_${b.name}`);
        rest.push(m(b.head, side === "l"));
      }
    }
  }
  const bones = names.map((name, i) => {
    const made = new THREE.Bone();
    made.name = name;
    made.matrixAutoUpdate = false;
    made.matrixWorld.makeTranslation(rest[i]);
    return made;
  });
  const boneIndex = new Map(names.map((n, i) => [n, i]));
  const skeleton = new THREE.Skeleton(bones);
  skeleton.calculateInverses();
  const byName = (name: string) => bones[boneIndex.get(name)!];
  const restOf = (name: string) => rest[boneIndex.get(name)!];

  // Finger curl: about the line across the knuckles, toward the palm (rest frame).
  const knuckleAxis = (side: Side) =>
    m(bone("fifth1").head, side === "l").sub(m(bone("second1").head, side === "l")).normalize();
  const grip: Record<Side, number> = { l: 0, r: 0 };

  const scratch = {
    q: new THREE.Quaternion(),
    q2: new THREE.Quaternion(),
    p: new THREE.Vector3(),
    s: new THREE.Vector3(1, 1, 1),
    m: new THREE.Matrix4(),
  };

  /** A skin bone placed at a pose joint, turned by the joint and a fixed correction. */
  function follow(name: string, joint: THREE.Object3D, correction: THREE.Quaternion | null, offset?: THREE.Vector3) {
    joint.matrixWorld.decompose(scratch.p, scratch.q, scratch.s);
    if (offset) scratch.p.add(offset.clone().applyQuaternion(scratch.q));
    if (correction) scratch.q.multiply(correction);
    byName(name).matrixWorld.compose(scratch.p, scratch.q, scratch.s.set(1, 1, 1));
  }

  /** A child bone rigidly attached to another skin bone, with its own turn in rest space. */
  function attach(name: string, parent: string, turn: THREE.Quaternion | null) {
    const parentBone = byName(parent);
    parentBone.matrixWorld.decompose(scratch.p, scratch.q, scratch.s);
    const offset = restOf(name).clone().sub(restOf(parent)).applyQuaternion(scratch.q);
    const q = scratch.q.clone();
    if (turn) q.multiply(turn);
    byName(name).matrixWorld.compose(scratch.p.add(offset), q, scratch.s.set(1, 1, 1));
  }

  /** Half-way helper: at the joint, turned half-way between the bones on either side. */
  function helper(name: string, before: string, after: string) {
    const a = new THREE.Quaternion();
    const b = new THREE.Quaternion();
    const at = new THREE.Vector3();
    byName(before).matrixWorld.decompose(scratch.p, a, scratch.s);
    byName(after).matrixWorld.decompose(at, b, scratch.s);
    byName(name).matrixWorld.compose(at, a.slerp(b, 0.5), scratch.s.set(1, 1, 1));
  }

  const palmTurn: Record<Side, number> = { l: 0, r: 0 };

  function apply(frame: PoseFrame): void {
    const j = frame.joints;
    const value = (name: string, i: number) => j[name]?.[i] ?? 0;
    root.position.set(...frame.root.pos);
    const [pitch, yaw, roll] = frame.root.rot;
    root.rotation.set(pitch * DEG, yaw * DEG, roll * DEG, "YXZ");
    for (const [object, name] of [
      [spine, "spine"],
      [chest, "chest"],
      [neck, "neck"],
    ] as const) {
      object.rotation.set(value(name, 0) * DEG, value(name, 2) * DEG, value(name, 1) * DEG, "YXZ");
    }
    for (const side of SIDES) {
      const s = sides[side];
      const sign = side === "r" ? -1 : 1;
      const at = (joint: string, i: number) => value(`${side}_${joint}`, i);
      s.shoulder.rotation.set(-at("shoulder", 0) * DEG, -sign * at("shoulder", 2) * DEG, sign * at("shoulder", 1) * DEG, "XZY");
      s.shoulder.quaternion.multiply(scratch.q2.setFromAxisAngle(new THREE.Vector3(0, 0, 1), sign * ARM_HANG_DEG * DEG));
      // Shoulder blade: shrug, plus its turn with the arm (the brief: past about 35 degrees of
      // lift, 0.17 degrees per degree, up to 24).
      s.shoulder.updateMatrix();
      const armDown = DOWN.clone().applyQuaternion(s.shoulder.quaternion);
      const lift = Math.acos(Math.min(1, Math.max(-1, -armDown.y))) / DEG;
      const rhythm = Math.min(24, Math.max(0, (lift - 35) * 0.17));
      s.blade.rotation.set(0, 0, sign * (20 * at("shrug", 0) + rhythm) * DEG);
      s.elbow.rotation.set(-at("elbow", 0) * DEG, 0, 0);
      palmTurn[side] = sign * at("elbow", 1) * DEG;
      s.wrist.quaternion
        .setFromAxisAngle(UP, palmTurn[side])
        .multiply(scratch.q2.setFromAxisAngle(new THREE.Vector3(1, 0, 0), -at("wrist", 0) * DEG));
      s.hip.rotation.set(-at("hip", 0) * DEG, sign * at("hip", 2) * DEG, sign * at("hip", 1) * DEG, "XZY");
      s.knee.rotation.set(at("knee", 0) * DEG, 0, 0);
      s.ankle.rotation.set(at("ankle", 0) * DEG, 0, 0);
    }
  }

  function update(): void {
    root.updateMatrixWorld(true);
    follow("pelvis", root, null);
    follow("lumbar", spine, null);
    follow("chest", chest, null);
    follow("neck", neck, null);
    follow("head", head, null);
    for (const side of SIDES) {
      const s = sides[side];
      const f = fix[side];
      const b = (name: string) => `${side}_${name}`;
      follow(b("blade"), s.blade, null);
      follow(b("upperarm"), s.shoulder, f.upperarm);
      follow(b("forearm"), s.elbow, f.forearm);
      // Twist bones: a third and two thirds of the way down, a share of the whole turn.
      const turn = f.pronation + palmTurn[side];
      for (const [name, share] of [
        ["twist1", 1 / 3],
        ["twist2", 2 / 3],
      ] as const) {
        const q = new THREE.Quaternion().setFromAxisAngle(UP, share * turn).multiply(f.forearm);
        follow(b(name), s.elbow, q, new THREE.Vector3(0, -lengths.forearm * share, 0));
      }
      follow(b("hand"), s.wrist, f.hand);
      const axis = knuckleAxis(side);
      for (const finger of FINGERS) {
        // The thumb closes less and across the palm; fingers bend at both joints.
        const amount = grip[side] * (finger === "first" ? 0.55 : 1);
        const curl1 = new THREE.Quaternion().setFromAxisAngle(axis, -sign(side) * amount * 80 * DEG);
        const curl2 = new THREE.Quaternion().setFromAxisAngle(axis, -sign(side) * amount * 95 * DEG);
        attach(b(`${finger}1`), b("hand"), curl1);
        attach(b(`${finger}2`), b(`${finger}1`), curl2);
      }
      follow(b("thigh"), s.hip, f.thigh);
      follow(b("shin"), s.knee, f.shin);
      follow(b("foot"), s.ankle, f.foot);
      attach(b("toes"), b("foot"), null);
      helper(b("shoulderhelp"), b("blade"), b("upperarm"));
      helper(b("elbowhelp"), b("upperarm"), b("forearm"));
      helper(b("hiphelp"), "pelvis", b("thigh"));
      helper(b("kneehelp"), b("thigh"), b("shin"));
    }
  }

  return {
    root,
    spine,
    chest,
    neck,
    head,
    sides,
    skeleton,
    boneIndex,
    apply,
    update,
    setGrip: (side, amount) => {
      grip[side] = Math.min(1, Math.max(0, amount));
    },
  };
}

/** The knuckle axis points from the little finger to the index; curling is the same turn
 * on both sides once that axis is mirrored, so the sign flips with the side. */
function sign(side: Side): number {
  return side === "r" ? 1 : -1;
}
