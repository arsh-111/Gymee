/**
 * Development only: serves the phone app's files (`make app-files`) the way the phone does, so
 * the browser tests can run against them (docs/runbooks/android-app.md). As in MainActivity.java,
 * a path without a file ending is a page, and /api goes to the website. So does whatever else
 * the app does not carry, such as the invitation page and the development inbox.
 */
import { readdirSync } from "node:fs";

const FILES = "out";

/** The address of each file: `privacy.html` answers /privacy. */
const addresses = new Set(
  readdirSync(FILES, { recursive: true }).map(
    (name) => `/${name.replaceAll("\\", "/").replace(/(^index)?\.html$/, "")}`,
  ),
);

/** Only the app's own pages ask for .txt files; the website must not hide that one is missing. */
const isForApp = (path) => addresses.has(path) || path.endsWith(".txt");

const config = {
  appType: "mpa",
  build: { outDir: FILES },
  preview: {
    port: 3100,
    strictPort: true,
    proxy: {
      "/": {
        target: process.env.WEBSITE_URL ?? "http://localhost:3000",
        bypass: ({ url }) => (isForApp(url.split("?")[0]) ? url : undefined),
      },
    },
  },
};

export default config;
