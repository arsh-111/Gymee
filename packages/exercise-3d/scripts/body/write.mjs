// Packs the body into one binary file and a JSON header, named by content so they can be
// cached for a year (a new body gets a new name).
import { createHash } from "node:crypto";
import { mkdirSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/** Bytes per vertex; see `VERTEX_LAYOUT`. */
export const STRIDE = 24;

/** Where each attribute sits inside one interleaved vertex (byte offsets). */
export const VERTEX_LAYOUT = {
  position: { offset: 0, type: "int16", size: 3 }, // quantised over `bounds`
  normal: { offset: 8, type: "int8", size: 3 },
  skinIndex: { offset: 12, type: "uint8", size: 4 },
  skinWeight: { offset: 16, type: "uint8", size: 4 }, // sums to 255
  fibreAcross: { offset: 20, type: "int16", size: 1 }, // u in hundredths of a centimetre
  fibreAlong: { offset: 22, type: "uint8", size: 1 }, // t, 0..255
  tendon: { offset: 23, type: "uint8", size: 1 }, // 0..255
};

function quantise(value, lo, hi) {
  return Math.round(((value - lo) / (hi - lo)) * 65534 - 32767);
}

/** Writes `body-<hash>.bin` and `body-<hash>.json` into `dir`, removing older versions. */
export function writeBody(dir, parts, header) {
  const lo = [Infinity, Infinity, Infinity];
  const hi = [-Infinity, -Infinity, -Infinity];
  for (const part of parts) {
    for (let i = 0; i < part.positions.length; i++) {
      lo[i % 3] = Math.min(lo[i % 3], part.positions[i]);
      hi[i % 3] = Math.max(hi[i % 3], part.positions[i]);
    }
  }
  const vertexCount = parts.reduce((s, p) => s + p.positions.length / 3, 0);
  const indexCount = parts.reduce((s, p) => s + p.indices.length, 0);
  const vertexBytes = vertexCount * STRIDE;
  const buffer = new ArrayBuffer(vertexBytes + indexCount * 2);
  const view = new DataView(buffer);
  const indexView = new Uint16Array(buffer, vertexBytes, indexCount);
  let vertexStart = 0;
  let indexStart = 0;
  const entries = [];
  for (const part of parts) {
    const count = part.positions.length / 3;
    if (count > 65535) throw new Error(`${part.name} has too many vertices for 16-bit indices`);
    for (let i = 0; i < count; i++) {
      const at = (vertexStart + i) * STRIDE;
      for (let k = 0; k < 3; k++) {
        view.setInt16(at + 2 * k, quantise(part.positions[i * 3 + k], lo[k], hi[k]), true);
        view.setInt8(at + 8 + k, Math.round(part.normals[i * 3 + k] * 127));
      }
      for (let k = 0; k < 4; k++) {
        view.setUint8(at + 12 + k, part.skinIndex[i * 4 + k]);
        view.setUint8(at + 16 + k, part.skinWeight[i * 4 + k]);
      }
      const fibre = part.fibre?.[i];
      view.setInt16(at + 20, fibre ? Math.max(-32767, Math.min(32767, Math.round(fibre.u * 100))) : 0, true);
      view.setUint8(at + 22, fibre ? Math.round(fibre.t * 255) : 0);
      view.setUint8(at + 23, fibre ? Math.round(fibre.tendon * 255) : 0);
    }
    indexView.set(part.indices, indexStart);
    entries.push({
      name: part.name,
      kind: part.kind,
      group: part.group,
      side: part.side,
      vertexStart,
      vertexCount: count,
      indexStart,
      indexCount: part.indices.length,
    });
    vertexStart += count;
    indexStart += part.indices.length;
  }
  const bytes = new Uint8Array(buffer);
  const hash = createHash("sha256").update(bytes).digest("hex").slice(0, 10);
  const binName = `body-${hash}.bin`;
  const fullHeader = {
    format: 1,
    units: "cm",
    binary: binName,
    stride: STRIDE,
    layout: VERTEX_LAYOUT,
    bounds: { min: lo, max: hi },
    vertexCount,
    indexCount,
    indexOffset: vertexBytes,
    ...header,
    parts: entries,
  };
  mkdirSync(dir, { recursive: true });
  for (const old of readdirSync(dir)) if (/^body-[0-9a-f]+\.(bin|json)$/.test(old)) rmSync(join(dir, old));
  writeFileSync(join(dir, binName), bytes);
  const jsonName = `body-${hash}.json`;
  writeFileSync(join(dir, jsonName), JSON.stringify(fullHeader));
  return { jsonName, binName, bytes: bytes.length, vertexCount, indexCount };
}
