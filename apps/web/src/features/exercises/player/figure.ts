import * as THREE from "three";
import type { Frame, Side } from "./movement";
import { muscleMaterial, spindleGeometry } from "./muscle-look";

/**
 * The jointed figure that performs every exercise (EXL-2). Made from simple shapes with
 * the main muscle groups laid on top as fibred, tendon-ended bellies, so the working
 * muscle can be coloured, flexed and stretched (EXL-3).
 * Sizes are metres for a person about 1.77 m tall. The figure faces +Z; its right side
 * is -X. Joint angles follow `JOINT_SIZES` in movement.ts.
 */

export const MUSCLES = [
  "chest",
  "front_delts",
  "side_delts",
  "rear_delts",
  "biceps",
  "triceps",
  "forearms",
  "traps",
  "upper_back",
  "lats",
  "lower_back",
  "abs",
  "obliques",
  "glutes",
  "hip_flexors",
  "quads",
  "hamstrings",
  "adductors",
  "calves",
] as const;
export type MuscleId = (typeof MUSCLES)[number];

export const WATCH_PARTS = [
  "lower_back",
  "upper_back",
  "neck",
  "shoulders",
  "elbows",
  "wrists",
  "hips",
  "knees",
  "ankles",
  "core",
] as const;
export type WatchPart = (typeof WATCH_PARTS)[number];

export const COLOURS = {
  skin: 0xd8c3b0,
  muscle: 0xb8786a,
  stretch: 0x2563eb,
  squeeze: 0xdc2626,
  helper: 0xf97316,
  watch: 0xfacc15,
} as const;

const DEG = Math.PI / 180;

type SideParts = {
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
  shoulderBaseY: number;
};

export type Figure = {
  root: THREE.Group;
  spine: THREE.Group;
  chest: THREE.Group;
  neck: THREE.Group;
  head: THREE.Object3D;
  sides: Record<Side, SideParts>;
  muscles: Map<MuscleId, THREE.Mesh[]>;
  watch: Record<WatchPart, THREE.Object3D[]>;
  apply: (frame: Frame) => void;
  dispose: () => void;
};

/** Everything made here, so the screen can free graphics memory when it closes (B10). */
class Parts {
  readonly geometries: THREE.BufferGeometry[] = [];
  readonly materials: THREE.Material[] = [];

  material(colour: number, roughness = 0.55): THREE.MeshStandardMaterial {
    const made = new THREE.MeshStandardMaterial({ color: colour, roughness, metalness: 0.05 });
    this.materials.push(made);
    return made;
  }

  mesh(geometry: THREE.BufferGeometry, material: THREE.Material): THREE.Mesh {
    this.geometries.push(geometry);
    const made = new THREE.Mesh(geometry, material);
    made.castShadow = true;
    made.receiveShadow = true;
    return made;
  }

  /** A tapered limb hanging down from its joint (along -Y), with a rounded joint on top. */
  limb(parent: THREE.Object3D, length: number, top: number, bottom: number, skin: THREE.Material) {
    const segment = this.mesh(new THREE.CylinderGeometry(top, bottom, length, 20), skin);
    segment.position.y = -length / 2;
    parent.add(segment);
    const joint = this.mesh(new THREE.SphereGeometry(top * 1.02, 20, 14), skin);
    parent.add(joint);
  }

  /** A squashed ball: body parts and muscle bellies. */
  ellipsoid(radii: [number, number, number], material: THREE.Material): THREE.Mesh {
    const made = this.mesh(new THREE.SphereGeometry(1, 28, 18), material);
    made.scale.set(...radii);
    return made;
  }

  dispose(): void {
    for (const geometry of this.geometries) geometry.dispose();
    for (const material of this.materials) material.dispose();
  }
}

function group(parent: THREE.Object3D, x: number, y: number, z: number): THREE.Group {
  const made = new THREE.Group();
  made.position.set(x, y, z);
  parent.add(made);
  return made;
}

function point(parent: THREE.Object3D, x: number, y: number, z: number): THREE.Object3D {
  const made = new THREE.Object3D();
  made.position.set(x, y, z);
  parent.add(made);
  return made;
}

export function buildFigure(): Figure {
  const parts = new Parts();
  const skin = parts.material(COLOURS.skin, 0.65);
  const muscles = new Map<MuscleId, THREE.Mesh[]>();

  function muscle(
    id: MuscleId,
    parent: THREE.Object3D,
    at: [number, number, number],
    radii: [number, number, number],
    along: "x" | "y" = "y",
  ): void {
    // Each muscle has its own material so it can change colour and glow on its own.
    const material = muscleMaterial(COLOURS.muscle);
    parts.materials.push(material);
    const made = parts.mesh(spindleGeometry(along), material);
    // Wider than tall so each muscle wraps around its limb rather than sitting on it.
    made.scale.set(radii[0] * 1.22, radii[1] * 1.1, radii[2] * 1.05);
    // Its rest size and long axis, for flexing (muscle-look.ts).
    made.userData = { rest: made.scale.clone(), along };
    made.position.set(...at);
    made.name = id;
    parent.add(made);
    muscles.set(id, [...(muscles.get(id) ?? []), made]);
  }

  const root = new THREE.Group();
  root.name = "figure";
  // Pelvis and trunk.
  const pelvis = parts.ellipsoid([0.165, 0.11, 0.115], skin);
  pelvis.position.set(0, -0.02, 0);
  root.add(pelvis);
  const spine = group(root, 0, 0.08, 0);
  const waist = parts.mesh(new THREE.CylinderGeometry(0.135, 0.125, 0.22, 24), skin);
  waist.position.y = 0.09;
  waist.scale.z = 0.8;
  spine.add(waist);
  const chest = group(spine, 0, 0.2, 0);
  const thorax = parts.ellipsoid([0.17, 0.175, 0.115], skin);
  thorax.position.set(0, 0.12, 0);
  chest.add(thorax);
  const neck = group(chest, 0, 0.27, 0);
  const neckMesh = parts.mesh(new THREE.CylinderGeometry(0.048, 0.055, 0.12, 16), skin);
  neckMesh.position.y = 0.03;
  neck.add(neckMesh);
  const head = parts.ellipsoid([0.095, 0.115, 0.105], skin);
  head.position.set(0, 0.14, 0.015);
  neck.add(head);
  // A nose, so it is always clear which way the figure faces.
  const nose = parts.ellipsoid([0.018, 0.025, 0.02], skin);
  nose.position.set(0, 0.13, 0.115);
  neck.add(nose);

  // Trunk muscles.
  for (const x of [-1, 1]) {
    muscle("chest", chest, [0.085 * x, 0.15, 0.085], [0.09, 0.07, 0.042], "x");
    muscle("lats", chest, [0.12 * x, 0.04, -0.045], [0.055, 0.13, 0.055]);
    muscle("obliques", spine, [0.115 * x, 0.11, 0.03], [0.035, 0.1, 0.07]);
    muscle("glutes", root, [0.075 * x, -0.07, -0.085], [0.08, 0.085, 0.055]);
    muscle("hip_flexors", root, [0.08 * x, -0.05, 0.075], [0.035, 0.06, 0.03]);
  }
  muscle("abs", spine, [0, 0.11, 0.095], [0.075, 0.13, 0.03]);
  muscle("traps", chest, [0, 0.24, -0.04], [0.13, 0.058, 0.047], "x");
  muscle("upper_back", chest, [0, 0.12, -0.095], [0.09, 0.088, 0.032], "x");
  muscle("lower_back", spine, [0, 0.09, -0.09], [0.07, 0.12, 0.03]);

  function buildSide(side: Side): SideParts {
    const x = side === "r" ? -1 : 1;
    // Arm.
    const shoulderBaseY = 0.22;
    const shoulder = group(chest, 0.185 * x, shoulderBaseY, 0);
    parts.limb(shoulder, 0.29, 0.05, 0.042, skin);
    muscle("front_delts", shoulder, [0.005 * x, -0.035, 0.035], [0.04, 0.065, 0.03]);
    muscle("side_delts", shoulder, [0.04 * x, -0.04, 0], [0.03, 0.07, 0.04]);
    muscle("rear_delts", shoulder, [0.005 * x, -0.035, -0.035], [0.04, 0.065, 0.03]);
    muscle("biceps", shoulder, [0, -0.16, 0.034], [0.035, 0.09, 0.03]);
    muscle("triceps", shoulder, [0, -0.15, -0.035], [0.037, 0.1, 0.032]);
    const elbow = group(shoulder, 0, -0.29, 0);
    parts.limb(elbow, 0.26, 0.042, 0.03, skin);
    muscle("forearms", elbow, [0, -0.08, 0], [0.043, 0.09, 0.04]);
    const wrist = group(elbow, 0, -0.26, 0);
    const hand = parts.mesh(new THREE.BoxGeometry(0.035, 0.15, 0.08), skin);
    hand.position.y = -0.075;
    wrist.add(hand);
    const grip = point(wrist, 0, -0.075, 0);
    // Leg.
    const hip = group(root, 0.095 * x, -0.05, 0);
    parts.limb(hip, 0.44, 0.08, 0.055, skin);
    muscle("quads", hip, [0, -0.2, 0.04], [0.06, 0.17, 0.045]);
    muscle("hamstrings", hip, [0, -0.22, -0.04], [0.055, 0.16, 0.04]);
    muscle("adductors", hip, [-0.035 * x, -0.14, 0], [0.03, 0.12, 0.04]);
    const knee = group(hip, 0, -0.44, 0);
    parts.limb(knee, 0.43, 0.055, 0.038, skin);
    muscle("calves", knee, [0, -0.12, -0.035], [0.045, 0.1, 0.04]);
    const ankle = group(knee, 0, -0.43, 0);
    const foot = parts.mesh(new THREE.BoxGeometry(0.09, 0.06, 0.25), skin);
    foot.position.set(0, -0.045, 0.065);
    ankle.add(foot);
    return {
      shoulder,
      elbow,
      wrist,
      hip,
      knee,
      ankle,
      grip,
      ball: point(ankle, 0, -0.075, 0.13),
      heel: point(ankle, 0, -0.075, -0.055),
      toe: point(ankle, 0, -0.075, 0.19),
      shoulderBaseY,
    };
  }

  const sides: Record<Side, SideParts> = { l: buildSide("l"), r: buildSide("r") };
  const watch: Record<WatchPart, THREE.Object3D[]> = {
    lower_back: [point(spine, 0, 0.08, -0.13)],
    upper_back: [point(chest, 0, 0.12, -0.13)],
    neck: [point(neck, 0, 0.04, 0)],
    shoulders: [sides.l.shoulder, sides.r.shoulder],
    elbows: [sides.l.elbow, sides.r.elbow],
    wrists: [sides.l.wrist, sides.r.wrist],
    hips: [sides.l.hip, sides.r.hip],
    knees: [sides.l.knee, sides.r.knee],
    ankles: [sides.l.ankle, sides.r.ankle],
    core: [point(spine, 0, 0.1, 0.14)],
  };

  function apply(frame: Frame): void {
    const j = frame.joints;
    const [px, py, pz] = frame.root.pos;
    root.position.set(px, py, pz);
    const [pitch, yaw, roll] = frame.root.rot;
    root.rotation.set(pitch * DEG, yaw * DEG, roll * DEG, "YXZ");
    for (const [object, name] of [
      [spine, "spine"],
      [chest, "chest"],
      [neck, "neck"],
    ] as const) {
      const [bend, side, twist] = j[name];
      object.rotation.set(bend * DEG, twist * DEG, side * DEG, "YXZ");
    }
    for (const side of ["l", "r"] as const) {
      const s = sides[side];
      const sign = side === "r" ? -1 : 1;
      const at = (joint: string) => j[`${side}_${joint}`];
      const [flex, abd, turn] = at("shoulder");
      s.shoulder.position.y = s.shoulderBaseY + 0.06 * at("shrug")[0];
      s.shoulder.rotation.set(-flex * DEG, -sign * turn * DEG, sign * abd * DEG, "XZY");
      const [bend, palm] = at("elbow");
      s.elbow.rotation.set(-bend * DEG, sign * palm * DEG, 0, "XYZ");
      s.wrist.rotation.set(-at("wrist")[0] * DEG, 0, 0);
      const [hipFlex, hipAbd, toesOut] = at("hip");
      s.hip.rotation.set(-hipFlex * DEG, sign * toesOut * DEG, sign * hipAbd * DEG, "XZY");
      s.knee.rotation.set(at("knee")[0] * DEG, 0, 0);
      s.ankle.rotation.set(at("ankle")[0] * DEG, 0, 0);
    }
  }

  return {
    root,
    spine,
    chest,
    neck,
    head,
    sides,
    muscles,
    watch,
    apply,
    dispose: () => parts.dispose(),
  };
}
