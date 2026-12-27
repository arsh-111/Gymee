/** The still picture of an exercise, drawn from the 3D body by `make stills`. Kept apart
 * from the player so lists show pictures without loading any 3D code. */
export function stillUrl(slug: string): string {
  return `/exercise-stills/${slug}.jpg`;
}
