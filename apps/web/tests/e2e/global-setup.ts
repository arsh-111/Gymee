import { clearRequestLimits } from "./helpers";

/** Each run starts with clear request limits, so repeated runs are not refused (B11). */
export default function globalSetup(): void {
  clearRequestLimits();
}
