import { fileURLToPath } from "node:url";
import { findJoints, readLandmarkBones } from "./joints.mjs";
const bones = readLandmarkBones(fileURLToPath(new URL("../../models-source/SkeletalSystem100.fbx", import.meta.url)));
const j = findJoints(bones);
const f = (v) => v.toArray().map((x) => x.toFixed(1)).join(", ");
for (const [k, v] of Object.entries(j)) {
  if (k === "fingers") for (const g of v) console.log(g.name, "base", f(g.base), "knuckle", f(g.knuckle), "mid", f(g.midJoint), "tip", f(g.tip));
  else console.log(k.padEnd(10), typeof v === "number" ? v.toFixed(1) : f(v));
}
