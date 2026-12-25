import * as THREE from "three";
import type { Body } from "../body/body";

/** The watch parts the exercise data names (content.py `WatchPart`). */
export type WatchPart =
  | "lower_back"
  | "upper_back"
  | "neck"
  | "shoulders"
  | "elbows"
  | "wrists"
  | "hips"
  | "knees"
  | "ankles"
  | "core";

/**
 * Where on the body the yellow "Keep an eye on" label points (EXL-11). Paired joints use the
 * side nearer the camera, so the line never runs behind the body.
 */
export function watchPoint(body: Body, part: WatchPart, eye: THREE.Vector3): THREE.Vector3 {
  const { rig } = body;
  const at = (o: THREE.Object3D) => o.getWorldPosition(new THREE.Vector3());
  const nearer = (pick: (s: Body["rig"]["sides"]["l"]) => THREE.Object3D) => {
    const left = at(pick(rig.sides.l));
    const right = at(pick(rig.sides.r));
    return left.distanceTo(eye) <= right.distanceTo(eye) ? left : right;
  };
  switch (part) {
    case "lower_back":
      return at(rig.root).lerp(at(rig.chest), 0.4);
    case "core":
      return at(rig.root).lerp(at(rig.chest), 0.5);
    case "upper_back":
      return at(rig.chest);
    case "neck":
      return at(rig.chest).lerp(at(rig.head), 0.6);
    case "shoulders":
      return nearer((s) => s.shoulder);
    case "elbows":
      return nearer((s) => s.elbow);
    case "wrists":
      return nearer((s) => s.grip);
    case "hips":
      return nearer((s) => s.hip);
    case "knees":
      return nearer((s) => s.knee);
    case "ankles":
      return nearer((s) => s.ankle);
  }
}
