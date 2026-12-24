// The player's public surface. Everything here is plain TypeScript and three.js, no React.
export { BODY_HEADER_URL } from "./body/asset";
export { fetchBody, decodeParts, BODY_HEIGHT_M } from "./body/load";
export { createBody, type Body } from "./body/body";
export { perform, LOOK_COLOURS, type Performance } from "./player/perform";
export { prepareRenderer, addLighting, BACKGROUND } from "./stage/lighting";
export * from "./camera/views";
export * from "./movement/timing";
export type { Movement } from "./movement/movement";

/** The credit the licence asks for, shown wherever the body appears. */
export const ANATOMY_CREDIT = "3D anatomy: Z-Anatomy (CC BY-SA 4.0), based on BodyParts3D © DBCLS (CC BY-SA 2.1 Japan)";
