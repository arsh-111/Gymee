import * as THREE from "three";

/**
 * The muscle surface: a physically based material whose fibres are drawn in the shader from
 * the per-vertex fibre coordinate (`fibre`: across in cm, along 0..1, tendon 0..1).
 *
 * - Fine strands every STRAND_CM across the fibres, deeper grooves between bundles of twelve,
 *   slight colour changes per bundle, and small bumps from the same pattern.
 * - Fine detail fades out when a strand gets smaller than a couple of pixels, so it never
 *   shimmers in the whole-body view.
 * - Tendons at the ends are pale, smoother and glossier.
 * - Uniforms colour the muscle for the exercise (stretch blue, squeeze red, helper orange),
 *   make it glow with effort, swell it on the squeeze and dim muscles not in use.
 */

export const STRAND_CM = 0.16;
/** Resting muscle: a deep natural red, not pink. */
export const MUSCLE_RED = 0x6e1f1a;
const TENDON_COLOUR = 0xd9cab2;
/** How far a working belly swells at full squeeze, in metres. */
const SWELL_M = 0.0045;

export type MuscleLook = {
  /** The exercise colour and how much of it shows (0 natural red, 1 fully coloured). */
  tint: THREE.Color;
  tintAmount: number;
  /** Effort glow, 0..1. */
  glow: number;
  /** +1 squeezed (swollen), -1 stretched (flattened), 0 at rest. */
  swell: number;
  /** 0 normal, 1 dimmed (not used in this exercise). */
  dim: number;
  /** 1 solid; below 1 see-through, for a muscle lying over the working one. */
  opacity: number;
};

export type MuscleMaterial = THREE.MeshPhysicalMaterial & { look: (look: Partial<MuscleLook>) => void };

const VERTEX_HEAD = /* glsl */ `
attribute vec3 fibre;
varying vec3 vFibre;
uniform float uSwell;
`;

const VERTEX_SWELL = /* glsl */ `
#include <begin_vertex>
vFibre = fibre;
// Belly shape: most in the middle of the muscle, nothing on the tendons.
float belly = pow(max(sin(3.14159265 * fibre.y), 0.0), 0.8) * (1.0 - fibre.z);
transformed += objectNormal * (uSwell * ${SWELL_M.toFixed(5)} * belly);
`;

const FRAGMENT_HEAD = /* glsl */ `
varying vec3 vFibre;
uniform vec3 uTint;
uniform float uTintAmount;
uniform float uGlow;
uniform float uDim;
uniform vec3 uTendon;
float gymeeHash(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
// Height of the fibre relief at this point, and how much fine detail survives at this distance.
float gymeeRelief(out float fineFade, out float bundleShade) {
  float strands = vFibre.x / ${STRAND_CM.toFixed(3)};
  float bundles = strands / 12.0;
  float strandWidth = fwidth(strands);
  fineFade = 1.0 - smoothstep(0.22, 0.5, strandWidth);
  float bundleFade = 1.0 - smoothstep(0.08, 0.3, fwidth(bundles));
  float ridge = 0.5 + 0.5 * cos(6.2831853 * strands);
  float edge = abs(fract(bundles) - 0.5) * 2.0;
  float groove = smoothstep(0.86 - fwidth(bundles) * 2.0, 1.0, edge);
  bundleShade = gymeeHash(floor(bundles)) * 2.0 - 1.0;
  return ridge * 0.45 * fineFade - groove * bundleFade;
}
vec3 gymeeBump(vec3 position, vec3 normal, float height) {
  vec3 dx = dFdx(position);
  vec3 dy = dFdy(position);
  vec3 r1 = cross(dy, normal);
  vec3 r2 = cross(normal, dx);
  float det = dot(dx, r1);
  vec3 grad = sign(det) * (dFdx(height) * r1 + dFdy(height) * r2);
  return normalize(abs(det) * normal - grad);
}
`;

const FRAGMENT_COLOUR = /* glsl */ `
#include <color_fragment>
float gymeeFine;
float gymeeShade;
float gymeeHeight = gymeeRelief(gymeeFine, gymeeShade);
float gymeeTendon = smoothstep(0.15, 0.85, vFibre.z);
vec3 gymeeBase = diffuseColor.rgb * (1.0 + 0.07 * gymeeShade) * (0.86 + 0.14 * (gymeeHeight * 0.5 + 0.5));
gymeeBase = mix(gymeeBase, uTint, uTintAmount);
gymeeBase *= 1.0 - 0.42 * uDim;
diffuseColor.rgb = mix(gymeeBase, uTendon * (0.94 + 0.06 * gymeeHeight), gymeeTendon);
`;

const FRAGMENT_ROUGHNESS = /* glsl */ `
#include <roughnessmap_fragment>
roughnessFactor = mix(roughnessFactor, 0.32, gymeeTendon);
`;

const FRAGMENT_NORMAL = /* glsl */ `
#include <normal_fragment_maps>
normal = gymeeBump(-vViewPosition, normal, gymeeHeight * 0.0004 * (1.0 - 0.6 * gymeeTendon));
`;

const FRAGMENT_GLOW = /* glsl */ `
#include <emissivemap_fragment>
totalEmissiveRadiance += uTint * uGlow * (1.0 - gymeeTendon);
`;

/** A new muscle material; each muscle group gets its own so it can be coloured alone. */
export function createMuscleMaterial(): MuscleMaterial {
  const material = new THREE.MeshPhysicalMaterial({
    color: MUSCLE_RED,
    roughness: 0.56,
    metalness: 0,
    // A thin wet sheen on top, as on real muscle.
    clearcoat: 0.22,
    clearcoatRoughness: 0.5,
    sheen: 0.18,
    sheenRoughness: 0.6,
    sheenColor: new THREE.Color(0x8c3a30),
  }) as MuscleMaterial;
  const uniforms = {
    uTint: { value: new THREE.Color(MUSCLE_RED) },
    uTintAmount: { value: 0 },
    uGlow: { value: 0 },
    uSwell: { value: 0 },
    uDim: { value: 0 },
    uTendon: { value: new THREE.Color(TENDON_COLOUR) },
  };
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = VERTEX_HEAD + shader.vertexShader.replace("#include <begin_vertex>", VERTEX_SWELL);
    shader.fragmentShader =
      FRAGMENT_HEAD +
      shader.fragmentShader
        .replace("#include <color_fragment>", FRAGMENT_COLOUR)
        .replace("#include <roughnessmap_fragment>", FRAGMENT_ROUGHNESS)
        .replace("#include <normal_fragment_maps>", FRAGMENT_NORMAL)
        .replace("#include <emissivemap_fragment>", FRAGMENT_GLOW);
  };
  // Its own program cache key, so three.js never reuses a plain physical program for it.
  material.customProgramCacheKey = () => "gymee-anatomy-muscle-v1";
  material.look = (look) => {
    if (look.tint) uniforms.uTint.value.copy(look.tint);
    if (look.tintAmount !== undefined) uniforms.uTintAmount.value = look.tintAmount;
    if (look.glow !== undefined) uniforms.uGlow.value = look.glow;
    if (look.swell !== undefined) uniforms.uSwell.value = look.swell;
    if (look.dim !== undefined) uniforms.uDim.value = look.dim;
    if (look.opacity !== undefined) {
      // See-through when it covers the working muscle; depth writes off so what lies
      // under it still draws.
      material.transparent = look.opacity < 1;
      material.opacity = look.opacity;
      material.depthWrite = look.opacity >= 1;
    }
  };
  return material;
}
