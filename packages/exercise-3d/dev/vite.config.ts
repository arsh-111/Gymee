import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

// Development page for checking the body by eye (`npm run dev -w @gymee/exercise-3d`).
// It serves the built body files from the web app's public folder.
export default defineConfig({
  root: fileURLToPath(new URL(".", import.meta.url)),
  publicDir: fileURLToPath(new URL("../../../apps/web/public", import.meta.url)),
  server: { port: 5180, strictPort: true },
});
