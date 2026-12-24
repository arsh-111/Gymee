import * as THREE from "three";
import type { Rig, Side } from "../body/rig";
import type { MachineModel } from "../movement/movement";

/**
 * Gym machines (EXL-2), built like the real thing from steel tube, padding and plates. The
 * machine's own origin is where the person sits or stands, facing +Z; fixed parts stay put
 * and the moving parts (levers, handles, seat carriage, pedals, wheel) follow the body each
 * frame so hands and feet are always exactly on them. A bike works the other way round: its
 * pedals turn on a true circle and the feet are moved onto them (see `pedalTargets`).
 */

export type Kit = {
  mesh: (geometry: THREE.BufferGeometry, look: THREE.Material, parent: THREE.Object3D) => THREE.Mesh;
  looks: { steel: THREE.Material; frame: THREE.Material; padding: THREE.Material; rubber: THREE.Material; chrome: THREE.Material };
};

export type Machine = {
  object: THREE.Group;
  update: () => void;
  /** Where each foot must be at this point of the loop (bike pedals), or null. */
  pedalTargets: ((phase: number) => Record<Side, THREE.Vector3>) | null;
  /** True for each hand the machine gives something to hold. */
  grips: Record<Side, boolean>;
};

const Y_AXIS = new THREE.Vector3(0, 1, 0);
const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

function worldOf(object: THREE.Object3D, local = new THREE.Vector3()): THREE.Vector3 {
  return object.localToWorld(local.clone());
}

export function buildMachine(model: MachineModel, at: THREE.Vector3, turn: THREE.Euler, rig: Rig, kit: Kit): Machine {
  const object = new THREE.Group();
  object.position.copy(at);
  object.rotation.copy(turn);
  object.updateMatrixWorld(true);
  const { steel, frame, padding, rubber, chrome } = kit.looks;
  const floorY = -at.y;
  const updates: (() => void)[] = [];
  const grips: Record<Side, boolean> = { l: false, r: false };
  let pedalTargets: Machine["pedalTargets"] = null;
  const { l, r } = rig.sides;

  /** A box with its centre at (x, y, z) in the machine's frame. */
  function block(size: [number, number, number], x: number, y: number, z: number, look = frame, tilt = 0) {
    const made = kit.mesh(new THREE.BoxGeometry(...size), look, object);
    made.position.set(x, y, z);
    made.rotation.x = tilt;
    return made;
  }

  /** A tube between two points, re-aimed each frame when its ends move. */
  function tube(radius: number, look: THREE.Material = steel) {
    const made = kit.mesh(new THREE.CylinderGeometry(radius, radius, 1, 14), look, object);
    return (a: THREE.Vector3, b: THREE.Vector3) => {
      made.position.copy(a).add(b).multiplyScalar(0.5);
      made.quaternion.setFromUnitVectors(Y_AXIS, b.clone().sub(a).normalize());
      made.scale.set(1, Math.max(0.001, a.distanceTo(b)), 1);
    };
  }

  const toLocal = (world: THREE.Vector3) => object.worldToLocal(world.clone());
  const hand = (side: Side) => toLocal(worldOf(rig.sides[side].grip));

  /** Seat pad at the origin, a backrest behind it, and a base on the floor. */
  function seatWithBack(recline = 0) {
    block([0.42, 0.08, 0.42], 0, -0.04, 0.02, padding);
    const back = block([0.4, 0.62, 0.08], 0, 0.36, -0.2 - Math.sin(recline) * 0.3, padding, -recline);
    back.position.y = 0.36 * Math.cos(recline);
    block([0.08, -floorY - 0.08, 0.08], 0, (floorY - 0.08) / 2, 0.02);
    block([0.5, 0.05, 1.1], 0, floorY + 0.025, -0.15);
  }

  /** A weight stack in its guarded tower, standing behind the user. */
  function weightStack(z: number) {
    const height = 1.6;
    for (const x of [-0.22, 0.22]) block([0.06, height, 0.06], x, floorY + height / 2, z);
    block([0.5, 0.06, 0.12], 0, floorY + height, z);
    for (let i = 0; i < 10; i++) block([0.34, 0.045, 0.16], 0, floorY + 0.06 + i * 0.05, z, rubber);
    for (const x of [-0.09, 0.09]) block([0.012, height - 0.1, 0.012], x, floorY + height / 2, z, chrome);
  }

  switch (model) {
    case "chest_press": {
      seatWithBack();
      weightStack(-0.55);
      // Plate-loaded style levers: they pivot high behind the backrest and come forward
      // round the body to the handles, one per hand.
      for (const side of ["l", "r"] as const) {
        grips[side] = true;
        const x = side === "l" ? 0.32 : -0.32;
        block([0.07, 1.25 - floorY, 0.07], x, (1.25 + floorY) / 2, -0.4);
        const pivot = v(x, 1.25, -0.4);
        const upper = tube(0.025);
        const lower = tube(0.025);
        const handle = tube(0.016, rubber);
        updates.push(() => {
          const at = hand(side);
          const elbow = v(x * 1.3, at.y + 0.05, at.z - 0.25);
          upper(pivot, elbow);
          lower(elbow, at);
          handle(at.clone().add(v(0, -0.07, 0)), at.clone().add(v(0, 0.07, 0)));
        });
      }
      break;
    }
    case "pec_deck": {
      seatWithBack();
      weightStack(-0.55);
      block([0.07, 1.45 - floorY, 0.07], 0, (1.45 + floorY) / 2, -0.32);
      block([0.7, 0.06, 0.06], 0, 1.45, -0.32);
      // Each arm turns about a vertical axis above the shoulder: out level from the
      // pivot, then down to the upright handle in the hand.
      for (const side of ["l", "r"] as const) {
        grips[side] = true;
        const pivot = v(side === "l" ? 0.2 : -0.2, 1.45, -0.2);
        const out = tube(0.02);
        const down = tube(0.02);
        const handle = tube(0.017, rubber);
        updates.push(() => {
          const at = hand(side);
          const top = v(at.x, pivot.y, at.z);
          out(pivot, top);
          down(top, at.clone().add(v(0, 0.08, 0)));
          handle(at.clone().add(v(0, -0.09, 0)), at.clone().add(v(0, 0.09, 0)));
        });
      }
      break;
    }
    case "hip_abduction":
    case "hip_adduction": {
      seatWithBack(0.35);
      // Handles beside the seat for the hands.
      for (const x of [-0.27, 0.27]) {
        block([0.04, 0.2, 0.04], x, 0.0, 0.08, frame);
        tube(0.016, rubber)(v(x, 0.1, -0.02), v(x, 0.1, 0.18));
      }
      // Pads against the outside (abduction) or inside (adduction) of each knee, on arms
      // that pivot under the front of the seat.
      const outward = model === "hip_abduction" ? 1 : -1;
      for (const side of ["l", "r"] as const) {
        const s = rig.sides[side];
        const sideSign = side === "l" ? 1 : -1;
        const pad = kit.mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.22, 16), padding, object);
        const arm = tube(0.022);
        updates.push(() => {
          const knee = toLocal(worldOf(s.knee));
          const at = knee.clone().add(v(sideSign * outward * 0.09, 0, -0.02));
          pad.position.copy(at);
          arm(v(sideSign * 0.06, -0.12, 0.2), at.clone().add(v(0, -0.08, 0)));
        });
      }
      break;
    }
    case "preacher": {
      // A seat, and in front a pad laid under the upper arms as the first pose holds them,
      // so the arms rest on it exactly. Its post stands on the base.
      block([0.36, 0.08, 0.36], 0, -0.04, 0, padding);
      block([0.08, -floorY - 0.08, 0.08], 0, (floorY - 0.08) / 2, 0);
      const upper = (side: Side) => {
        const s = rig.sides[side];
        return { shoulder: toLocal(worldOf(s.shoulder)), elbow: toLocal(worldOf(s.elbow)) };
      };
      const [left, right] = [upper("l"), upper("r")];
      const top = left.shoulder.clone().add(right.shoulder).multiplyScalar(0.5);
      const bottom = left.elbow.clone().add(right.elbow).multiplyScalar(0.5);
      const along = bottom.clone().sub(top);
      const tilt = Math.atan2(-along.y, along.z);
      // Under the arms: the back of the upper arm is about 5 cm below its axis.
      const centre = top.clone().lerp(bottom, 0.62).add(v(0, -0.06 * Math.cos(tilt), -0.06 * Math.sin(tilt)));
      const pad = block([0.52, 0.06, along.length() * 0.85], 0, 0, 0, padding);
      pad.position.copy(centre);
      pad.rotation.x = tilt;
      block([0.06, centre.y - floorY - 0.05, 0.06], 0, (centre.y + floorY) / 2 - 0.05, centre.z + 0.05);
      block([0.5, 0.05, centre.z + 0.4], 0, floorY + 0.025, centre.z / 2);
      break;
    }
    case "back_extension": {
      // A 45-degree Roman chair: hip pad at the origin (the front of the hips), and the
      // foot plate and heel roller where the first pose puts the feet, so they meet exactly.
      block([0.42, 0.08, 0.3], 0, -0.04, 0.02, padding, -Math.PI / 4);
      const sole = toLocal(worldOf(r.heel)).add(toLocal(worldOf(l.heel))).multiplyScalar(0.5);
      const ball = toLocal(worldOf(r.ball)).add(toLocal(worldOf(l.ball))).multiplyScalar(0.5);
      const ankle = toLocal(worldOf(r.ankle)).add(toLocal(worldOf(l.ankle))).multiplyScalar(0.5);
      const plateAt = sole.clone().add(ball).multiplyScalar(0.5);
      const slope = Math.atan2(ball.y - sole.y, ball.z - sole.z);
      const plate = block([0.4, 0.03, 0.3], 0, 0, 0, frame);
      plate.rotation.x = -slope;
      plate.position.copy(plateAt).add(v(0, -0.02, 0));
      const roller = kit.mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.36, 16), padding, object);
      roller.rotation.z = Math.PI / 2;
      roller.position.copy(ankle).add(v(0, 0.02, -0.09));
      tube(0.035)(v(0, -0.2, -0.05), plateAt.clone().add(v(0, -0.06, -0.05)));
      tube(0.035)(plateAt.clone().add(v(0, -0.06, -0.05)), v(0, floorY + 0.03, plateAt.z - 0.1));
      tube(0.035)(v(0, -0.2, -0.05), v(0, floorY + 0.03, 0.2));
      block([0.6, 0.05, Math.abs(plateAt.z) + 0.6], 0, floorY + 0.025, plateAt.z / 2 + 0.05);
      break;
    }
    case "treadmill": {
      // Origin on the belt under the runner. Belt 0.18 m up, console and rails ahead.
      const belt = -floorY;
      block([0.62, 0.02, 1.6], 0, -0.01, 0.05, rubber);
      block([0.82, belt, 1.8], 0, floorY + belt / 2 - 0.011, 0.05, frame);
      for (const x of [-0.38, 0.38]) {
        block([0.05, 1.15, 0.05], x, 0.575, 0.85);
        block([0.04, 0.04, 0.45], x, 1.0, 0.62, chrome);
      }
      block([0.8, 0.28, 0.12], 0, 1.18, 0.9, frame, -0.4);
      break;
    }
    case "bike": {
      // Origin at the saddle. The crank sits a little ahead of and well below it, as on a
      // road bike, so the leg is nearly straight with the pedal at the bottom.
      const crank = v(0, -0.58, 0.2);
      const crankLength = 0.17;
      block([0.24, 0.06, 0.28], 0, -0.03, -0.02, padding);
      tube(0.03)(v(0, -0.06, 0), crank);
      tube(0.035)(crank, v(0, floorY + 0.05, 0.75));
      tube(0.035)(crank, v(0, floorY + 0.05, -0.2));
      block([0.5, 0.05, 1.2], 0, floorY + 0.025, 0.3);
      tube(0.03)(v(0, floorY + 0.05, 0.75), v(0, 0.15, 0.72));
      tube(0.02, rubber)(v(-0.25, 0.15, 0.72), v(0.25, 0.15, 0.72));
      const wheel = kit.mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.05, 32), rubber, object);
      wheel.rotation.z = Math.PI / 2;
      wheel.position.set(0, floorY + 0.3, 0.72);
      const arms = { l: tube(0.014, chrome), r: tube(0.014, chrome) };
      const pedals = {
        l: kit.mesh(new THREE.BoxGeometry(0.1, 0.02, 0.06), rubber, object),
        r: kit.mesh(new THREE.BoxGeometry(0.1, 0.02, 0.06), rubber, object),
      };
      const around = (side: Side, phase: number) => {
        // The two pedals are half a turn apart; the loop's phase is one full turn.
        const angle = 2 * Math.PI * (phase + (side === "l" ? 0.5 : 0));
        const x = side === "l" ? 0.11 : -0.11;
        return v(x, crank.y + crankLength * Math.cos(angle), crank.z + crankLength * Math.sin(angle));
      };
      let lastPhase = 0;
      pedalTargets = (phase) => {
        lastPhase = phase;
        return { l: object.localToWorld(around("l", phase)), r: object.localToWorld(around("r", phase)) };
      };
      updates.push(() => {
        for (const side of ["l", "r"] as const) {
          const at = around(side, lastPhase);
          arms[side](v(at.x * 0.5, crank.y, crank.z), at);
          pedals[side].position.copy(at);
        }
      });
      break;
    }
    case "rower": {
      // Origin on the seat at the catch. A long rail on the floor, the flywheel at the
      // front, the foot stretcher between; the seat slides with the hips and the chain
      // runs from the flywheel to the handle in the hands.
      block([0.12, 0.06, 2.4], 0, floorY + 0.25, 0.2, frame);
      block([0.5, 0.05, 0.1], 0, floorY + 0.025, -0.95);
      const fan = kit.mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.16, 32), frame, object);
      fan.rotation.z = Math.PI / 2;
      fan.position.set(0, floorY + 0.4, 1.25);
      // The foot stretcher goes under the first-pose (catch) feet, so they meet exactly.
      const heels = toLocal(worldOf(l.heel)).add(toLocal(worldOf(r.heel))).multiplyScalar(0.5);
      const balls = toLocal(worldOf(l.ball)).add(toLocal(worldOf(r.ball))).multiplyScalar(0.5);
      const stretcher = block([0.42, 0.03, 0.26], 0, 0, 0, frame);
      stretcher.rotation.x = -Math.atan2(balls.y - heels.y, balls.z - heels.z);
      stretcher.position.copy(heels.clone().add(balls).multiplyScalar(0.5)).add(v(0, -0.03, 0));
      tube(0.03)(stretcher.position.clone().add(v(0, -0.08, 0)), v(0, floorY + 0.28, stretcher.position.z));
      const seat = block([0.3, 0.06, 0.28], 0, -0.03, 0, padding);
      const chain = tube(0.005, steel);
      const handle = tube(0.016, rubber);
      grips.l = grips.r = true;
      updates.push(() => {
        const hips = toLocal(worldOf(rig.root));
        seat.position.z = hips.z;
        const left = hand("l");
        const right = hand("r");
        const middle = left.clone().add(right).multiplyScalar(0.5);
        chain(v(0, floorY + 0.5, 1.1), middle);
        handle(left.clone().add(v(0.06, 0, 0)), right.clone().add(v(-0.06, 0, 0)));
      });
      break;
    }
    case "leg_press": {
      // The sled of a 45-degree leg press: a foot plate that rides two rails running from
      // the seat out past the straight-legged feet, with weight horns on its sides. The
      // plate keeps the feet's first-pose angle and slides with them; the seat is a bench.
      const soleOf = (side: Side) => {
        const s = rig.sides[side];
        return toLocal(worldOf(s.ball)).add(toLocal(worldOf(s.heel))).multiplyScalar(0.5);
      };
      const hips = toLocal(worldOf(rig.root));
      const reach = soleOf("l").add(soleOf("r")).multiplyScalar(0.5);
      const rail = reach.clone().sub(hips).normalize();
      const turn = new THREE.Quaternion().setFromUnitVectors(v(0, 0, 1), rail.clone().negate());
      const sled = new THREE.Group();
      sled.quaternion.copy(turn);
      object.add(sled);
      const plate = kit.mesh(new THREE.BoxGeometry(0.7, 0.55, 0.04), frame, sled);
      plate.position.z = -0.03;
      for (const x of [-0.42, 0.42]) {
        const horn = kit.mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.25, 12), chrome, sled);
        horn.rotation.z = Math.PI / 2;
        horn.position.set(x, -0.22, -0.3);
        // Kept low and behind the foot plate so the feet on it stay in view.
        const disc = kit.mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.05, 32), rubber, sled);
        disc.rotation.z = Math.PI / 2;
        disc.position.set(x * 1.05, -0.22, -0.3);
      }
      for (const x of [-0.3, 0.3]) {
        const from = hips.clone().addScaledVector(rail, 0.45).add(v(x, -0.32, 0));
        tube(0.03, chrome)(from, reach.clone().addScaledVector(rail, 0.5).add(v(x, -0.32, 0)));
        tube(0.04)(from, v(x, floorY, from.z));
        const end = reach.clone().addScaledVector(rail, 0.5).add(v(x, -0.32, 0));
        tube(0.04)(end, v(x, floorY, end.z));
      }
      updates.push(() => {
        const at = soleOf("l").add(soleOf("r")).multiplyScalar(0.5);
        // Only along the rails: the sled cannot move sideways or off its track.
        sled.position.copy(reach).addScaledVector(rail, at.clone().sub(reach).dot(rail));
      });
      break;
    }
    case "ab_wheel": {
      // The wheel rolls under the hands; it turns by the distance it travels.
      const wheel = kit.mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.06, 32), rubber, object);
      const axle = tube(0.012, chrome);
      grips.l = grips.r = true;
      let startZ: number | null = null;
      updates.push(() => {
        const left = hand("l");
        const right = hand("r");
        const middle = left.clone().add(right).multiplyScalar(0.5);
        startZ ??= middle.z;
        wheel.position.set(middle.x, floorY + 0.09, middle.z);
        wheel.rotation.set((middle.z - startZ) / 0.09, 0, Math.PI / 2);
        axle(v(left.x + 0.05, floorY + 0.09, middle.z), v(right.x - 0.05, floorY + 0.09, middle.z));
      });
      break;
    }
  }

  return {
    object,
    update: () => {
      for (const update of updates) update();
    },
    pedalTargets,
    grips,
  };
}
