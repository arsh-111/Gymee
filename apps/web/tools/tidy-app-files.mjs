/** Runs after the phone app's build (`make app-files`) and puts its files right for shipping. */
import { readdirSync, renameSync, rmSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const FILES = fileURLToPath(new URL("../out", import.meta.url));

/** On Windows, Next 16.5.3 writes `__next.a/b/__PAGE__.txt` where its own pages ask for
 * `__next.a.b.__PAGE__.txt`, and a tapped link then opens a blank page. Other systems get the
 * right names, so there is nothing to move. Remove this once Next fixes it. */
function flatten(folder) {
  for (const entry of readdirSync(folder, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    const path = join(folder, entry.name);
    if (!entry.name.startsWith("__next.")) {
      flatten(path);
      continue;
    }
    for (const file of readdirSync(path, { recursive: true, withFileTypes: true })) {
      if (!file.isFile()) continue;
      const from = join(file.parentPath, file.name);
      renameSync(from, join(folder, relative(folder, from).split(sep).join(".")));
    }
    rmSync(path, { recursive: true });
  }
}
flatten(FILES);

// The exercise library before trainers approve it (EXL-8), written by `make figures`; and what
// only the website uses.
for (const name of [
  "dev-library.json",
  "entrance-sw.js",
  "entrance.webmanifest",
  "exercise-loops",
]) {
  rmSync(join(FILES, name), { recursive: true, force: true });
}
