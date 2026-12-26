import type { BodyHeader, PartEntry, Vec3 } from "./format";

/**
 * Loading the anatomical body: fetches the header and its binary file, decodes them into
 * plain arrays in metres, and mirrors the right half to make the left.
 */

/** The body is drawn 1.78 m tall: an athletic man, a little taller than the 1.70 m model. */
export const BODY_HEIGHT_M = 1.78;

export type BodySource = { header: BodyHeader; buffer: ArrayBuffer };

/** A decoded part, ready to become geometry. Side "l" parts are mirrors of "r" parts. */
export type BodyPart = {
  name: string;
  kind: PartEntry["kind"];
  group: string;
  side: "r" | "l" | "m";
  positions: Float32Array;
  normals: Float32Array;
  /** Bone names, four per vertex, resolved to sided names ("r_thigh", "pelvis"). */
  skinBones: string[];
  skinWeights: Float32Array;
  /** Distance across the fibres in centimetres, position along the muscle, tendon amount. */
  fibre: Float32Array;
  indices: Uint16Array;
};

/**
 * Fetches the body. Both files have content-hashed names and are cached for a year, and the
 * offline cache keeps them after the first visit (B10).
 * @throws Error when either file cannot be fetched.
 */
export async function fetchBody(headerUrl: string, signal?: AbortSignal): Promise<BodySource> {
  const headerResponse = await fetch(headerUrl, { signal });
  if (!headerResponse.ok) throw new Error(`body header ${headerResponse.status}`);
  const header = (await headerResponse.json()) as BodyHeader;
  // The build writes both files with one hash (scripts/body/write.mjs), so the binary's address
  // comes from ours, never from downloaded text.
  const binaryUrl = headerUrl.replace(/\.json$/, ".bin");
  if (binaryUrl.slice(binaryUrl.lastIndexOf("/") + 1) !== header.binary) throw new Error("body header names a different file");
  const binaryResponse = await fetch(binaryUrl, { signal });
  if (!binaryResponse.ok) throw new Error(`body binary ${binaryResponse.status}`);
  return { header, buffer: await binaryResponse.arrayBuffer() };
}

let loading: Promise<BodySource> | null = null;

/** The body, downloaded once per page and shared by every player opened after. A failed
 * download is forgotten so the next player tries again (it may be back online). */
export function loadBody(headerUrl: string): Promise<BodySource> {
  loading ??= fetchBody(headerUrl).catch((error: unknown) => {
    loading = null;
    throw error;
  });
  return loading;
}

/** Centimetres in the file to metres on screen. */
export function metresPerCentimetre(header: BodyHeader): number {
  const tall = (header.joints.headTop as number) - (header.joints.soleY as number);
  return BODY_HEIGHT_M / tall;
}

/** A point from the header in metres, mirrored to the left side when asked. */
export function toMetres(header: BodyHeader, point: Vec3, mirror = false): [number, number, number] {
  const s = metresPerCentimetre(header);
  return [(mirror ? -point[0] : point[0]) * s, point[1] * s, point[2] * s];
}

/** Every part, decoded; right parts come back twice, once as themselves and once mirrored. */
export function decodeParts(source: BodySource): BodyPart[] {
  const { header, buffer } = source;
  const view = new DataView(buffer);
  const scale = metresPerCentimetre(header);
  const { min, max } = header.bounds;
  const parts: BodyPart[] = [];
  for (const entry of header.parts) {
    const decoded = decodeOne(view, buffer, header, entry, scale, min, max);
    if (entry.side === "m") {
      parts.push({ ...decoded, side: "m" });
      continue;
    }
    parts.push({ ...decoded, side: "r", skinBones: decoded.skinBones.map((b) => sided(header, b, "r")) });
    parts.push(mirror(decoded, header));
  }
  return parts;
}

function sided(header: BodyHeader, bone: string, side: "r" | "l"): string {
  const entry = header.bones.find((b) => b.name === bone);
  return entry?.side === "r" ? `${side}_${bone}` : bone;
}

function decodeOne(
  view: DataView,
  buffer: ArrayBuffer,
  header: BodyHeader,
  entry: PartEntry,
  scale: number,
  min: Vec3,
  max: Vec3,
): BodyPart {
  const n = entry.vertexCount;
  const positions = new Float32Array(n * 3);
  const normals = new Float32Array(n * 3);
  const skinBones: string[] = new Array(n * 4);
  const skinWeights = new Float32Array(n * 4);
  const fibre = new Float32Array(n * 3);
  const { stride, layout } = header;
  for (let i = 0; i < n; i++) {
    const at = (entry.vertexStart + i) * stride;
    for (let k = 0; k < 3; k++) {
      const q = view.getInt16(at + layout.position.offset + 2 * k, true);
      positions[i * 3 + k] = (((q + 32767) / 65534) * (max[k] - min[k]) + min[k]) * scale;
      normals[i * 3 + k] = view.getInt8(at + layout.normal.offset + k) / 127;
    }
    for (let k = 0; k < 4; k++) {
      skinBones[i * 4 + k] = header.bones[view.getUint8(at + layout.skinIndex.offset + k)].name;
      skinWeights[i * 4 + k] = view.getUint8(at + layout.skinWeight.offset + k) / 255;
    }
    fibre[i * 3] = view.getInt16(at + layout.fibreAcross.offset, true) / 100;
    fibre[i * 3 + 1] = view.getUint8(at + layout.fibreAlong.offset) / 255;
    fibre[i * 3 + 2] = view.getUint8(at + layout.tendon.offset) / 255;
  }
  const indices = new Uint16Array(buffer, header.indexOffset + entry.indexStart * 2, entry.indexCount).slice();
  return { name: entry.name, kind: entry.kind, group: entry.group, side: "r", positions, normals, skinBones, skinWeights, fibre, indices };
}

/** The left copy of a right part: x flipped, triangles turned so they still face outward. */
function mirror(part: BodyPart, header: BodyHeader): BodyPart {
  const positions = part.positions.slice();
  const normals = part.normals.slice();
  for (let i = 0; i < positions.length; i += 3) {
    positions[i] = -positions[i];
    normals[i] = -normals[i];
  }
  const indices = part.indices.slice();
  for (let i = 0; i < indices.length; i += 3) [indices[i + 1], indices[i + 2]] = [indices[i + 2], indices[i + 1]];
  return {
    ...part,
    side: "l",
    positions,
    normals,
    indices,
    skinBones: part.skinBones.map((b) => sided(header, b, "l")),
  };
}
