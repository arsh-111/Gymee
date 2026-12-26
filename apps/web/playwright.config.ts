import { defineConfig, devices } from "@playwright/test";

// Runs against the stack from `make up` and `make seed`.
export default defineConfig({
  testDir: "tests/e2e",
  outputDir: "test-results",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  globalSetup: "./tests/e2e/global-setup.ts",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    // Headless Chrome draws WebGL in software by default: the 3D body runs at about 2
    // frames a second and the player's tests time out. Use the graphics card instead.
    launchOptions: { args: process.platform === "win32" ? ["--use-angle=d3d11"] : [] },
  },
  projects: [
    { name: "phone", use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } } },
    { name: "desktop", use: { viewport: { width: 1280, height: 800 } } },
  ],
});
