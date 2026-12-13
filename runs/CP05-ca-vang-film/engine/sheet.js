// Bảng mẫu nhân vật: studio xám, 3 đèn, camera cố định. view=full|faces
import * as THREE from 'three';
import { makePerson, makeFish } from './people.js';
let S;
export async function setup(shot) {
  const view = new URLSearchParams(location.search).get('view') || 'full';
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x2a2d33);
  scene.add(new THREE.HemisphereLight(0xdde6ff, 0x3a3028, 0.6));
  const key = new THREE.DirectionalLight(0xffe2c4, 2.2); key.position.set(3, 4, 5); key.castShadow = true; scene.add(key);
  const rim = new THREE.DirectionalLight(0x9fc4ff, 1.4); rim.position.set(-4, 3, -4); scene.add(rim);
  const fl = new THREE.Mesh(new THREE.CircleGeometry(12, 48), new THREE.MeshStandardMaterial({ color: 0x3b3f46, roughness: 0.9 }));
  fl.rotation.x = -Math.PI / 2; fl.receiveShadow = true; scene.add(fl);
  const list = [['fisherman', 'poor'], ['wife', 'poor'], ['wife', 'rich'], ['wife', 'noble'], ['wife', 'queen']];
  const people = list.map(([k, st], i) => { const p = makePerson(k, { state: st, seed: i + 1 }); p.root.position.set((i - 2) * 0.85, 0, 0); p.pose('stand', 0); scene.add(p.root); return p; });
  const fish = makeFish(); fish.root.position.set(2.6, 1.1, 0.3); fish.root.rotation.y = -0.6; scene.add(fish.root);
  const cam = new THREE.PerspectiveCamera(view === 'faces' ? 22 : 30, 16 / 9, 0.05, 100);
  const qi = new URLSearchParams(location.search).get('i');
  if (view === 'face') { const x = (+qi - 2) * 0.85, hy = people[+qi].headWorld ? (scene.updateMatrixWorld(true), people[+qi].headWorld().y) : 1.45;
    cam.fov = 26; cam.updateProjectionMatrix(); cam.position.set(x + 0.35, hy + 0.02, 1.5); cam.lookAt(x, hy - 0.04, 0); }
  else if (view === 'faces') { cam.position.set(0, 1.5, 4.4); cam.lookAt(0, 1.45, 0); } else { cam.position.set(0, 1.1, 7.2); cam.lookAt(0, 0.9, 0); }
  S = { scene, cam, people, fish };
}
export function renderFrame(t) {
  S.people.forEach((p, i) => { p.pose('stand', t + i); p.talk(i === 1 ? 0.5 : 0); });
  S.fish.update(t); S.fish.glow(0.7);
  window.R.render(S.scene, S.cam);
}
