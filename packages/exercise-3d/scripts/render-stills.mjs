// Renders one still picture of every exercise (the brief: still pictures in lists, and the
// picture shown when a phone cannot draw 3D). Development only: run `make figures` first so
// apps/web/public/dev-library.json holds the library, then `make stills`.
// Writes apps/web/public/exercise-stills/<slug>.jpg from the package's viewing page.
import { mkdir, readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { createServer } from "vite";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const outDir = here("../../../apps/web/public/exercise-stills/");
const library = JSON.parse(await readFile(here("../../../apps/web/public/dev-library.json"), "utf8"));

/** The moment that shows the exercise best: the squeeze, or a hold's only pose. */
function stillPhase(movement) {
  return movement.squeeze_at ?? movement.keys[0].at;
}

await mkdir(outDir, { recursive: true });
const server = await createServer({ configFile: here("../dev/vite.config.ts"), server: { port: 5181, strictPort: true } });
await server.listen();
const browser = await chromium.launch({ args: ["--use-angle=gl", "--enable-unsafe-swiftshader"] });
const errors = [];
try {
  const page = await browser.newPage({ viewport: { width: 400, height: 500 } });
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto("http://localhost:5181/");
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 120_000 });
  for (const { slug, content } of library) {
    await page.evaluate(([s, p]) => window.__set(s, p, 0), [slug, stillPhase(content.movement)]);
    await page.screenshot({ path: `${outDir}${slug}.jpg`, type: "jpeg", quality: 80 });
  }
} finally {
  await browser.close();
  await server.close();
}
if (errors.length) {
  console.error(errors.join("\n"));
  process.exit(1);
}
console.log(`${library.length} stills in apps/web/public/exercise-stills/`);
