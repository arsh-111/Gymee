import type { NextConfig } from "next";

// The browser calls /api/* on the web app's own address, so session cookies stay
// first-party and same-site (B11). Next forwards those calls to the API.
const apiUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};

export default nextConfig;
