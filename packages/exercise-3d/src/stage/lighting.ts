import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

/**
 * The look of the room the body stands in (the owner's light, warm theme): a cream
 * background and floor, a warm key light with soft shadows, a gentle rim light from
 * behind, a fill, soft environment light and filmic tone mapping.
 */

export const BACKGROUND = 0xf3ede1;
const FLOOR = 0xe9dfcd;

export type Lighting = {
  key: THREE.DirectionalLight;
  /** Keeps the key light above and to the right of the camera and the rim light behind the
   * body, so any view angle (back exercises are seen from behind) is lit the same way. */
  follow: (camera: THREE.Camera, target: THREE.Vector3) => void;
  floor: THREE.Mesh;
  /** Lower-cost shadows for slow phones. */
  setQuality: (quality: "high" | "low") => void;
  dispose: () => void;
};

export function prepareRenderer(renderer: THREE.WebGLRenderer): void {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.setClearColor(BACKGROUND, 1);
}

export function addLighting(scene: THREE.Scene, renderer: THREE.WebGLRenderer): Lighting {
  scene.background = new THREE.Color(BACKGROUND);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const environment = pmrem.fromScene(room, 0.04).texture;
  scene.environment = environment;
  scene.environmentIntensity = 0.45;
  room.dispose();
  pmrem.dispose();

  const key = new THREE.DirectionalLight(0xffe0c2, 2.7);
  key.position.set(1.6, 3.2, 2.4);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 4;
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.02;
  const box = key.shadow.camera;
  box.left = -1.6;
  box.right = 1.6;
  box.top = 2.4;
  box.bottom = -0.6;
  box.near = 0.5;
  box.far = 8;
  scene.add(key, key.target);

  const rim = new THREE.DirectionalLight(0xfff4e6, 1.2);
  rim.position.set(-1.8, 2.4, -2.8);
  const fill = new THREE.DirectionalLight(0xffffff, 0.7);
  fill.position.set(-2.5, 1.2, 1.5);
  scene.add(rim, fill);

  const floorGeometry = new THREE.CircleGeometry(6, 64);
  const floorMaterial = new THREE.MeshStandardMaterial({ color: FLOOR, roughness: 0.92 });
  const floor = new THREE.Mesh(floorGeometry, floorMaterial);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const toCamera = new THREE.Vector3();
  const right = new THREE.Vector3();
  return {
    key,
    follow: (camera, target) => {
      toCamera.copy(camera.position).sub(target).setY(0).normalize();
      right.set(toCamera.z, 0, -toCamera.x);
      key.position.copy(target).addScaledVector(toCamera, 2.6).addScaledVector(right, 1.5).setY(target.y + 2.6);
      key.target.position.copy(target);
      rim.position.copy(target).addScaledVector(toCamera, -3).addScaledVector(right, -1.2).setY(target.y + 1.6);
      fill.position.copy(target).addScaledVector(toCamera, 2).addScaledVector(right, -2.4).setY(target.y + 0.4);
      key.target.updateMatrixWorld();
    },
    floor,
    setQuality: (quality) => {
      key.shadow.mapSize.setScalar(quality === "high" ? 2048 : 1024);
      key.shadow.map?.dispose();
      key.shadow.map = null;
    },
    dispose: () => {
      environment.dispose();
      floorGeometry.dispose();
      floorMaterial.dispose();
      key.shadow.map?.dispose();
    },
  };
}
