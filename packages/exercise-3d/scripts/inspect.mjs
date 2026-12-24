// One-off look at what each FBX holds: mesh names, vertex counts, bounds.
import { readFileSync } from "node:fs";
import { FBXLoader } from "three/examples/jsm/loaders/FBXLoader.js";
import * as THREE from "three";
const file = process.argv[2];
const buf = readFileSync(file);
const root = new FBXLoader().parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), "");
root.updateMatrixWorld(true);
let n = 0, verts = 0;
const box = new THREE.Box3();
const names = [];
root.traverse((o) => {
  if (!o.isMesh) return;
  n++;
  const c = o.geometry.attributes.position.count;
  verts += c;
  const b = new THREE.Box3().setFromObject(o);
  box.union(b);
  names.push(`${c}\t${o.name}\t${b.min.toArray().map((v) => v.toFixed(1)).join(",")} .. ${b.max.toArray().map((v) => v.toFixed(1)).join(",")}`);
});
console.log("meshes", n, "verts", verts, "bounds", box.min.toArray(), box.max.toArray());
console.log(names.join("\n"));
