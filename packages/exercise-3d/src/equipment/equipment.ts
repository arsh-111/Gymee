import * as THREE from "three";
import type { Rig, Side } from "../body/rig";
import type { Anchor, Place, Prop } from "../movement/movement";
import { buildMachine, type Machine } from "./machines";

/**
 * Equipment (EXL-2): held equipment and cables follow the hands each frame; benches, bars
 * and boxes stay where the first pose puts them. Shapes are true to the real thing: an
 * Olympic bar with sleeves, collars and bumper plates, hexagonal dumbbells, a padded bench
 * on two frames. Plates are listed so the camera can fade them when they hide a close-up.
 */

export type Anchors = Record<Anchor, THREE.Vector3>;

export type Equipment = {
  group: THREE.Group;
  /** Moves held equipment to the hands; call after the pose is final for the frame. */
  update: () => void;
  /** Where each hand must be to hold a bar carried on the back or front (null otherwise). */
  barGrips: () => Record<Side, THREE.Vector3> | null;
  /** Weight plates and dumbbell heads, for fading when they block the close-up. */
  plates: THREE.Mesh[];
  /** Where the feet must be at this point of the loop (bike pedals), or null. */
  pedalTargets: Machine["pedalTargets"];
  /** True when a hand holds something, so the fingers close around it. */
  grips: Record<Side, boolean>;
  dispose: () => void;
};

const X_AXIS = new THREE.Vector3(1, 0, 0);
const Y_AXIS = new THREE.Vector3(0, 1, 0);
const DEG = Math.PI / 180;
/** Where a bar rests on the back (high on the upper traps) and on the front (on the front
 * shoulders), in the chest joint's frame, metres. */
const BAR_ON_BACK = new THREE.Vector3(0, 0.305, -0.085);
const BAR_ON_FRONT = new THREE.Vector3(0, 0.3, 0.1);
/** Half the distance between the hands on a bar carried on the back. */
const BACK_GRIP = 0.29;

function worldOf(object: THREE.Object3D, local = new THREE.Vector3()): THREE.Vector3 {
  return object.localToWorld(local.clone());
}

function midpoint(a: THREE.Vector3, b: THREE.Vector3): THREE.Vector3 {
  return a.clone().add(b).multiplyScalar(0.5);
}

function worldAxis(object: THREE.Object3D, axis: THREE.Vector3): THREE.Vector3 {
  return axis.clone().applyQuaternion(object.getWorldQuaternion(new THREE.Quaternion()));
}

/** Where the first pose's anchors are, for equipment that stays put. */
export function anchorsOf(rig: Rig): Anchors {
  rig.root.updateMatrixWorld(true);
  const { l, r } = rig.sides;
  return {
    feet: midpoint(worldOf(l.ball), worldOf(r.ball)),
    l_foot: worldOf(l.ball),
    r_foot: worldOf(r.ball),
    hands: midpoint(worldOf(l.grip), worldOf(r.grip)),
    pelvis: worldOf(rig.root),
    chest: worldOf(rig.chest, new THREE.Vector3(0, 0.14, 0)),
    head: worldOf(rig.head),
  };
}

function placeOf(place: Place, anchors: Anchors): THREE.Vector3 {
  const base = place.at ? anchors[place.at].clone() : new THREE.Vector3(...(place.pos ?? [0, 0, 0]));
  const made = base.add(new THREE.Vector3(...(place.offset ?? [0, 0, 0])));
  if (place.y != null) made.y = place.y;
  return made;
}

function turnOf(place: Place): THREE.Euler {
  const [x, y, z] = (place.rot ?? [0, 0, 0]).map((v) => v * DEG);
  return new THREE.Euler(x, y, z);
}

export function buildEquipment(props: Prop[], rig: Rig, anchors: Anchors): Equipment {
  const group = new THREE.Group();
  group.name = "equipment";
  const geometries: THREE.BufferGeometry[] = [];
  const materials: THREE.Material[] = [];
  const updates: (() => void)[] = [];
  const plates: THREE.Mesh[] = [];
  const grips: Record<Side, boolean> = { l: false, r: false };
  let barGrips: Equipment["barGrips"] = () => null;
  let pedalTargets: Equipment["pedalTargets"] = null;
  const { l, r } = rig.sides;

  function material(colour: number, metalness: number, roughness: number) {
    const made = new THREE.MeshStandardMaterial({ color: colour, metalness, roughness });
    materials.push(made);
    return made;
  }
  const chrome = material(0xc9ced6, 0.9, 0.22);
  const steel = material(0x8c939c, 0.85, 0.38);
  const rubber = material(0x17191d, 0.0, 0.78);
  const padding = material(0x23272f, 0.05, 0.62);
  const frame = material(0x3b4350, 0.6, 0.42);

  function mesh(geometry: THREE.BufferGeometry, look: THREE.Material, parent: THREE.Object3D) {
    geometries.push(geometry);
    const made = new THREE.Mesh(geometry, look);
    made.castShadow = true;
    made.receiveShadow = true;
    parent.add(made);
    return made;
  }

  /** A rod along X, centred on the parent's origin. `sides` 6 makes a hexagon. */
  function rod(parent: THREE.Object3D, length: number, radius: number, look: THREE.Material, sides = 20) {
    const made = mesh(new THREE.CylinderGeometry(radius, radius, length, sides), look, parent);
    made.rotation.z = Math.PI / 2;
    return made;
  }

  /**
   * An Olympic bar (2.2 m) with thick sleeves, collars and two plates a side; a short curl
   * bar (under 1.8 m) has short sleeves and small plates.
   */
  function barbell(length: number): THREE.Group {
    const made = new THREE.Group();
    const isShort = length < 1.8;
    const sleeveLength = isShort ? 0.2 : 0.44;
    rod(made, length - 2 * sleeveLength, 0.0125, chrome);
    for (const side of [-1, 1]) {
      const sleeve = rod(made, sleeveLength, 0.025, chrome);
      sleeve.position.x = side * (length / 2 - sleeveLength / 2);
      const collar = rod(made, 0.03, 0.04, steel);
      collar.position.x = side * (length / 2 - sleeveLength);
      // A plate's own material, so the camera can fade this bar's plates alone.
      const plateLook = material(0x17191d, 0, 0.78);
      // Plates stack outward from the collar: a big bumper, then a smaller one.
      let from = length / 2 - sleeveLength + 0.015;
      const sizes: [number, number][] = isShort ? [[0.14, 0.04], [0.1, 0.03]] : [[0.225, 0.055], [0.16, 0.035]];
      for (const [radius, thick] of sizes) {
        const plate = rod(made, thick, radius, plateLook, 40);
        plate.position.x = side * (from + thick / 2);
        plates.push(plate);
        const hub = rod(made, thick + 0.004, 0.034, steel);
        hub.position.x = plate.position.x;
        from += thick + 0.002;
      }
    }
    group.add(made);
    return made;
  }

  /** A hexagonal dumbbell with a knurled-looking steel handle. */
  function dumbbell(): THREE.Group {
    const made = new THREE.Group();
    rod(made, 0.14, 0.016, steel);
    // Its own material, so the camera can fade this dumbbell alone when it blocks a close-up.
    const headLook = material(0x17191d, 0, 0.78);
    for (const side of [-1, 1]) {
      const head = rod(made, 0.075, 0.058, headLook, 6);
      head.position.x = side * (0.07 + 0.0375);
      plates.push(head);
    }
    group.add(made);
    return made;
  }

  function holdAlong(object: THREE.Object3D, at: THREE.Vector3, axis: THREE.Vector3) {
    object.position.copy(at);
    object.quaternion.setFromUnitVectors(X_AXIS, axis.clone().normalize());
  }

  function forearmsDown(): THREE.Vector3 {
    const down = (side: typeof l) => worldOf(side.wrist).sub(worldOf(side.elbow)).normalize();
    return down(l).add(down(r)).normalize();
  }

  for (const prop of props) {
    switch (prop.kind) {
      case "barbell": {
        const bar = barbell(prop.length ?? 2.2);
        grips.l = grips.r = true;
        if (prop.hold === "hands") {
          updates.push(() => {
            const left = worldOf(l.grip);
            const right = worldOf(r.grip);
            holdAlong(bar, midpoint(left, right), left.sub(right));
          });
        } else {
          const local = prop.hold === "back" ? BAR_ON_BACK : BAR_ON_FRONT;
          const half = prop.grip ?? BACK_GRIP;
          const place = () => {
            holdAlong(bar, worldOf(rig.chest, local), worldAxis(rig.chest, X_AXIS));
          };
          updates.push(place);
          barGrips = () => {
            place();
            bar.updateMatrixWorld(true);
            return { l: bar.localToWorld(new THREE.Vector3(half, 0, 0)), r: bar.localToWorld(new THREE.Vector3(-half, 0, 0)) };
          };
        }
        break;
      }
      case "dumbbells": {
        grips.l = grips.r = true;
        for (const side of [l, r]) {
          const weight = dumbbell();
          // The handle runs across the palm: the hand's own Z axis.
          updates.push(() => holdAlong(weight, worldOf(side.grip), worldAxis(side.wrist, new THREE.Vector3(0, 0, 1))));
        }
        break;
      }
      case "dumbbell": {
        const weight = dumbbell();
        if (prop.hold === "r_hand") grips.r = true;
        else if (prop.hold === "l_hand") grips.l = true;
        else if (prop.hold === "hands") grips.l = grips.r = true;
        updates.push(() => {
          if (prop.hold === "chest") {
            holdAlong(weight, worldOf(rig.chest, new THREE.Vector3(0, 0.08, 0.21)), worldAxis(rig.chest, Y_AXIS));
          } else if (prop.hold === "hands") {
            const at = midpoint(worldOf(l.grip), worldOf(r.grip));
            holdAlong(weight, at.add(forearmsDown().multiplyScalar(0.06)), forearmsDown());
          } else {
            const side = prop.hold === "r_hand" ? r : l;
            holdAlong(weight, worldOf(side.grip), worldAxis(side.wrist, new THREE.Vector3(0, 0, 1)));
          }
        });
        break;
      }
      case "kettlebell": {
        grips.l = grips.r = true;
        const bell = new THREE.Group();
        const ball = mesh(new THREE.SphereGeometry(0.1, 32, 20), rubber, bell);
        ball.position.y = -0.15;
        ball.scale.y = 0.92;
        const handle = mesh(new THREE.TorusGeometry(0.06, 0.012, 12, 32, Math.PI * 1.25), steel, bell);
        handle.rotation.z = -Math.PI * 0.125;
        handle.position.y = -0.04;
        group.add(bell);
        updates.push(() => {
          bell.position.copy(midpoint(worldOf(l.grip), worldOf(r.grip)));
          bell.quaternion.setFromUnitVectors(Y_AXIS, forearmsDown().negate());
        });
        break;
      }
      case "bench": {
        const bench = new THREE.Group();
        const height = prop.height ?? 0.44;
        const length = prop.length ?? 1.2;
        const incline = prop.incline ?? 0;
        const pad = (w: number, d: number, at: THREE.Vector3, tilt = 0) => {
          const top = mesh(new THREE.BoxGeometry(w, 0.075, d), padding, bench);
          top.position.copy(at);
          top.rotation.x = tilt;
          return top;
        };
        if (incline > 0) {
          pad(0.3, 0.4, new THREE.Vector3(0, -0.0375, 0.2));
          pad(0.3, 0.85, new THREE.Vector3(0, Math.sin(incline * DEG) * 0.42 - 0.0375, -Math.cos(incline * DEG) * 0.42), incline * DEG);
        } else {
          pad(0.3, length, new THREE.Vector3(0, -0.0375, 0));
        }
        // Two upright frames with feet, as on a real flat bench.
        const span = Math.max(0.3, (incline > 0 ? 0.8 : length) / 2 - 0.12);
        for (const z of [-span, incline > 0 ? 0.25 : span]) {
          const post = mesh(new THREE.BoxGeometry(0.06, height - 0.075, 0.06), frame, bench);
          post.position.set(0, -(height + 0.075) / 2, z);
          const foot = mesh(new THREE.BoxGeometry(0.42, 0.04, 0.07), frame, bench);
          foot.position.set(0, -height + 0.02, z);
        }
        const rail = mesh(new THREE.BoxGeometry(0.05, 0.05, span * 2), frame, bench);
        rail.position.set(0, -height + 0.06, 0);
        bench.position.copy(placeOf(prop, anchors));
        bench.rotation.copy(turnOf(prop));
        group.add(bench);
        break;
      }
      case "box": {
        const [w, h, d] = prop.size;
        const box = mesh(new THREE.BoxGeometry(w, h, d), padding, group);
        box.position.copy(placeOf(prop, anchors)).add(new THREE.Vector3(0, h / 2, 0));
        break;
      }
      case "bar": {
        grips.l = grips.r = true;
        const length = prop.length ?? 1.2;
        const holder = new THREE.Group();
        rod(holder, length, 0.016, chrome);
        const at = placeOf(prop, anchors);
        if (prop.posts ?? true) {
          for (const side of [-1, 1]) {
            const post = mesh(new THREE.BoxGeometry(0.06, at.y + 0.1, 0.06), frame, holder);
            post.position.set((side * length) / 2, -at.y / 2 + 0.05, 0);
            const base = mesh(new THREE.BoxGeometry(0.1, 0.04, 0.6), frame, holder);
            base.position.set((side * length) / 2, -at.y + 0.02, 0);
          }
          const top = mesh(new THREE.BoxGeometry(length + 0.06, 0.05, 0.05), frame, holder);
          top.position.y = 0.09;
        }
        holder.position.copy(at);
        holder.rotation.copy(turnOf(prop));
        group.add(holder);
        break;
      }
      case "cable": {
        const toFoot = prop.to === "r_foot" || prop.to === "l_foot";
        if (prop.to === "hands") grips.l = grips.r = true;
        else if (!toFoot) grips[prop.to === "r_hand" ? "r" : "l"] = true;
        const pulley = placeOf(prop.from, anchors);
        // A cable tower on the floor just beyond its pulley, seen from the user. A pulley
        // right above the user (a pulldown) hangs from a top beam off a tower in front.
        const away = pulley.clone().sub(anchors.pelvis).setY(0);
        const isAbove = away.length() < 0.35;
        if (isAbove) away.copy(worldAxis(rig.root, new THREE.Vector3(0, 0, 1)).setY(0));
        away.normalize();
        const towerAt = pulley.clone().addScaledVector(away, isAbove ? 0.6 : 0.1);
        const columnHeight = Math.max(pulley.y + 0.15, 2.1);
        const column = mesh(new THREE.BoxGeometry(0.14, columnHeight, 0.14), frame, group);
        column.position.set(towerAt.x, columnHeight / 2, towerAt.z);
        const base = mesh(new THREE.BoxGeometry(0.5, 0.04, 0.6), frame, group);
        base.position.set(towerAt.x, 0.02, towerAt.z);
        if (isAbove) {
          const beam = mesh(new THREE.BoxGeometry(0.1, 0.1, 0.7), frame, group);
          beam.position.copy(pulley.clone().addScaledVector(away, 0.3)).setY(pulley.y + 0.1);
          beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), away);
        }
        const wheel = mesh(new THREE.TorusGeometry(0.05, 0.015, 10, 24), steel, group);
        wheel.position.copy(pulley);
        const line = new THREE.BufferGeometry().setFromPoints([pulley, pulley.clone()]);
        const ends = line.getAttribute("position") as THREE.BufferAttribute;
        geometries.push(line);
        const lineMaterial = new THREE.LineBasicMaterial({ color: 0x9ca3af });
        materials.push(lineMaterial);
        const cable = new THREE.Line(line, lineMaterial);
        cable.frustumCulled = false;
        group.add(cable);
        const handle = new THREE.Group();
        if (toFoot) {
          // An ankle cuff: a padded strap round the lower shin.
          const cuff = mesh(new THREE.TorusGeometry(0.05, 0.018, 10, 24), padding, handle);
          cuff.rotation.x = Math.PI / 2;
        } else {
          rod(handle, prop.to === "hands" ? 0.5 : 0.12, 0.012, chrome);
        }
        group.add(handle);
        updates.push(() => {
          const left = worldOf(l.grip);
          const right = worldOf(r.grip);
          const ankle = (side: typeof l) => worldOf(side.ankle, new THREE.Vector3(0, 0.03, 0));
          const end =
            prop.to === "hands" ? midpoint(left, right)
            : prop.to === "r_hand" ? right
            : prop.to === "l_hand" ? left
            : ankle(prop.to === "r_foot" ? r : l);
          ends.setXYZ(1, end.x, end.y, end.z);
          ends.needsUpdate = true;
          handle.position.copy(end);
          if (toFoot) {
            const side = prop.to === "r_foot" ? r : l;
            handle.quaternion.setFromUnitVectors(Y_AXIS, worldOf(side.knee).sub(worldOf(side.ankle)).normalize());
          } else if (prop.to === "hands") {
            handle.scale.x = Math.max(1, (left.distanceTo(right) + 0.16) / 0.5);
            handle.quaternion.setFromUnitVectors(X_AXIS, left.sub(right).normalize());
          }
        });
        break;
      }
      case "mat": {
        const mat = mesh(new THREE.BoxGeometry(0.65, 0.012, 1.9), padding, group);
        mat.position.set(anchors.pelvis.x, 0.006, anchors.pelvis.z);
        break;
      }
      case "machine": {
        const machine = buildMachine(prop.model, placeOf(prop, anchors), turnOf(prop), rig, {
          mesh,
          looks: { steel, frame, padding, rubber, chrome },
        });
        group.add(machine.object);
        updates.push(machine.update);
        pedalTargets = machine.pedalTargets ?? pedalTargets;
        if (machine.grips.l) grips.l = true;
        if (machine.grips.r) grips.r = true;
        break;
      }
      case "pad": {
        const pad = mesh(new THREE.BoxGeometry(...prop.size), padding, group);
        updates.push(() => {
          if (prop.follow === "feet") {
            const at = midpoint(worldOf(l.ball), worldOf(r.ball)).add(worldAxis(l.ankle, Y_AXIS).multiplyScalar(-0.03));
            pad.position.copy(at);
            pad.quaternion.copy(l.ankle.getWorldQuaternion(new THREE.Quaternion()));
          } else {
            const joint = prop.follow === "thighs" ? "hip" : "knee";
            const local = new THREE.Vector3(0, prop.follow === "thighs" ? -0.32 : -0.33, prop.follow === "calves" ? -0.08 : 0.08);
            pad.position.copy(midpoint(worldOf(l[joint], local), worldOf(r[joint], local)));
            pad.quaternion.copy(l[joint].getWorldQuaternion(new THREE.Quaternion()));
          }
        });
        break;
      }
    }
  }

  return {
    group,
    update: () => {
      for (const update of updates) update();
    },
    barGrips: () => barGrips(),
    pedalTargets,
    plates,
    grips,
    dispose: () => {
      for (const geometry of geometries) geometry.dispose();
      for (const made of materials) made.dispose();
    },
  };
}
