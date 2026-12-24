import * as THREE from "three";

/**
 * How a muscle looks (EXL-3): a spindle-shaped belly that tapers into pale tendons, with
 * fibres running along its length, that shortens and bulges when squeezed and lengthens
 * when stretched, and glows with the effort. Built without the page (a data texture, not
 * a canvas), so it also works in unit tests and still pictures.
 */

const TENDON = 0xeee3d6;
const SIZE = 128;
const PROFILE_STEPS = 18;

/** Lengthwise (1 = rest) and across (1 = rest) at 0 = fully stretched, 1 = fully squeezed. */
export function flexFactors(squeeze: number): { length: number; thickness: number } {
  const a = Math.min(Math.max(squeeze, 0), 1);
  return { length: 1 + 0.12 * (1 - a) - 0.07 * a, thickness: 1 - 0.05 * (1 - a) + 0.16 * a };
}

/** A belly shape along Y from -1 to 1, widest in the middle; X or Y is its long axis. */
export function spindleGeometry(along: "x" | "y"): THREE.BufferGeometry {
  const points = Array.from({ length: PROFILE_STEPS + 1 }, (_, i) => {
    const t = i / PROFILE_STEPS;
    // Never quite zero at the ends: a tendon has thickness.
    return new THREE.Vector2(Math.max(0.08, Math.sin(Math.PI * t) ** 0.6), -1 + 2 * t);
  });
  const geometry = new THREE.LatheGeometry(points, 24);
  if (along === "x") geometry.rotateZ(Math.PI / 2);
  return geometry;
}

let fibres: THREE.DataTexture | null = null;

/**
 * One texture shared by every muscle. Red: fibre brightness, as fine lengthwise lines
 * with a slight wave. Green: how much is tendon, 1 at both ends fading to 0 by 16 % in.
 * U runs around the muscle and V along it, so lines that vary with U run lengthwise.
 */
function fibreTexture(): THREE.DataTexture {
  if (fibres) return fibres;
  const data = new Uint8Array(SIZE * SIZE * 4);
  for (let y = 0; y < SIZE; y++) {
    const v = y / (SIZE - 1);
    const end = Math.min(v, 1 - v);
    const tendon = end >= 0.16 ? 0 : (1 - end / 0.16) ** 2;
    for (let x = 0; x < SIZE; x++) {
      const wave = x + 1.4 * Math.sin(y * 0.11 + x * 0.7);
      const line = 0.5 + 0.5 * Math.cos(wave * 1.35);
      // Deterministic grain, so every load looks the same.
      const grain = (((Math.sin(x * 12.9898 + y * 78.233) * 43758.5453) % 1) + 1) % 1;
      const brightness = 0.66 + 0.26 * line + 0.08 * grain;
      const i = (y * SIZE + x) * 4;
      data[i] = Math.round(brightness * 255);
      data[i + 1] = Math.round(tendon * 255);
      data[i + 2] = 0;
      data[i + 3] = 255;
    }
  }
  fibres = new THREE.DataTexture(data, SIZE, SIZE, THREE.RGBAFormat);
  fibres.wrapS = THREE.RepeatWrapping;
  fibres.magFilter = THREE.LinearFilter;
  fibres.minFilter = THREE.LinearMipmapLinearFilter;
  fibres.generateMipmaps = true;
  fibres.needsUpdate = true;
  return fibres;
}

/**
 * A muscle's material: its colour is the belly's, the fibre texture darkens the gaps
 * between fibres and gives them relief, the ends blend to tendon whatever the colour,
 * and the glow stays off the tendons.
 */
export function muscleMaterial(colour: number): THREE.MeshStandardMaterial {
  const texture = fibreTexture();
  const material = new THREE.MeshStandardMaterial({
    color: colour,
    roughness: 0.5,
    metalness: 0.02,
    map: texture,
    bumpMap: texture,
    bumpScale: 1.6,
  });
  material.onBeforeCompile = (shader) => {
    shader.uniforms.tendonColour = { value: new THREE.Color(TENDON) };
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nuniform vec3 tendonColour;")
      .replace(
        "#include <map_fragment>",
        `vec4 fibre = texture2D( map, vMapUv );
        float tendon = fibre.g;
        diffuseColor.rgb = mix( diffuseColor.rgb * fibre.r, tendonColour, tendon );`,
      )
      .replace(
        "#include <emissivemap_fragment>",
        "#include <emissivemap_fragment>\ntotalEmissiveRadiance *= 1.0 - tendon;",
      );
  };
  // Every muscle shares one compiled program.
  material.customProgramCacheKey = () => "gymee-muscle";
  return material;
}

/** Shortens and thickens (squeezed) or lengthens and thins (stretched) about its rest size. */
export function flex(mesh: THREE.Mesh, squeeze: number): void {
  const rest = mesh.userData.rest as THREE.Vector3 | undefined;
  if (!rest) return;
  const { length, thickness } = flexFactors(squeeze);
  const isAlongX = mesh.userData.along === "x";
  mesh.scale.set(
    rest.x * (isAlongX ? length : thickness),
    rest.y * (isAlongX ? thickness : length),
    rest.z * thickness,
  );
}

/** Glow in the muscle's own colour; 0 is none. */
export function glow(mesh: THREE.Mesh, colour: number, amount: number): void {
  const material = mesh.material as THREE.MeshStandardMaterial;
  material.emissive.setHex(colour);
  material.emissiveIntensity = amount;
}
