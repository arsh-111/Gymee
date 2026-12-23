/**
 * Full page load. Used only after signing in, signing out or switching gym, so no
 * screen keeps another person's or another gym's data in memory.
 */
export function reloadTo(path: string): void {
  window.location.assign(path);
}

/** A `next` path from the address bar, kept only if it stays on this site: a relative
 * path, never `//host` or `/\\host`, so a link cannot send someone elsewhere after sign-in. */
export function safeNext(raw: string | null): string | null {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return null;
  return raw;
}
