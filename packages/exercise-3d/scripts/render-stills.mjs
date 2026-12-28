// Renders one still picture of every exercise (the brief: still pictures in lists, and the
// picture shown when a phone cannot draw 3D). Development only: run `make figures` first so
// apps/web/public/dev-library.json holds the library, then `make stills`.
// Writes apps/web/public/exercise-stills/<slug>.jpg from the package's viewing page, and one
// repetition of each exercise in LOOPS as a strip of frames, exercise-loops/<slug>.webp: the
// public home page plays it without loading the 3D player.
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { createServer } from "vite";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const outDir = here("../../../apps/web/public/exercise-stills/");
const loopDir = here("../../../apps/web/public/exercise-loops/");
const LOOPS = ["barbell-back-squat"];
const LOOP_FRAMES = 30; // Keep in step with FRAMES in apps/web/src/features/home-page/exercise-loop.tsx.
const LOOP_FRAME = { width: 320, height: 400 };
const library = JSON.parse(await readFile(here("../../../apps/web/public/dev-library.json"), "utf8"));

/** The moment that shows the exercise best: the squeeze, or a hold's only pose. */
function stillPhase(movement) {
  return movement.squeeze_at ?? movement.keys[0].at;
}

await mkdir(outDir, { recursive: true });
await mkdir(loopDir, { recursive: true });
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
  await page.setViewportSize(LOOP_FRAME);
  for (const slug of LOOPS) {
    const frames = [];
    for (let frame = 0; frame < LOOP_FRAMES; frame++) {
      await page.evaluate(([s, p]) => window.__set(s, p, 0), [slug, frame / LOOP_FRAMES]);
      frames.push((await page.screenshot({ type: "png" })).toString("base64"));
    }
    const strip = await page.evaluate(
      async ([images, size]) => {
        const canvas = document.createElement("canvas");
        canvas.width = size.width * images.length;
        canvas.height = size.height;
        const context = canvas.getContext("2d");
        for (const [index, image] of images.entries()) {
          const picture = new Image();
          picture.src = `data:image/png;base64,${image}`;
          await picture.decode();
          context.drawImage(picture, index * size.width, 0);
        }
        return canvas.toDataURL("image/webp", 0.72).split(",")[1];
      },
      [frames, LOOP_FRAME],
    );
    await writeFile(`${loopDir}${slug}.webp`, Buffer.from(strip, "base64"));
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
