import { expect, test } from "vitest";
import { toDrawing } from "@/features/setup/outline-picture";

test("the outline is drawn in metres with east to the right and north at the top", () => {
  const drawing = toDrawing([
    [17.68, 74.0],
    [17.68, 74.0004],
    [17.68027, 74.0004],
  ]);
  expect(drawing[0]).toEqual([0, 0]);
  expect(drawing[1][0]).toBeCloseTo(42.4, 1);
  expect(drawing[1][1]).toBeCloseTo(0, 6);
  // North is up, and a drawing counts down the page.
  expect(drawing[2][1]).toBeCloseTo(-30.0, 1);
});
