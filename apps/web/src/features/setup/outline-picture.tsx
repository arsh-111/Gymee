import { t } from "@/lib/i18n";
import styles from "./setup.module.css";

/** Latitude and longitude, in degrees. */
export type Corner = [number, number];
export type Position = { corner: Corner; accuracyM: number };

const METRES_PER_DEGREE = 111_195;
// The picture never zooms in closer than this, or one corner would fill it.
const SMALLEST_VIEW_M = 20;

/** Metres east and south of the first corner: a drawing's x and y, with north at the top.
 * Flat-earth sums are right to well under a metre at gym size, as in the API's geo.py. */
export function toDrawing(corners: Corner[]): [number, number][] {
  if (corners.length === 0) return [];
  const [latitude0, longitude0] = corners[0];
  const eastScale = METRES_PER_DEGREE * Math.cos((latitude0 * Math.PI) / 180);
  return corners.map(([latitude, longitude]) => [
    (longitude - longitude0) * eastScale,
    (latitude0 - latitude) * METRES_PER_DEGREE,
  ]);
}

/** ATT-19: the gym's outline from above, with numbered corners and, while the owner walks,
 * a dot where they are and a ring for how sure the phone is. Drawn here rather than on a
 * map, so the gym's position is not sent to a map company. */
export function OutlinePicture({ corners, here }: { corners: Corner[]; here: Position | null }) {
  const points = toDrawing(here ? [...corners, here.corner] : corners);
  const shape = points.slice(0, corners.length);
  const me = here ? points[corners.length] : null;
  const xs = points.map(([x]) => x);
  const ys = points.map(([, y]) => y);
  const view =
    1.4 *
    Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), SMALLEST_VIEW_M);
  const left = (Math.min(...xs) + Math.max(...xs) - view) / 2;
  const top = (Math.min(...ys) + Math.max(...ys) - view) / 2;
  const path = shape.map((point) => point.join(",")).join(" ");
  return (
    <svg
      className={styles.outline}
      viewBox={`${left} ${top} ${view} ${view}`}
      role="img"
      aria-label={t("settings.outline_picture", { count: corners.length })}
    >
      {me && here && (
        <circle className={styles.accuracy} cx={me[0]} cy={me[1]} r={here.accuracyM} />
      )}
      {shape.length >= 3 ? (
        <polygon className={styles.shape} points={path} />
      ) : (
        <polyline className={styles.shape} points={path} />
      )}
      {shape.map(([x, y], index) => (
        <g key={`${index}-${x}-${y}`}>
          <circle className={styles.corner} cx={x} cy={y} r={view * 0.035} />
          <text className={styles.cornerNumber} x={x} y={y} fontSize={view * 0.042}>
            {index + 1}
          </text>
        </g>
      ))}
      {me && <circle className={styles.me} cx={me[0]} cy={me[1]} r={view * 0.02} />}
    </svg>
  );
}
