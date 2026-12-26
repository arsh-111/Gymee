import type { NextConfig } from "next";

// The browser calls /api/* on the web app's own address, so session cookies stay
// first-party and same-site (B11). Next forwards those calls to the API.
const apiUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
const isDevelopment = process.env.NODE_ENV === "development";

// B11, NFR-6. Next writes the page data into inline scripts, so scripts need
// 'unsafe-inline'; the policy still blocks scripts and connections to any other site,
// plugins and framing. shortcut: no per-request nonce, which would make every page
// dynamic; add one in a proxy file if a page ever renders text React does not escape.
// Photos can come straight from the storage bucket, hence https: for images. Receipts
// open as blob: PDFs, which Chrome's viewer shows only when blob: objects are allowed.
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDevelopment ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:",
  `connect-src 'self'${isDevelopment ? " ws:" : ""}`,
  "object-src blob:",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: contentSecurityPolicy },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "same-origin" },
  // The entrance screen uses the camera and members check in by location; nothing else.
  {
    key: "Permissions-Policy",
    value: "camera=(self), geolocation=(self), microphone=(), payment=(), usb=()",
  },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  // Browsers ignore this over plain http, so local runs are unaffected.
  { key: "Strict-Transport-Security", value: "max-age=31536000" },
];

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // The 3D player package ships TypeScript source.
  transpilePackages: ["@gymee/exercise-3d"],
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // The body's files have a content hash in their names, so a copy never goes stale.
      {
        source: "/anatomy/:file*",
        headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }],
      },
      // Still pictures keep their names when redrawn, so they are checked again daily.
      {
        source: "/exercise-stills/:file*",
        headers: [{ key: "Cache-Control", value: "public, max-age=86400" }],
      },
    ];
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};

export default nextConfig;
