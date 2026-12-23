import { execSync } from "node:child_process";

/** Each run starts with clear request limits, so repeated runs are not refused (B11). */
export default function globalSetup(): void {
  execSync('docker compose exec -T db psql -U postgres -d gymee -c "TRUNCATE rate_limit_hits"', {
    cwd: "../..",
    stdio: "ignore",
  });
}
