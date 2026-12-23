// Merge a JSON fragment into src/messages/en.json: node scripts-merge-messages.mjs fragment.json
import { readFileSync, writeFileSync } from "node:fs";
const target = "src/messages/en.json";
const base = JSON.parse(readFileSync(target, "utf8"));
const extra = JSON.parse(readFileSync(process.argv[2], "utf8"));
function merge(a, b) {
  for (const [k, v] of Object.entries(b)) {
    a[k] = typeof v === "object" && v !== null && typeof a[k] === "object" ? merge(a[k], v) : v;
  }
  return a;
}
writeFileSync(target, JSON.stringify(merge(base, extra), null, 2) + "\n");
