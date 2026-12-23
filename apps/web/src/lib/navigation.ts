/**
 * Full page load. Used only after signing in, signing out or switching gym, so no
 * screen keeps another person's or another gym's data in memory.
 */
export function reloadTo(path: string): void {
  window.location.assign(path);
}
