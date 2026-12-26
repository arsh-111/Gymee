// Development aid: lists what the body would keep and how big it is after simplifying.
import { fileURLToPath } from "node:url";
import { collectParts, simplify, surfaceArea, triangleBudget } from "./meshes.mjs";

const dir = new URL("../../models-source/", import.meta.url);
const files = [
  ["MuscularSystem100.fbx", ["muscle"]],
  ["SkeletalSystem100.fbx", ["bone"]],
  ["Regions of human body100.fbx", ["skin", "hair", "nail"]],
].map(([f, kinds]) => [fileURLToPath(new URL(f, dir)), kinds]);
const parts = await collectParts(files);
const byGroup = new Map();
let verts = 0;
let tris = 0;
for (const part of parts) {
  const area = surfaceArea(part.positions, part.indices);
  const small = simplify(part, triangleBudget(part.kind, part.group, area));
  verts += small.positions.length / 3;
  tris += small.indices.length / 3;
  const entry = byGroup.get(part.group) ?? { n: 0, v: 0, names: [] };
  entry.n++;
  entry.v += small.positions.length / 3;
  entry.names.push(`${part.name}${part.side === "m" ? "*" : ""}`);
  byGroup.set(part.group, entry);
}
for (const [group, e] of byGroup) console.log(group.padEnd(11), e.n, e.v, e.names.join(", ").slice(0, 400));
console.log("parts", parts.length, "vertices", verts, "triangles", tris);
