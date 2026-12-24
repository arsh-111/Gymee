// Reads the Z-Anatomy FBX files into plain welded, simplified meshes in world space.
import { readFileSync } from "node:fs";
import * as THREE from "three";
import { FBXLoader } from "three/examples/jsm/loaders/FBXLoader.js";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { MeshoptSimplifier } from "meshoptimizer";
import { classify, splitName } from "./classify.mjs";

/** Every mesh in one FBX file, with its world matrix already applied (centimetres, y up). */
export function readFbx(path) {
  const bytes = readFileSync(path);
  const root = new FBXLoader().parse(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), "");
  root.updateMatrixWorld(true);
  const found = [];
  root.traverse((object) => {
    if (!object.isMesh || !object.geometry.attributes.position) return;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", object.geometry.attributes.position.clone());
    if (object.geometry.index) geometry.setIndex(object.geometry.index.clone());
    geometry.applyMatrix4(object.matrixWorld);
    found.push({ raw: object.name, geometry });
  });
  return found;
}

/** Welds a mesh so neighbouring triangles share vertices (needed to simplify and to smooth). */
export function weld(geometry) {
  const welded = mergeVertices(geometry, 1e-3);
  return {
    positions: new Float32Array(welded.attributes.position.array),
    indices: new Uint32Array(welded.index.array),
  };
}

export function surfaceArea(positions, indices) {
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  let area = 0;
  for (let i = 0; i < indices.length; i += 3) {
    a.fromArray(positions, indices[i] * 3);
    b.fromArray(positions, indices[i + 1] * 3);
    c.fromArray(positions, indices[i + 2] * 3);
    area += b.sub(a).cross(c.sub(a)).length() / 2;
  }
  return area;
}

/**
 * Triangle budget per part (the brief: 1,500 to 4,000 for large visible muscles, 300 to 900
 * for small ones). Area is in square centimetres.
 */
export function triangleBudget(kind, group, area) {
  if (kind === "muscle") return Math.round(Math.min(4000, Math.max(300, area * 3.2)));
  if (kind === "bone") return Math.round(Math.min(1400, Math.max(60, area * 0.9)));
  if (kind === "hair") return group === "hair" ? 4000 : 400;
  if (kind === "nail") return 300;
  return { head: 9000, hand: 4500, foot: 3500 }[group] ?? 2000; // a whole skin area each
}

// Largest allowed change of shape when simplifying: 2.5 mm, below what shows at full-body view.
const SIMPLIFY_ERROR_CM = 0.25;

/** Keeps the shape within `error` of the original while cutting to the budget. */
export function simplify(mesh, targetTriangles) {
  const current = mesh.indices.length / 3;
  if (current <= targetTriangles) return compact(mesh.positions, mesh.indices);
  // Muscle edges stay exactly where they were, so borders such as the chest's edge along the
  // breastbone stay clean instead of turning jagged.
  const flags = mesh.kind === "muscle" ? ["ErrorAbsolute", "LockBorder"] : ["ErrorAbsolute"];
  const [indices] = MeshoptSimplifier.simplify(mesh.indices, mesh.positions, 3, targetTriangles * 3, SIMPLIFY_ERROR_CM, flags);
  return compact(mesh.positions, indices);
}

/** Drops vertices no triangle uses and renumbers the rest. */
export function compactMesh(positions, indices) {
  return compact(positions, indices);
}

function compact(positions, indices) {
  const remap = new Int32Array(positions.length / 3).fill(-1);
  const kept = [];
  const out = new Uint32Array(indices.length);
  for (let i = 0; i < indices.length; i++) {
    const v = indices[i];
    if (remap[v] === -1) {
      remap[v] = kept.length;
      kept.push(v);
    }
    out[i] = remap[v];
  }
  const packed = new Float32Array(kept.length * 3);
  kept.forEach((v, i) => packed.set(positions.subarray(v * 3, v * 3 + 3), i * 3));
  return { positions: packed, indices: out };
}

/**
 * Joins the pieces of one skin area (the head is forty region patches) into one welded
 * mesh, so shading runs smoothly across the region borders instead of showing seams.
 */
export function mergeSkin(parts) {
  const merged = new Map();
  const rest = [];
  for (const part of parts) {
    if (part.kind !== "skin") {
      rest.push(part);
      continue;
    }
    const key = `${part.group}:${part.side}`;
    const entry = merged.get(key) ?? { group: part.group, side: part.side, pieces: [] };
    entry.pieces.push(part);
    merged.set(key, entry);
  }
  for (const entry of merged.values()) {
    const positions = [];
    const indices = [];
    for (const piece of entry.pieces) {
      const offset = positions.length / 3;
      for (const value of piece.positions) positions.push(value);
      for (const i of piece.indices) indices.push(i + offset);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.setIndex(indices);
    const welded = mergeVertices(geometry, 0.02);
    rest.push({
      name: `${entry.group}_skin`,
      side: entry.side,
      kind: "skin",
      group: entry.group,
      positions: new Float32Array(welded.attributes.position.array),
      indices: new Uint32Array(welded.index.array),
    });
  }
  return rest;
}

/**
 * All kept parts: right side and midline only, classified. `files` maps each FBX path to the
 * kinds it may supply; the skeleton file also holds muscle attachment patches named like
 * muscles ("gluteus_maximus_musclee"), which must not be taken as muscles.
 */
export async function collectParts(files) {
  await MeshoptSimplifier.ready;
  const parts = [];
  for (const [file, kinds] of files) {
    for (const { raw, geometry } of readFbx(file)) {
      const { base, side } = splitName(raw);
      if (side === "l") continue;
      const what = classify(base);
      if (!what || !kinds.includes(what.kind)) continue;
      const welded = weld(geometry);
      if (welded.indices.length < 9) continue;
      parts.push({ name: base, side, ...what, ...welded });
    }
  }
  return parts;
}
