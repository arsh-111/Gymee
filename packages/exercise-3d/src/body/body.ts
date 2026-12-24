import * as THREE from "three";
import { createMuscleMaterial, type MuscleMaterial } from "../materials/muscle";
import {
  createBoneMaterial,
  createEye,
  createHairMaterial,
  createNailMaterial,
  createSkinMaterial,
} from "../materials/surfaces";
import type { MuscleGroup } from "./format";
import { decodeParts, toMetres, type BodyPart, type BodySource } from "./load";
import { buildRig, type Rig } from "./rig";

/**
 * The whole anatomical body: the rig plus one skinned mesh per muscle group (so each group
 * can be coloured on its own), and one each for bones, skin, hair and nails.
 */
export type Body = {
  rig: Rig;
  /** Everything to add to the scene. */
  object: THREE.Group;
  muscles: Map<MuscleGroup | "other", { mesh: THREE.SkinnedMesh; material: MuscleMaterial }>;
  /** Moves the skin to the current pose; call once per drawn frame after `rig.apply`. */
  update: () => void;
  dispose: () => void;
};

type Buffers = {
  positions: number[];
  normals: number[];
  skinIndex: number[];
  skinWeight: number[];
  fibre: number[];
  indices: number[];
};

function emptyBuffers(): Buffers {
  return { positions: [], normals: [], skinIndex: [], skinWeight: [], fibre: [], indices: [] };
}

function append(into: Buffers, part: BodyPart, boneIndex: Map<string, number>): void {
  const offset = into.positions.length / 3;
  for (let i = 0; i < part.positions.length; i++) {
    into.positions.push(part.positions[i]);
    into.normals.push(part.normals[i]);
    into.fibre.push(part.fibre[i]);
  }
  for (let i = 0; i < part.skinBones.length; i++) {
    const index = boneIndex.get(part.skinBones[i]);
    if (index === undefined) throw new Error(`body bone ${part.skinBones[i]} is missing`);
    into.skinIndex.push(index);
    into.skinWeight.push(part.skinWeights[i]);
  }
  for (let i = 0; i < part.indices.length; i++) into.indices.push(part.indices[i] + offset);
}

function geometryOf(buffers: Buffers): THREE.BufferGeometry {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(buffers.positions, 3));
  geometry.setAttribute("normal", new THREE.Float32BufferAttribute(buffers.normals, 3));
  geometry.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(buffers.skinIndex, 4));
  geometry.setAttribute("skinWeight", new THREE.Float32BufferAttribute(buffers.skinWeight, 4));
  geometry.setAttribute("fibre", new THREE.Float32BufferAttribute(buffers.fibre, 3));
  geometry.setIndex(buffers.indices);
  geometry.computeBoundingSphere();
  return geometry;
}

/** Builds the body from a fetched source. Throws if the file names a bone the rig lacks. */
export function createBody(source: BodySource): Body {
  const rig = buildRig(source.header);
  const parts = decodeParts(source);
  const object = new THREE.Group();
  object.name = "anatomy";
  object.add(rig.root);

  const byGroup = new Map<string, Buffers>();
  const rest = { bone: emptyBuffers(), skin: emptyBuffers(), hair: emptyBuffers(), nail: emptyBuffers() };
  for (const part of parts) {
    if (part.kind === "muscle") {
      const buffers = byGroup.get(part.group) ?? emptyBuffers();
      append(buffers, part, rig.boneIndex);
      byGroup.set(part.group, buffers);
    } else {
      append(rest[part.kind], part, rig.boneIndex);
    }
  }

  const geometries: THREE.BufferGeometry[] = [];
  const materials: THREE.Material[] = [];
  const skinned = (geometry: THREE.BufferGeometry, material: THREE.Material, name: string) => {
    const mesh = new THREE.SkinnedMesh(geometry, material);
    mesh.name = name;
    mesh.bind(rig.skeleton, new THREE.Matrix4());
    // The bones move the mesh far from its rest bounds, so never cull it.
    mesh.frustumCulled = false;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    object.add(mesh);
    geometries.push(geometry);
    materials.push(material);
    return mesh;
  };

  const muscles: Body["muscles"] = new Map();
  for (const [group, buffers] of byGroup) {
    const material = createMuscleMaterial();
    muscles.set(group as MuscleGroup, { mesh: skinned(geometryOf(buffers), material, group), material });
  }
  skinned(geometryOf(rest.bone), createBoneMaterial(), "bones");
  skinned(geometryOf(rest.skin), createSkinMaterial(), "skin");
  skinned(geometryOf(rest.hair), createHairMaterial(), "hair");
  skinned(geometryOf(rest.nail), createNailMaterial(), "nails");

  // Eyes ride on the head joint (the head bone has no correction, so they line up).
  const { header } = source;
  const headBase = new THREE.Vector3(...toMetres(header, header.joints.headBase as [number, number, number]));
  const eyeRadius = header.eye.radius * (toMetres(header, [1, 0, 0])[0] || 0.01);
  const eyes = (["r", "l"] as const).map((side) => {
    const made = createEye(eyeRadius);
    made.eye.position.set(...toMetres(header, header.eye.centre, side === "l")).sub(headBase);
    rig.head.add(made.eye);
    return made;
  });

  return {
    rig,
    object,
    muscles,
    update: () => {
      rig.update();
    },
    dispose: () => {
      for (const geometry of geometries) geometry.dispose();
      for (const material of materials) material.dispose();
      for (const eye of eyes) eye.dispose();
      rig.skeleton.dispose();
    },
  };
}
