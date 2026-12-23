import * as THREE from "three";
import type { Figure } from "./figure";
import type { Anchor, Place, Prop } from "./movement";

/**
 * Equipment for the figure (EXL-2): held equipment and cables follow the hands each
 * frame; benches, bars and boxes stay where the first pose puts them.
 */

export type Anchors = Record<Anchor, THREE.Vector3>;

export type PropRig = {
  group: THREE.Group;
  update: () => void;
  dispose: () => void;
};

const X_AXIS = new THREE.Vector3(1, 0, 0);
const Y_AXIS = new THREE.Vector3(0, 1, 0);
const DEG = Math.PI / 180;

function worldOf(object: THREE.Object3D, local = new THREE.Vector3()): THREE.Vector3 {
  return object.localToWorld(local.clone());
}

function midpoint(a: THREE.Vector3, b: THREE.Vector3): THREE.Vector3 {
  return a.clone().add(b).multiplyScalar(0.5);
}

/** The direction of an object's own axis in the world. */
function worldAxis(object: THREE.Object3D, axis: THREE.Vector3): THREE.Vector3 {
  return axis.clone().applyQuaternion(object.getWorldQuaternion(new THREE.Quaternion()));
}

/** Where the first pose's anchors are, for equipment that stays put. */
export function anchorsOf(figure: Figure): Anchors {
  figure.root.updateMatrixWorld(true);
  const { l, r } = figure.sides;
  return {
    feet: midpoint(worldOf(l.ball), worldOf(r.ball)),
    l_foot: worldOf(l.ball),
    r_foot: worldOf(r.ball),
    hands: midpoint(worldOf(l.grip), worldOf(r.grip)),
    pelvis: worldOf(figure.root),
    chest: worldOf(figure.chest, new THREE.Vector3(0, 0.12, 0)),
    head: worldOf(figure.head),
  };
}

function placeOf(place: Place, anchors: Anchors): THREE.Vector3 {
  const base = place.at
    ? anchors[place.at].clone()
    : new THREE.Vector3(...(place.pos ?? [0, 0, 0]));
  const made = base.add(new THREE.Vector3(...(place.offset ?? [0, 0, 0])));
  if (place.y != null) made.y = place.y;
  return made;
}

function turnOf(place: Place): THREE.Euler {
  const [x, y, z] = (place.rot ?? [0, 0, 0]).map((v) => v * DEG);
  return new THREE.Euler(x, y, z);
}

export function buildProps(props: Prop[], figure: Figure, anchors: Anchors): PropRig {
  const group = new THREE.Group();
  const geometries: THREE.BufferGeometry[] = [];
  const materials: THREE.Material[] = [];
  const updates: (() => void)[] = [];
  const { l, r } = figure.sides;

  function material(colour: number, metalness: number, roughness: number) {
    const made = new THREE.MeshStandardMaterial({ color: colour, metalness, roughness });
    materials.push(made);
    return made;
  }
  const metal = material(0x9ca3af, 0.7, 0.3);
  const iron = material(0x1f2937, 0.4, 0.5);
  const padding = material(0x334155, 0.05, 0.85);
  const frame = material(0x64748b, 0.5, 0.4);

  function mesh(geometry: THREE.BufferGeometry, look: THREE.Material, parent: THREE.Object3D) {
    geometries.push(geometry);
    const made = new THREE.Mesh(geometry, look);
    made.castShadow = true;
    made.receiveShadow = true;
    parent.add(made);
    return made;
  }

  /** A rod along X, centred on the group's origin. */
  function rod(parent: THREE.Object3D, length: number, radius: number, look: THREE.Material) {
    const made = mesh(new THREE.CylinderGeometry(radius, radius, length, 16), look, parent);
    made.rotation.z = Math.PI / 2;
    return made;
  }

  function barbell(length: number): THREE.Group {
    const made = new THREE.Group();
    rod(made, length, 0.014, metal);
    for (const side of [-1, 1]) {
      const plate = rod(made, 0.05, 0.225, iron);
      plate.position.x = side * (length / 2 - 0.22);
    }
    group.add(made);
    return made;
  }

  function dumbbell(): THREE.Group {
    const made = new THREE.Group();
    rod(made, 0.14, 0.016, metal);
    for (const side of [-1, 1]) {
      const head = rod(made, 0.07, 0.055, iron);
      head.position.x = side * 0.105;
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
        const bar = barbell(prop.length ?? 2.0);
        updates.push(() => {
          if (prop.hold === "hands") {
            const left = worldOf(l.grip);
            const right = worldOf(r.grip);
            holdAlong(bar, midpoint(left, right), left.sub(right));
          } else {
            const local = prop.hold === "back" ? [0, 0.22, -0.1] : [0, 0.2, 0.12];
            const at = worldOf(figure.chest, new THREE.Vector3(...local));
            holdAlong(bar, at, worldAxis(figure.chest, X_AXIS));
          }
        });
        break;
      }
      case "dumbbells": {
        for (const side of [l, r]) {
          const weight = dumbbell();
          // The handle runs across the palm: the hand's own Z axis.
          updates.push(() =>
            holdAlong(
              weight,
              worldOf(side.grip),
              worldAxis(side.wrist, new THREE.Vector3(0, 0, 1)),
            ),
          );
        }
        break;
      }
      case "dumbbell": {
        const weight = dumbbell();
        updates.push(() => {
          if (prop.hold === "chest") {
            const at = worldOf(figure.chest, new THREE.Vector3(0, 0.06, 0.2));
            holdAlong(weight, at, worldAxis(figure.chest, Y_AXIS));
          } else if (prop.hold === "hands") {
            const at = midpoint(worldOf(l.grip), worldOf(r.grip));
            holdAlong(weight, at.add(forearmsDown().multiplyScalar(0.06)), forearmsDown());
          } else {
            const side = prop.hold === "r_hand" ? r : l;
            holdAlong(
              weight,
              worldOf(side.grip),
              worldAxis(side.wrist, new THREE.Vector3(0, 0, 1)),
            );
          }
        });
        break;
      }
      case "kettlebell": {
        const bell = new THREE.Group();
        const ball = mesh(new THREE.SphereGeometry(0.1, 24, 16), iron, bell);
        ball.position.y = -0.14;
        const handle = mesh(new THREE.TorusGeometry(0.055, 0.012, 10, 24), iron, bell);
        handle.position.y = -0.02;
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
        if (incline > 0) {
          const seat = mesh(new THREE.BoxGeometry(0.3, 0.07, 0.4), padding, bench);
          seat.position.set(0, -0.035, 0.2);
          const back = mesh(new THREE.BoxGeometry(0.3, 0.07, 0.85), padding, bench);
          back.rotation.x = incline * DEG;
          back.position.set(
            0,
            Math.sin(incline * DEG) * 0.42 - 0.035,
            -Math.cos(incline * DEG) * 0.42,
          );
        } else {
          const top = mesh(new THREE.BoxGeometry(0.3, 0.07, length), padding, bench);
          top.position.y = -0.035;
        }
        const stand = mesh(new THREE.BoxGeometry(0.08, height - 0.07, 0.08), frame, bench);
        stand.position.y = -(height + 0.07) / 2;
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
        const length = prop.length ?? 1.2;
        const holder = new THREE.Group();
        rod(holder, length, 0.016, metal);
        const at = placeOf(prop, anchors);
        if (prop.posts ?? true) {
          for (const side of [-1, 1]) {
            const post = mesh(new THREE.CylinderGeometry(0.025, 0.025, at.y, 12), frame, holder);
            post.position.set((side * length) / 2, -at.y / 2, 0);
          }
        }
        holder.position.copy(at);
        holder.rotation.copy(turnOf(prop));
        group.add(holder);
        break;
      }
      case "cable": {
        const pulley = placeOf(prop.from, anchors);
        // A pulley above head height hangs from a short housing, so no column runs
        // through the person sitting under it (lat pulldown); a low one stands on a column.
        const isOverhead = pulley.y > 1.5;
        const columnHeight = isOverhead ? 0.3 : pulley.y + 0.15;
        const column = mesh(new THREE.BoxGeometry(0.14, columnHeight, 0.14), frame, group);
        column.position.set(
          pulley.x,
          isOverhead ? pulley.y + columnHeight / 2 : columnHeight / 2,
          pulley.z,
        );
        const wheel = mesh(new THREE.TorusGeometry(0.05, 0.015, 10, 24), metal, group);
        wheel.position.copy(pulley);
        const line = new THREE.BufferGeometry().setFromPoints([pulley, pulley.clone()]);
        const ends = line.getAttribute("position") as THREE.BufferAttribute;
        geometries.push(line);
        const lineMaterial = new THREE.LineBasicMaterial({ color: 0x111827 });
        materials.push(lineMaterial);
        const cable = new THREE.Line(line, lineMaterial);
        // The line moves every frame, so its first bounds would hide it by mistake.
        cable.frustumCulled = false;
        group.add(cable);
        const handle = new THREE.Group();
        rod(handle, prop.to === "hands" ? 0.5 : 0.12, 0.012, metal);
        group.add(handle);
        updates.push(() => {
          const left = worldOf(l.grip);
          const right = worldOf(r.grip);
          const end =
            prop.to === "hands" ? midpoint(left, right) : prop.to === "r_hand" ? right : left;
          ends.setXYZ(1, end.x, end.y, end.z);
          ends.needsUpdate = true;
          handle.position.copy(end);
          if (prop.to === "hands") {
            // The bar is as wide as the grip: a wide lat bar, or a short row handle.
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
      case "pad": {
        const pad = mesh(new THREE.BoxGeometry(...prop.size), padding, group);
        updates.push(() => {
          if (prop.follow === "feet") {
            // A plate under the soles, as on a leg press.
            const at = midpoint(worldOf(l.ball), worldOf(r.ball)).add(
              worldAxis(l.ankle, Y_AXIS).multiplyScalar(-0.03),
            );
            pad.position.copy(at);
            pad.quaternion.copy(l.ankle.getWorldQuaternion(new THREE.Quaternion()));
          } else {
            const joint = prop.follow === "thighs" ? "hip" : "knee";
            const local = new THREE.Vector3(
              0,
              prop.follow === "thighs" ? -0.34 : -0.36,
              prop.follow === "calves" ? -0.07 : 0.07,
            );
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
    dispose: () => {
      for (const geometry of geometries) geometry.dispose();
      for (const made of materials) made.dispose();
    },
  };
}
