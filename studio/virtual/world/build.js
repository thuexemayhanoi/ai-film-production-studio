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
  const fx = { flickers: [], lightning: null, frame: -1 };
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
    const hemi = new THREE.HemisphereLight(p.ambient.color, p.ambient.ground || (isNight ? '#1a1610' : '#6b5a44'), p.ambient.intensity);
    lightRig.add(hemi);
    // Bộ công cụ ánh sáng kinh dị (tùy chọn, mọi thứ là hàm thuần của frame → render tất định):
    //  fog.type "exp2" + density; extra_lights (point/spot, flicker); lightning (chớp theo seed).
    if (p.fog.type === 'exp2') scene.fog = new THREE.FogExp2(p.fog.color, p.fog.density ?? 0.04);
    fx.flickers = []; fx.lightning = null; fx.key = key; fx.hemi = hemi; fx.sky = skyMesh;
    fx.keyBase = key.intensity; fx.hemiBase = hemi.intensity;
    for (const L of p.extra_lights || []) {
      const pos = toThree(L.pos);
      let light;
      if (L.type === 'spot') {
        light = new THREE.SpotLight(L.color || '#ffffff', L.intensity ?? 1, L.distance ?? 12, THREE.MathUtils.degToRad(L.angle_deg ?? 30), L.penumbra ?? 0.5, L.decay ?? 2);
        light.target.position.copy(toThree(L.target || [L.pos[0], L.pos[1], 0]));
        lightRig.add(light.target);
      } else {
        light = new THREE.PointLight(L.color || '#ffb060', L.intensity ?? 1, L.distance ?? 8, L.decay ?? 2);
      }
      light.name = L.id || 'FX_LIGHT';
      light.position.copy(pos);
      light.castShadow = !!L.cast_shadow;
      if (light.castShadow) { light.shadow.mapSize.set(1024, 1024); light.shadow.bias = -0.002; }
      lightRig.add(light);
      if (L.flicker) fx.flickers.push({ light, base: light.intensity, amp: L.flicker.amp ?? 0.25, hz: L.flicker.hz ?? 7, seed: hash(L.flicker.seed ?? L.id ?? 'f') % 1000 });
    }
    if (p.lightning) {
      const lt = p.lightning, r = rng('lightning:' + (lt.seed ?? name));
      const fps = 24, every = Math.max(1, (lt.mean_interval_s ?? 9) * fps), flashes = [];
      for (let f = Math.round(every * (0.3 + 0.7 * r())); f < 24 * 600; f += Math.round(every * (0.5 + r()))) flashes.push([f, 1 + Math.floor(r() * 3), 0.6 + 0.4 * r()]);
      const flash = new THREE.DirectionalLight(lt.color || '#c9d8ff', 0);
      flash.position.copy(dirFrom(lt.dir_heading ?? 200, lt.elevation ?? 55).multiplyScalar(40)).add(toThree([0, 12, 0]));
      flash.target.position.copy(toThree([0, 12, 0]));
      lightRig.add(flash, flash.target);
      fx.lightning = { flashes, flash, peak: lt.intensity ?? 6, sky_boost: lt.sky_boost ?? 0.5 };
    }
    world._lightingName = name;
    house.lamp.setLit(p.lamp_lit ?? isNight);
    fx.frame = -1;
    return { exposure: p.exposure ?? 1, night: isNight };
  };
  // Cường độ hiệu ứng tại frame (dùng chung cho viewer/render và cho QA đọc lại).
  const fxAt = (frame) => {
    const out = { flicker: [], flash: 0 };
    for (const F of fx.flickers) {
      const t = frame / 24, s = F.seed;
      // tổng sin không thông ước + "giật" ngắn tất định → lửa/đèn chập chờn, không có đồng hồ thực
      const n = 0.55 * Math.sin(t * F.hz * 2.1 + s) + 0.3 * Math.sin(t * F.hz * 5.3 + s * 1.7) + 0.15 * Math.sin(t * F.hz * 11.7 + s * 2.3);
      const dip = (hash(F.seed + ':' + Math.floor(frame / 3)) % 17 === 0) ? -0.6 : 0;
      out.flicker.push(Math.max(0, 1 + F.amp * n + F.amp * dip));
    }
    if (fx.lightning) {
      for (const [f0, dur, k] of fx.lightning.flashes) {
        if (frame >= f0 && frame < f0 + dur + 4) { const d = frame - f0; out.flash = Math.max(out.flash, k * (d < dur ? 1 : Math.pow(0.35, d - dur + 1))); }
        if (f0 > frame) break;
      }
    }
    return out;
  };
  const applyFx = (frame) => {
    const v = fxAt(frame);
    fx.flickers.forEach((F, i) => { F.light.intensity = F.base * v.flicker[i]; });
    if (fx.lightning) {
      fx.lightning.flash.intensity = fx.lightning.peak * v.flash;
      if (fx.hemi) fx.hemi.intensity = fx.hemiBase * (1 + 2.5 * v.flash);
      if (fx.sky && fx.sky.material.uniforms) fx.sky.material.uniforms.glow.value = 0.35 + fx.lightning.sky_boost * v.flash * 4;
    }
    return v;
  };

  const animated = village.animated || [];
  const update = (frame) => {
    if (fx.flickers.length || fx.lightning) applyFx(frame);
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
    applyLighting, fxAt, lamp: house.lamp.group, lampApi: house.lamp,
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
