// Builds the anatomical body the exercise player uses, from the Z-Anatomy models.
// Run `npm run fetch-models -w @gymee/exercise-3d` once, then `npm run build-body -w @gymee/exercise-3d`.
//
// Output: apps/web/public/anatomy/body-<hash>.bin and .json, and src/body/asset.ts naming them.
// The model is CC BY-SA 4.0 (Z-Anatomy), based on BodyParts3D © DBCLS (CC BY-SA 2.1 Japan);
// the changed body we publish is shared under the same licence (see LICENSE-anatomy.md).
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as THREE from "three";
import { trapeziusGroup } from "./body/classify.mjs";
import { addBulk, fibreLayout, tendonAmount } from "./body/fibres.mjs";
import { findJoints, readLandmarkBones } from "./body/joints.mjs";
import { collectParts, compactMesh, mergeSkin, simplify, surfaceArea, triangleBudget } from "./body/meshes.mjs";
import { buildRig } from "./body/rig.mjs";
import { skinPart } from "./body/weights.mjs";
import { writeBody } from "./body/write.mjs";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const MODELS = {
  muscles: here("../models-source/MuscularSystem100.fbx"),
  skeleton: here("../models-source/SkeletalSystem100.fbx"),
  regions: here("../models-source/Regions of human body100.fbx"),
};
const OUT_DIR = here("../../../apps/web/public/anatomy");
const ASSET_FILE = here("../src/body/asset.ts");

function normalsOf(part) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(part.positions, 3));
  geometry.setIndex(new THREE.BufferAttribute(part.indices, 1));
  geometry.computeVertexNormals();
  return new Float32Array(geometry.attributes.position.count * 3).map(
    (_, i) => geometry.attributes.normal.array[i],
  );
}

/**
 * Forearm muscles carry their tendons on into the hand, where the hand's skin hides them;
 * left in, they poke through the back of the hand when the wrist bends. Drops triangles
 * lying wholly past the wrist.
 */
function trimPastWrist(part, joints) {
  const axis = joints.wrist.clone().sub(joints.elbow);
  const length = axis.length();
  axis.normalize();
  const past = (i) =>
    new THREE.Vector3().fromArray(part.positions, i * 3).sub(joints.elbow).dot(axis) > length + 0.4;
  const kept = [];
  for (let i = 0; i < part.indices.length; i += 3) {
    const tri = [part.indices[i], part.indices[i + 1], part.indices[i + 2]];
    if (!tri.every(past)) kept.push(...tri);
  }
  const compacted = compactMesh(part.positions, Uint32Array.from(kept));
  part.positions = compacted.positions;
  part.indices = compacted.indices;
}

/**
 * Right-side parts that reach the midline meet their mirrored copy there. Their normals must
 * point straight sideways-free at the join, or the two halves show a crease down the middle.
 */
function flattenAtMidline(part) {
  for (let i = 0; i < part.positions.length; i += 3) {
    if (Math.abs(part.positions[i]) > 0.15) continue;
    const [y, z] = [part.normals[i + 1], part.normals[i + 2]];
    const length = Math.hypot(y, z) || 1;
    part.normals[i] = 0;
    part.normals[i + 1] = y / length;
    part.normals[i + 2] = z / length;
  }
}

function bounds(points) {
  return new THREE.Box3().setFromPoints(points);
}

/** Points that the player keeps on the floor or in the hand, in centimetres. */
function anchors(joints, landmarks) {
  const heelZ = bounds(landmarks.get("calcaneus")).min.z;
  const soleY = joints.soleY;
  const toeTip = bounds(landmarks.get("distal_phalanx_of_first_finger_of_foot")).max.z;
  const knuckle = joints.fingers[2].knuckle;
  // The grip: the middle of the palm, a little in front of it (palms face +z when standing).
  const grip = joints.wrist.clone().lerp(knuckle, 0.62).add(new THREE.Vector3(0, 0, 2.4));
  return {
    heel: [joints.ankle.x, soleY, heelZ + 1.5],
    ball: [joints.toes.x, soleY, joints.toes.z],
    toe: [joints.toes.x + 1, soleY, toeTip],
    grip: grip.toArray(),
  };
}

async function main() {
  console.log("reading bones for the joints");
  const landmarks = readLandmarkBones(MODELS.skeleton);
  const joints = findJoints(landmarks);
  const scapulaTop = bounds(landmarks.get("scapula")).max.y;
  const rigList = buildRig(joints);
  const rig = new Map(rigList.map((b) => [b.name, b]));
  const order = new Map(rigList.map((b, i) => [b.name, i]));

  console.log("reading and simplifying the meshes");
  const pieces = await collectParts([
    [MODELS.muscles, ["muscle"]],
    [MODELS.skeleton, ["bone"]],
    [MODELS.regions, ["skin", "hair", "nail"]],
  ]);
  // The eye sits in the orbit; measured before the head's skin pieces are joined.
  const orbit = pieces.find((p) => p.name === "orbital_region");
  const eyeBox = bounds(Array.from({ length: orbit.positions.length / 3 }, (_, i) => new THREE.Vector3().fromArray(orbit.positions, i * 3)));
  const eye = eyeBox.getCenter(new THREE.Vector3()).add(new THREE.Vector3(0, 0, -0.9));
  const raw = mergeSkin(pieces);
  const parts = [];
  for (const part of raw) {
    const small = simplify(part, triangleBudget(part.kind, part.group, surfaceArea(part.positions, part.indices)));
    const made = { ...part, ...small };
    if (made.group === "trapezius") {
      const c = bounds(Array.from({ length: made.positions.length / 3 }, (_, i) => new THREE.Vector3().fromArray(made.positions, i * 3)));
      made.group = trapeziusGroup(c.getCenter(new THREE.Vector3()).y, scapulaTop);
    }
    if (made.group === "forearms") trimPastWrist(made, joints);
    if (made.kind === "muscle") {
      const layout = fibreLayout(made, joints);
      made.fibre = layout.map(({ u, t }) => ({ u, t, tendon: tendonAmount(made, t) }));
      addBulk(made, normalsOf(made), made.fibre);
    }
    made.normals = normalsOf(made);
    if (made.side === "r") flattenAtMidline(made);
    const skin = skinPart(made, rig, order, joints);
    made.skinIndex = skin.index;
    made.skinWeight = skin.weight;
    parts.push(made);
  }
  // Muscles first in the file, grouped, so the player can make one mesh per group.
  const rank = { muscle: 0, bone: 1, skin: 2, nail: 3, hair: 4 };
  parts.sort((a, b) => rank[a.kind] - rank[b.kind] || a.group.localeCompare(b.group) || a.name.localeCompare(b.name));

  const written = writeBody(OUT_DIR, parts, {
    source: {
      name: "Z-Anatomy",
      repository: "https://github.com/LluisV/Z-Anatomy",
      commit: "6c7f9016bd5899ac8edafd31b9900c151df42ed6",
      files: ["MuscularSystem100.fbx", "SkeletalSystem100.fbx", "Regions of human body100.fbx"],
      licence: "CC BY-SA 4.0; based on BodyParts3D © DBCLS (CC BY-SA 2.1 Japan). Changed by Gymee; shared under CC BY-SA 4.0.",
    },
    bones: rigList.map((b) => ({ name: b.name, side: b.side, head: b.head.toArray(), tail: b.tail.toArray(), ...(b.twist ? { twist: b.twist } : {}), ...(b.helper ? { helper: true } : {}) })),
    joints: {
      ...Object.fromEntries(
        Object.entries(joints)
          .filter(([, value]) => value instanceof THREE.Vector3)
          .map(([k, value]) => [k, value.toArray()]),
      ),
      headTop: joints.headTop,
      soleY: joints.soleY,
    },
    anchors: anchors(joints, landmarks),
    eye: { centre: eye.toArray(), radius: 1.2 },
  });
  writeFileSync(
    ASSET_FILE,
    `// Written by scripts/build-body.mjs. Do not edit: rebuild the body instead.\n` +
      `/** The anatomical body's header; it names the binary file next to it. */\n` +
      `export const BODY_HEADER_URL = "/anatomy/${written.jsonName}";\n`,
  );
  console.log(`wrote ${written.binName}: ${(written.bytes / 1e6).toFixed(2)} MB, ${written.vertexCount} vertices, ${written.indexCount / 3} triangles`);
}

await main();
