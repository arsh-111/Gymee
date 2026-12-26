/**
 * The shape of the body header written by `scripts/build-body.mjs` (`body-<hash>.json`).
 * Positions in the files are centimetres; the player works in metres.
 */

export type Vec3 = [number, number, number];

export type PartKind = "muscle" | "bone" | "skin" | "nail" | "hair";

/** Muscle groups the player can colour (the owner's brief, plus "other" for gap fillers). */
export const MUSCLE_GROUPS = [
  "chest",
  "abs",
  "obliques",
  "lats",
  "upperback",
  "lowback",
  "traps",
  "delts",
  "frontdelts",
  "reardelts",
  "biceps",
  "triceps",
  "forearms",
  "glutes",
  "quads",
  "hams",
  "calves",
  "hipflexors",
  "adductors",
  "abductors",
  "serratus",
  "neck",
  "shin",
  "cuff",
] as const;
export type MuscleGroup = (typeof MUSCLE_GROUPS)[number];

export type BoneEntry = {
  name: string;
  /** "r" bones are mirrored to make the left; "m" (midline) bones exist once. */
  side: "r" | "m";
  head: Vec3;
  tail: Vec3;
  /** Forearm twist bones: the share of the forearm's turn they follow. */
  twist?: number;
  helper?: boolean;
};

export type PartEntry = {
  name: string;
  kind: PartKind;
  group: string;
  side: "r" | "m";
  vertexStart: number;
  vertexCount: number;
  indexStart: number;
  indexCount: number;
};

type Attribute = { offset: number; type: "int16" | "int8" | "uint8"; size: number };

export type BodyHeader = {
  format: 1;
  units: "cm";
  binary: string;
  stride: number;
  layout: Record<
    "position" | "normal" | "skinIndex" | "skinWeight" | "fibreAcross" | "fibreAlong" | "tendon",
    Attribute
  >;
  bounds: { min: Vec3; max: Vec3 };
  vertexCount: number;
  indexCount: number;
  indexOffset: number;
  bones: BoneEntry[];
  joints: Record<string, Vec3 | number>;
  anchors: { heel: Vec3; ball: Vec3; toe: Vec3; grip: Vec3 };
  eye: { centre: Vec3; radius: number };
  parts: PartEntry[];
  source: { name: string; repository: string; commit: string; licence: string };
};
