// Ghép phim trường từ set.json: làng ngoài trời + nhà + ánh sáng + API chung
// cho trình xem (viewer/app.js), renderer (render/stage.html) và công cụ dựng cảnh.
import * as THREE from 'three';
import { toThree, headingToRotY, rng, hash } from './core.js';
import { buildVillage } from './village.js';
import { buildHouse } from './house.js';

export { toThree, headingToRotY, rng, hash };

export async function buildWorld(set, opts = {}) {
  const scene = new THREE.Scene();
  const root = new THREE.Group();
  root.name = set.set_id;
  scene.add(root);

  const village = buildVillage(set, opts);
  const house = buildHouse(set, opts);
  root.add(village.group, house.group);

  // Bảng ID → Object3D (mọi đối tượng set đều phải có mặt).
  const objects = new Map();
  root.traverse((o) => { if (o.userData && o.userData.id && !objects.has(o.userData.id)) objects.set(o.userData.id, o); });
  const missing = set.objects.map((o) => o.id).filter((id) => !objects.has(id));
  if (missing.length) console.warn('[world] chưa dựng hình cho:', missing.join(', '));

  // Anchor: tọa độ tuyệt đối Z-up trong set → Vector3 three.
  const anchorTable = new Map();
  for (const o of [...set.objects, ...(set.props || [])]) {
    for (const [k, v] of Object.entries(o.anchors || {})) anchorTable.set(`${o.id}.${k}`, v);
    if (o.center) anchorTable.set(o.id, o.center.length === 3 ? o.center : [...o.center, 0]);
    if (o.threshold) anchorTable.set(o.id, o.threshold);
  }
  const anchor = (ref) => {
    const v = anchorTable.get(ref);
    if (!v) throw new Error(`Không có anchor ${ref} trong ${set.set_id}@${set.set_version}`);
    return toThree(v);
  };

  // Va chạm 2D (mặt phẳng dữ liệu XY). Cửa là collider động.
  const staticColliders = [...village.colliders, ...house.colliders];
  const colliders = [...staticColliders];
  const doorIdx = colliders.push(house.door.collider()) - 1;

  const floorHeight = (x, y) => house.floorHeight(x, y) ?? 0;

  // Cửa: một nguồn trạng thái duy nhất.
  let doorState = { ...(set.objects.find((o) => o.id === 'DOOR_01')?.state_default || { open_deg: 0, latched: true }) };
  const setDoor = (openDeg, latched, lift01) => {
    const lift = lift01 ?? (latched ? 0 : 1);
    house.door.set(openDeg, latched, lift);
    colliders[doorIdx] = house.door.collider();
    doorState = { open_deg: openDeg, latched, lift };
    return { ...doorState };
  };
  setDoor(doorState.open_deg, doorState.latched);

  // Ánh sáng theo preset.
  const lightRig = new THREE.Group();
  lightRig.name = 'LIGHT_RIG';
  scene.add(lightRig);
  let skyMesh = null;
  const applyLighting = (name) => {
    const p = set.lighting_presets[name];
    if (!p) throw new Error(`Không có preset ánh sáng ${name}`);
    lightRig.clear();
    const isNight = !!p.moon;
    scene.fog = new THREE.Fog(p.fog.color, p.fog.near, p.fog.far);
    scene.background = new THREE.Color(p.sky_horizon);
    // Bầu trời gradient + đĩa trăng/mặt trời + sao tất định.
    const src = p.moon || p.sun;
    const dir = dirFrom(src.dir_heading, src.elevation);
    skyMesh = makeSky(p, dir, isNight, set);
    lightRig.add(skyMesh);
    const key = new THREE.DirectionalLight(src.color, src.intensity);
    key.position.copy(dir.clone().multiplyScalar(40)).add(toThree([0, 12, 0]));
    key.target.position.copy(toThree([0, 12, 0]));
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    Object.assign(key.shadow.camera, { left: -20, right: 20, top: 22, bottom: -22, near: 1, far: 120 });
    key.shadow.bias = -0.0004;
    key.shadow.normalBias = 0.02;
    lightRig.add(key, key.target);
    lightRig.add(new THREE.HemisphereLight(p.ambient.color, isNight ? '#1a1610' : '#6b5a44', p.ambient.intensity));
    world._lightingName = name;
    house.lamp.setLit(isNight);
    return { exposure: p.exposure ?? 1, night: isNight };
  };

  const animated = village.animated || [];
  const update = (frame) => {
    // Tre lay theo frame (tất định, không đồng hồ thực).
    for (const a of animated) {
      const t = frame / 24;
      a.object.rotation.z = (a.baseZ ??= a.object.rotation.z) + a.amp * Math.sin(t * 1.3 + a.phase);
      a.object.rotation.x = (a.baseX ??= a.object.rotation.x) + a.amp * 0.6 * Math.sin(t * 0.9 + a.phase * 1.7);
    }
  };

  const stats = () => {
    let triangles = 0, meshes = 0;
    scene.traverse((o) => {
      if (!o.isMesh || !o.geometry) return;
      meshes++;
      const g = o.geometry;
      const tri = (g.index ? g.index.count : g.attributes.position.count) / 3;
      triangles += tri * (o.isInstancedMesh ? o.count : 1);
    });
    return { triangles: Math.round(triangles), meshes };
  };

  const world = {
    set, scene, root, objects, anchor, colliders, floorHeight,
    setDoor, doorState: () => ({ ...doorState }),
    doorLeaf: house.door.leaf, latchBar: house.door.latchBar,
    doorLatchWorld: () => house.door.latchWorld(), doorPushWorld: () => house.door.pushWorld(),
    applyLighting, lamp: house.lamp.group, lampApi: house.lamp,
    setLampFrame: (f) => house.lamp.setFrame(f), setLampLit: (b) => house.lamp.setLit(b),
    update, stats, _lightingName: null,
  };
  return world;
}

// Hướng nguồn sáng: heading (0 = bắc, CCW) + độ cao → vector three hướng VỀ nguồn.
function dirFrom(headingDeg, elevDeg) {
  const h = THREE.MathUtils.degToRad(headingDeg), e = THREE.MathUtils.degToRad(elevDeg);
  const xd = -Math.sin(h) * Math.cos(e), yd = Math.cos(h) * Math.cos(e), zd = Math.sin(e);
  return toThree([xd, yd, zd]).normalize();
}

function makeSky(p, dir, isNight, set) {
  const geo = new THREE.SphereGeometry(150, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {
      top: { value: new THREE.Color(p.sky_top) }, horizon: { value: new THREE.Color(p.sky_horizon) },
      sunDir: { value: dir }, sunColor: { value: new THREE.Color((p.moon || p.sun).color) },
      disc: { value: isNight ? 0.9994 : 0.9990 }, glow: { value: isNight ? 0.35 : 0.55 },
    },
    vertexShader: 'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform vec3 top; uniform vec3 horizon; uniform vec3 sunDir; uniform vec3 sunColor; uniform float disc; uniform float glow; varying vec3 vDir;
      void main(){ float h = clamp(vDir.y, 0.0, 1.0); vec3 c = mix(horizon, top, pow(h, 0.55));
        float d = dot(normalize(vDir), normalize(sunDir)); c += sunColor * glow * pow(max(d,0.0), 64.0);
        if (d > disc) c = mix(c, sunColor * 1.6, 0.9); gl_FragColor = vec4(c, 1.0); }`,
  });
  const sky = new THREE.Mesh(geo, mat);
  sky.name = 'SKY';
  sky.renderOrder = -1;
  if (isNight) {
    const r = rng('stars');
    const pts = [];
    for (let i = 0; i < 700; i++) {
      const u = r(), v = r() * 0.85 + 0.12;
      const th = u * Math.PI * 2, el = Math.asin(v);
      pts.push(Math.cos(el) * Math.cos(th) * 140, Math.sin(el) * 140, Math.cos(el) * Math.sin(th) * 140);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    const stars = new THREE.Points(g, new THREE.PointsMaterial({ color: '#c8d4ee', size: 1.2, sizeAttenuation: false, fog: false, depthWrite: false }));
    stars.renderOrder = -1;
    sky.add(stars);
  }
  return sky;
}
