/**
 * Development only: serves the phone app's files (`make app-files`) the way the phone does, so
 * the browser tests can run against them: E2E_BASE_URL=http://localhost:3100.
 * MainActivity.java has the same two rules: a path without a file ending is a page, and /api
 * goes to the website. Website-only pages, such as the development inbox, come from there too.
 */
import { createReadStream, existsSync } from "node:fs";
import { createServer, request as ask } from "node:http";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const FILES = fileURLToPath(new URL("../out", import.meta.url));
const WEBSITE = new URL(process.env.WEBSITE_URL ?? "http://localhost:3000");
const PORT = Number(process.env.PORT ?? 3100);
const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".css": "text/css",
  ".svg": "image/svg+xml",
  ".json": "application/json",
  ".txt": "text/plain; charset=utf-8",
};

function fileFor(pathname) {
  if (pathname.startsWith("/api/")) return null;
  const path = normalize(decodeURIComponent(pathname));
  const file = join(
    FILES,
    path === normalize("/") ? "index.html" : extname(path) ? path : `${path}.html`,
  );
  return existsSync(file) ? file : null;
}

createServer((request, response) => {
  const file = fileFor(new URL(request.url, WEBSITE).pathname);
  if (file) {
    response.setHeader("Content-Type", TYPES[extname(file)] ?? "application/octet-stream");
    createReadStream(file).pipe(response);
    return;
  }
  // Only the app's own pages ask for these; the website must not hide that one is missing.
  if (request.url.split("?")[0].endsWith(".txt")) {
    response.writeHead(404).end();
    return;
  }
  const onward = ask(
    {
      host: WEBSITE.hostname,
      port: WEBSITE.port,
      path: request.url,
      method: request.method,
      headers: request.headers,
    },
    (answer) => {
      response.writeHead(answer.statusCode, answer.headers);
      answer.pipe(response);
    },
  );
  onward.on("error", () => response.writeHead(502).end());
  request.pipe(onward);
}).listen(PORT, () => console.log(`App files on http://localhost:${PORT}, /api from ${WEBSITE}`));
