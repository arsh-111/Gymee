import * as THREE from "three";
import { buildFigure, COLOURS, type MuscleId } from "./figure";
import { frameAt, mixColour, squeezeAmount, type Movement } from "./movement";
import { flex, glow } from "./muscle-look";
import { anchorsOf, buildProps } from "./props";
import { createStage, framing, holdLock, paint, placeAtStart, viewDirection } from "./stage";

export type Still = { movement: Movement; main: MuscleId[]; helpers: MuscleId[]; phase: number };

/** Draws one frame of each exercise with a single renderer and returns them as pictures.
 * Used to check poses side by side; each scene is freed before the next. */
export function renderStills(stills: Still[], width: number, height: number): string[] {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(width, height);
  renderer.shadowMap.enabled = true;
  const pictures: string[] = [];
  for (const still of stills) {
    const movement = structuredClone(still.movement);
    const stage = createStage();
    const figure = buildFigure();
    stage.scene.add(figure.root);
    const lockTarget = placeAtStart(figure, movement);
    const rig = buildProps(movement.props, figure, anchorsOf(figure));
    stage.scene.add(rig.group);
    const whole = framing(figure, movement, lockTarget, width / height);
    const frame = frameAt(movement, still.phase);
    figure.apply(frame);
    holdLock(figure, movement, lockTarget, frame.lift);
    rig.update();
    const squeeze = squeezeAmount(movement, still.phase);
    const colour = mixColour(COLOURS.stretch, COLOURS.squeeze, squeeze);
    for (const id of still.main)
      for (const mesh of figure.muscles.get(id) ?? []) {
        paint(mesh, colour);
        flex(mesh, squeeze);
        glow(mesh, colour, 0.08 + 0.4 * squeeze);
      }
    for (const id of still.helpers)
      for (const mesh of figure.muscles.get(id) ?? []) paint(mesh, COLOURS.helper);
    const camera = new THREE.PerspectiveCamera(40, width / height, 0.05, 50);
    camera.position
      .copy(whole.center)
      .addScaledVector(viewDirection(movement.view), whole.distance);
    camera.lookAt(whole.center);
    renderer.render(stage.scene, camera);
    pictures.push(renderer.domElement.toDataURL("image/png"));
    figure.dispose();
    rig.dispose();
    stage.dispose();
  }
  renderer.dispose();
  return pictures;
}
