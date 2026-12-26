import * as THREE from "three";

/** Materials for everything that is not muscle: bone, skin, hair, nails and eyes. */

/** Bone: ivory, slightly glossy. */
export function createBoneMaterial(): THREE.MeshStandardMaterial {
  return new THREE.MeshStandardMaterial({ color: 0xe4d8bf, roughness: 0.55, metalness: 0 });
}

/**
 * Skin for the head, hands and feet, with a subtle blotchy variation from a cheap noise on
 * the rest-pose position (so it stays put on the body as it moves).
 */
export function createSkinMaterial(): THREE.MeshPhysicalMaterial {
  const material = new THREE.MeshPhysicalMaterial({
    color: 0xc4927a,
    roughness: 0.62,
    sheen: 0.4,
    sheenRoughness: 0.7,
    sheenColor: new THREE.Color(0xf0c8b0),
  });
  material.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vRest;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvRest = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
varying vec3 vRest;
float gymeeNoise(vec3 p) {
  vec3 i = floor(p); vec3 f = fract(p); f = f * f * (3.0 - 2.0 * f);
  float n = dot(i, vec3(1.0, 57.0, 113.0));
  float a = fract(sin(n) * 43758.5); float b = fract(sin(n + 1.0) * 43758.5);
  float c = fract(sin(n + 57.0) * 43758.5); float d = fract(sin(n + 58.0) * 43758.5);
  float e = fract(sin(n + 113.0) * 43758.5); float g = fract(sin(n + 114.0) * 43758.5);
  float h = fract(sin(n + 170.0) * 43758.5); float k = fract(sin(n + 171.0) * 43758.5);
  return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y), mix(mix(e, g, f.x), mix(h, k, f.x), f.y), f.z);
}`,
      )
      .replace(
        "#include <color_fragment>",
        `#include <color_fragment>
float gymeeSpots = gymeeNoise(vRest * 90.0) * 0.6 + gymeeNoise(vRest * 260.0) * 0.4;
diffuseColor.rgb *= 0.93 + 0.1 * gymeeSpots;
diffuseColor.r *= 1.0 + 0.04 * gymeeNoise(vRest * 40.0);`,
      );
  };
  material.customProgramCacheKey = () => "gymee-anatomy-skin-v1";
  return material;
}

export function createHairMaterial(): THREE.MeshStandardMaterial {
  return new THREE.MeshStandardMaterial({ color: 0x2a1c14, roughness: 0.78, side: THREE.DoubleSide });
}

export function createNailMaterial(): THREE.MeshStandardMaterial {
  return new THREE.MeshStandardMaterial({ color: 0xe2bcae, roughness: 0.35 });
}

/** Simple eyes: a white ball with a dark iris and pupil facing forward. */
export function createEye(radius: number): { eye: THREE.Group; dispose: () => void } {
  const eye = new THREE.Group();
  const white = new THREE.SphereGeometry(radius, 24, 16);
  const iris = new THREE.SphereGeometry(radius * 0.52, 20, 12);
  const whiteMaterial = new THREE.MeshPhysicalMaterial({ color: 0xf2ede6, roughness: 0.15, clearcoat: 1 });
  const irisMaterial = new THREE.MeshStandardMaterial({ color: 0x3b2618, roughness: 0.3 });
  eye.add(new THREE.Mesh(white, whiteMaterial));
  const irisMesh = new THREE.Mesh(iris, irisMaterial);
  irisMesh.position.z = radius * 0.8;
  irisMesh.scale.z = 0.45;
  eye.add(irisMesh);
  return {
    eye,
    dispose: () => {
      white.dispose();
      iris.dispose();
      whiteMaterial.dispose();
      irisMaterial.dispose();
    },
  };
}
