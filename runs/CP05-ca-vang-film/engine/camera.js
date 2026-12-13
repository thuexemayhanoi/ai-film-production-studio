// camera.js — CP05 camera rig v2 (three.js r170). Deterministic: no clocks, no Math.random.
import * as THREE from 'three';

const FILM_GAUGE = 36;                         // mm, horizontal
const ASPECT = 16 / 9;
const FILM_H = FILM_GAUGE / ASPECT;            // 20.25 mm film height
const THIRD = 1 / 3;                           // upper-third line in NDC
const MIN_OFF = THREE.MathUtils.degToRad(16);  // camera must sit 15–60° off the subject's facing
const MAX_OFF = THREE.MathUtils.degToRad(58);
const OTS_MAX = THREE.MathUtils.degToRad(70);
const INDOOR = new Set(['hut', 'house', 'mansion', 'palace']);
const UP = new THREE.Vector3(0, 1, 0);

// ---------- deterministic helpers ----------
function hashStr(s) {
  let h = 2166136261 >>> 0;
  s = String(s);
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
  return h;
}
function rand(seed) {                          // mulberry32
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const lerp = (a, b, k) => a + (b - a) * k;
function easeInOut(u) { u = clamp(u, 0, 1); return u * u * u * (u * (u * 6 - 15) + 10); }
function wrapAngle(a) {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}
function lerpAngle(a, b, k) { return a + wrapAngle(b - a) * k; }
function toV3(v, fb) {
  if (!v) return fb ? fb.clone() : new THREE.Vector3(0, 1.45, 0);
  if (v.isVector3) return v.clone();
  if (Array.isArray(v)) return new THREE.Vector3(+v[0] || 0, +v[1] || 0, +v[2] || 0);
  return new THREE.Vector3(+v.x || 0, +v.y || 0, +v.z || 0);
}
function hdist(a, b) { return Math.hypot(a.x - b.x, a.z - b.z); }
function wobble(t, ph, speed) {
  return Math.sin(t * 0.71 * speed + ph) * 0.6 + Math.sin(t * 1.37 * speed + ph * 2.3) * 0.3 +
         Math.sin(t * 2.91 * speed + ph * 0.7) * 0.1;
}
function normType(t) {
  t = String(t || 'medium').toLowerCase();
  const map = { cu: 'close', closeup: 'close', close_up: 'close', ecu: 'close', ms: 'medium', mid: 'medium',
    two_shot: 'medium', ws: 'wide', establishing: 'wide', aerial: 'drone', pushin: 'push_in', dolly_in: 'push_in',
    pullout: 'pull_out', dolly_out: 'pull_out', over_shoulder: 'ots' };
  t = map[t] || t;
  return ['wide', 'medium', 'close', 'ots', 'drone', 'push_in', 'pull_out', 'orbit'].includes(t) ? t : 'medium';
}

// ---------- renderer hook: attaches the per-camera fill light + night exposure floor ----------
function installHook() {
  if (typeof window === 'undefined') return;
  const R = window.R;
  if (!R || typeof R.render !== 'function' || R.__cp05CamHook) return;
  const orig = R.render;
  R.render = function (scene, cam) {
    const rig = cam && cam.userData ? cam.userData.cp05Rig : null;
    let saved = null;
    if (rig && scene && scene.isScene) {
      const prev = scene.userData.__cp05Rig;
      if (prev !== rig.group) {
        if (prev && prev.parent) prev.parent.remove(prev);
        scene.add(rig.group);
        scene.userData.__cp05Rig = rig.group;
      }
      if (rig.expo != null) {
        saved = this.toneMappingExposure;
        this.toneMappingExposure = clamp(Math.max(saved, rig.expo), 0.85, 1.1);
      }
    }
    try { return orig.apply(this, arguments); }
    finally { if (saved !== null) this.toneMappingExposure = saved; }
  };
  R.__cp05CamHook = true;
}

// ---------- main ----------
export function makeCamera(shot, info) {
  shot = shot || {};
  info = info || {};
  const cam = shot.camera || {};
  let type = normType(cam.type);
  const dur = Math.max(0.5, +shot.dur || +cam.dur || 4);
  const rnd = rand(hashStr((shot.id ?? shot.index ?? '') + '|' + type + '|' + (shot.set || '')));
  const mood = clamp(+shot.sea_mood || 0, 0, 5);
  const set = String(shot.set || '').toLowerCase();
  const indoor = INDOOR.has(set);
  const atSea = set === 'sea';
  const outdoorsSea = atSea || set === 'shore';
  const time = String(shot.time || 'day').toLowerCase();
  const userLens = (typeof cam.lens === 'number' && cam.lens > 8) ? cam.lens : null;

  const camera = new THREE.PerspectiveCamera(40, ASPECT, 0.05, indoor ? 800 : 3000);
  camera.filmGauge = FILM_GAUGE;
  camera.name = 'cp05_camera';
  const tmpCam = new THREE.PerspectiveCamera(40, ASPECT, 0.05, 3000);
  tmpCam.filmGauge = FILM_GAUGE;

  // ---------- actors ----------
  const S = toV3(info.subject || info.focus, new THREE.Vector3(0, 1.45, 0));
  const focusV = info.focus ? toV3(info.focus) : null;
  const overV = info.over ? toV3(info.over) : null;
  if (focusV && focusV.y < 0.25) focusV.y += 1.4;
  if (overV && overV.y < 0.25) overV.y += 1.45;

  const actors = Array.isArray(shot.actors) ? shot.actors : [];
  const isFishTag = (a) => a === 'fish' || (a && typeof a === 'object' && (a.kind === 'fish' || a.id === 'fish' || a.name === 'fish' || a.role === 'fish'));
  const hasFish = actors.some(isFishTag);
  const fishSubject = [cam.subject, shot.subject, cam.target, shot.subject_kind].some((v) => v === 'fish');

  // held-object relation (fish in the fisherman's hands): frame face + object together
  let H = S;            // top framing point (a face)
  let L = null;         // low framing point (object in hands) or null
  let heldRef = null;
  if (hasFish || fishSubject) {
    for (const c of [overV, focusV]) {
      if (!c) continue;
      const hd = hdist(c, S), dy = c.y - S.y;
      if (hd < 0.9 && dy > 0.12 && dy < (S.y < 0.25 ? 2.0 : 1.1)) { H = c.clone(); L = S; heldRef = c; break; }
      if (hd < 0.9 && dy < -0.12 && dy > -1.1) { H = S; L = c.clone(); heldRef = c; break; }
    }
    if (!heldRef && fishSubject) { H = S.clone().add(new THREE.Vector3(0, 0.45, 0)); L = S; }
  }
  if (!L && S.y < 0.25) S.y += 1.45;   // a foot position was given → lift to head height
  const held = !!L;

  // conversation partner (for two-shots / clearance)
  let partner = null;
  for (const c of [overV, focusV]) {
    if (!c || c === heldRef) continue;
    const hd = hdist(c, S);
    if (hd >= 0.6 && hd < 25) { partner = c; break; }
  }

  // subject facing
  let yawF;
  const hl = held ? hdist(H, L) : 0;
  if (held && hl > 0.08) yawF = Math.atan2(L.x - H.x, L.z - H.z);
  else if (typeof info.subjectYaw === 'number' && isFinite(info.subjectYaw)) yawF = info.subjectYaw;
  else if (partner) yawF = Math.atan2(partner.x - S.x, partner.z - S.z);
  else yawF = 0;

  const pd = partner ? hdist(partner, S) : 0;
  const pAng = partner ? wrapAngle(Math.atan2(partner.x - S.x, partner.z - S.z) - yawF) : 0;

  let side;
  if (cam.side === -1 || cam.side === 'left') side = -1;
  else if (cam.side === 1 || cam.side === 'right') side = 1;
  else if (partner && Math.abs(pAng) > 0.06) side = -Math.sign(pAng);
  else side = rnd() < 0.5 ? -1 : 1;

  const floorY = Math.max(0, H.y - 1.55);
  const minY = atSea ? Math.max(floorY + 0.6, 1.0 + mood * 0.22) : floorY + 0.4;

  const actorPts = [S, H, L, partner, overV].filter(Boolean);

  // ---------- optional collision against scene (only if a scene reference is provided) ----------
  let colliders = null;
  const raycaster = new THREE.Raycaster();
  function findScene() {
    const c = [info.scene, shot.scene, typeof window !== 'undefined' ? window.SCENE : null,
      typeof window !== 'undefined' ? window.scene : null];
    for (const s of c) if (s && s.isObject3D) return s;
    return null;
  }
  function getColliders() {
    if (colliders) return colliders;
    colliders = [];
    const sc = findScene();
    if (!sc) return colliders;
    sc.updateMatrixWorld(true);
    sc.traverseVisible((o) => {
      if (!o.isMesh || o.isPoints || o.isLine || o.isSprite) return;
      if (o.userData && (o.userData.noCameraCollide || o.userData.cp05Rig)) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      if (mats.every((m) => !m || m.visible === false || (m.transparent && m.opacity < 0.6))) return;
      const g = o.geometry;
      if (!g) return;
      if (!g.boundingSphere) g.computeBoundingSphere();
      if (!g.boundingSphere) return;
      const r = g.boundingSphere.radius * o.matrixWorld.getMaxScaleOnAxis();
      if (!(r > 0.05 && r < 40)) return;          // skip sea, sky, ground and other huge shells
      colliders.push(o);
    });
    return colliders;
  }
  function nearActor(p) {
    for (const a of actorPts) {
      if (Math.hypot(p.x - a.x, p.z - a.z) < 0.6 && p.y < a.y + 0.6) return true;
    }
    return false;
  }

  // ---------- OTS setup ----------
  let otsCfg = null;
  if (type === 'ots') {
    const O = overV || partner;
    const D = O ? hdist(O, S) : 0;
    const maxD = indoor ? 4.3 : 9;
    if (O && !held && O !== heldRef && D >= 0.9 && D <= maxD) {
      const dir = new THREE.Vector3(S.x - O.x, 0, S.z - O.z).normalize();
      const right = new THREE.Vector3(-dir.z, 0, dir.x);
      let back = Math.max(0.8, 2.1 - D);
      if (indoor) back = Math.min(back, 5.2 - D);
      if (back >= 0.55) {
        const test = (s) => {
          const p = O.clone().addScaledVector(dir, -back).addScaledVector(right, 0.42 * s);
          return Math.abs(wrapAngle(Math.atan2(p.x - S.x, p.z - S.z) - yawF));
        };
        let s;
        if (cam.side === -1 || cam.side === 'left') s = -1;
        else if (cam.side === 1 || cam.side === 'right') s = 1;
        else s = test(1) <= test(-1) ? 1 : -1;
        if (test(s) <= OTS_MAX) otsCfg = { O: O.clone(), dir, right, s, back };
      }
    }
    if (!otsCfg) type = 'close';
  }

  // ---------- pose computation ----------
  const _pos = new THREE.Vector3(), _aim = new THREE.Vector3(), _look = new THREE.Vector3();
  const _dir = new THREE.Vector3(), _org = new THREE.Vector3(), _pr = new THREE.Vector3(), _top = new THREE.Vector3();
  const phA = rnd() * 6.283, phB = rnd() * 6.283, phC = rnd() * 6.283, phD = rnd() * 6.283, phE = rnd() * 6.283;
  const baseShake = outdoorsSea ? 0.005 + mood * 0.005 : 0.003;
  const angAmp = outdoorsSea ? 0.0015 + mood * 0.001 : 0.0008;
  const rollAmp = atSea ? 0.004 + mood * 0.006 : 0.0015;

  function clampHeight(p) {
    if (indoor) p.y = clamp(p.y, floorY + 1.3, floorY + 2.2);
    else p.y = Math.max(p.y, minY);
  }
  function indoorDist(p) {
    if (!indoor) return;
    const dx = p.x - S.x, dz = p.z - S.z, dy = p.y - S.y;
    const hd = Math.hypot(dx, dz);
    const D = Math.hypot(hd, dy);
    const Dt = clamp(D, 2, 5);
    if (Math.abs(Dt - D) < 1e-4) return;
    const nh = Math.sqrt(Math.max(0.09, Dt * Dt - dy * dy));
    const a = hd > 1e-4 ? Math.atan2(dx, dz) : yawF + side * 0.6;
    p.x = S.x + Math.sin(a) * nh;
    p.z = S.z + Math.cos(a) * nh;
  }
  function coneClamp(p) {
    const dx = p.x - S.x, dz = p.z - S.z;
    const r = Math.max(0.3, Math.hypot(dx, dz));
    let c = wrapAngle(Math.atan2(dx, dz) - yawF);
    const s = Math.sign(c) || side;
    const m = clamp(Math.abs(c), MIN_OFF, MAX_OFF);
    if (Math.abs(m - Math.abs(c)) > 1e-6) {
      c = s * m;
      p.x = S.x + Math.sin(yawF + c) * r;
      p.z = S.z + Math.cos(yawF + c) * r;
    }
  }
  function collide(p) {
    const cols = getColliders();
    if (!cols.length) return;
    _dir.subVectors(p, S);
    const len = _dir.length();
    if (len < 0.7) return;
    _dir.divideScalar(len);
    const start = 0.4;
    _org.copy(S).addScaledVector(_dir, start);
    raycaster.set(_org, _dir);
    raycaster.near = 0;
    raycaster.far = len - start + 0.2;
    const hits = raycaster.intersectObjects(cols, false);
    for (const h of hits) {
      if (nearActor(h.point)) continue;
      const nl = Math.max(0.7, start + h.distance - 0.25);
      if (nl < len) p.copy(S).addScaledVector(_dir, nl);
      break;
    }
  }
  function orient(cm, pos, look, xs, third) {
    cm.position.copy(pos);
    cm.up.set(0, 1, 0);
    cm.lookAt(look);
    const tanV = Math.tan(THREE.MathUtils.degToRad(cm.fov) * 0.5);
    if (xs) cm.rotateOnWorldAxis(UP, Math.atan(xs * tanV * cm.aspect));   // look point → NDC x = xs
    if (third) cm.rotateX(-Math.atan(third * tanV));                       // look point → NDC y = third
  }

  function poseCamera(cm, k, t, extras) {
    let aimY, xs = 0, lead = 0;
    if (k.ots) {
      _pos.copy(otsCfg.O).addScaledVector(otsCfg.dir, -k.back).addScaledVector(otsCfg.right, 0.42 * otsCfg.s);
      _pos.y = otsCfg.O.y + 0.06;
      _aim.copy(S);
      aimY = S.y;
      xs = 0.2 * otsCfg.s;           // subject on the opposite third from the foreground shoulder
    } else {
      const a = yawF + k.a;
      _pos.set(S.x + Math.sin(a) * k.dist, H.y + k.hRel, S.z + Math.cos(a) * k.dist);
      if (held) _aim.set((H.x + L.x) * 0.5, 0, (H.z + L.z) * 0.5);
      else _aim.set(S.x, 0, S.z);
      aimY = H.y;
      if (partner && k.pairW > 0) {
        _aim.x = lerp(_aim.x, (S.x + partner.x) * 0.5, k.pairW);
        _aim.z = lerp(_aim.z, (S.z + partner.z) * 0.5, k.pairW);
        aimY = lerp(H.y, (H.y + partner.y) * 0.5, k.pairW);
      }
      lead = k.lead * (1 - k.pairW) * (held ? 0.5 : 1);
    }
    if (extras) {
      const sh = baseShake * (type === 'drone' ? 2.5 : 1) * Math.max(1, _pos.distanceTo(_aim) * 0.2);
      _pos.x += wobble(t, phA, 1) * sh;
      _pos.y += wobble(t, phB, 0.8) * sh * 0.7;
      _pos.z += wobble(t, phC, 0.9) * sh;
    }
    clampHeight(_pos);
    if (!k.ots) { indoorDist(_pos); coneClamp(_pos); }
    if (extras) { collide(_pos); clampHeight(_pos); }

    cm.setFocalLength(k.f);
    if (lead > 0) {
      _dir.set(_aim.x - _pos.x, 0, _aim.z - _pos.z);
      if (_dir.lengthSq() > 1e-6) {
        _dir.normalize();
        const dotFR = Math.sin(yawF) * (-_dir.z) + Math.cos(yawF) * _dir.x;  // facing · camera-right
        xs = -0.13 * lead * Math.sign(dotFR);
      }
    }
    _look.set(_aim.x, aimY, _aim.z);
    orient(cm, _pos, _look, xs, k.third);
    if (extras) {
      cm.rotateY(wobble(t, phD, 0.5) * angAmp);
      cm.rotateX(wobble(t, phE, 0.45) * angAmp * 0.7);
      cm.rotateZ(wobble(t, phA + 1.7, 0.6) * rollAmp);
    }
  }

  // ---------- key solving (fit everything important inside the frame, above the subtitle zone) ----------
  function chk(cm, p, yMin, yMax, xMax) {
    _pr.copy(p).project(cm);
    return _pr.z > -1 && _pr.z < 1 && Math.abs(_pr.x) <= xMax && _pr.y >= yMin && _pr.y <= yMax;
  }
  function fits(cm, k) {
    _top.copy(H); _top.y += 0.14;
    if (!chk(cm, H, -0.5, 0.9, 0.85) || !chk(cm, _top, -0.5, 0.97, 0.88)) return false;
    if (held && !chk(cm, L, -0.55, 0.9, 0.85)) return false;
    if (partner && k.pairW > 0.5) {
      _top.copy(partner); _top.y += 0.14;
      if (!chk(cm, partner, -0.5, 0.9, 0.82) || !chk(cm, _top, -0.5, 0.97, 0.86)) return false;
    }
    return true;
  }
  function signedOff(base, dist) {
    let a = side * base;
    if (typeof cam.yaw === 'number') a = wrapAngle(cam.yaw - yawF);
    if (partner && pd < dist + 0.8) {                // keep the other actor from blocking the subject
      const need = Math.atan2(0.55, pd) + 0.1;
      const d = wrapAngle(a - pAng);
      if (Math.abs(d) < need) a = pAng + (d === 0 ? side : Math.sign(d)) * need;
    }
    const s = Math.sign(a) || side;
    return s * clamp(Math.abs(a), MIN_OFF, MAX_OFF);
  }
  function solve(o) {
    const k = Object.assign({ f: 40, Hf: 1.75, a: 0.6, hRel: -0.08, pair: false, third: THIRD, lead: 1,
      dist: null, fMin: 16, fMax: 70, fixedDist: false }, o);
    k.pairW = (k.pair && partner) ? 1 : 0;
    if (k.dist == null) {
      let Hf = k.Hf;
      if (held) Hf = Math.max(Hf, 2.6 * (H.y - L.y + 0.12));
      k.dist = Hf * k.f / FILM_H;
    }
    if (indoor) {
      const HfEff = k.dist * FILM_H / k.f;
      if (k.dist > 5) { k.f = Math.max(k.fMin, 5 * FILM_H / HfEff); k.dist = 5; }
      if (k.dist < 2) { k.f = Math.min(k.fMax, 2 * FILM_H / HfEff); k.dist = 2; }
    }
    k.a = signedOff(k.a, k.dist);
    for (let i = 0; i < 40; i++) {
      poseCamera(tmpCam, k, 0, false);
      tmpCam.updateMatrixWorld(true);
      if (fits(tmpCam, k)) break;
      if (indoor) {
        if (k.dist < 4.9) k.dist = Math.min(5, k.dist * 1.07);
        else if (k.f > k.fMin) k.f = Math.max(k.fMin, k.f * 0.93);
        else break;
      } else if (k.fixedDist) {
        if (k.f > k.fMin) k.f = Math.max(k.fMin, k.f * 0.93); else break;
      } else k.dist *= 1.07;
    }
    return k;
  }

  // ---------- keyframes per shot type ----------
  const lensClose = clamp(userLens || 60, 50, 70);
  const wideHf = indoor ? 3.2 : 4.6;
  const pairOK = (lim) => !!partner && pd < lim;
  let k0, k1;

  if (otsCfg) {
    const f = userLens || 42;
    k0 = { ots: true, back: otsCfg.back, f, third: THIRD };
    k1 = { ots: true, back: Math.max(0.5, otsCfg.back - 0.08), f, third: THIRD };
  } else {
    switch (type) {
      case 'close': {
        const a = 0.48 + rnd() * 0.14;
        k0 = solve({ f: lensClose, Hf: 0.75, a: a - 0.03, hRel: -0.04, fMin: 35, fMax: 70 });
        k1 = solve({ f: lensClose, Hf: 0.75, a: a + 0.03, hRel: -0.04, fMin: 35, fMax: 70 });
        k0.dist *= 1.04;
        break;
      }
      case 'wide': {
        const pair = pairOK(14);
        const f = userLens || 28;
        const h = indoor ? 0.25 : 0.45;
        k0 = solve({ f, Hf: wideHf, a: 0.66, hRel: h, pair });
        k1 = solve({ f, Hf: wideHf, a: 0.74, hRel: h + 0.08, pair });
        k1.dist *= 0.97;
        break;
      }
      case 'push_in': {
        const fa = userLens ? clamp(userLens * 0.7, 24, 50) : 35;
        k0 = solve({ f: fa, Hf: 1.9, a: 0.56, hRel: -0.02, fMax: 50 });
        k1 = solve({ f: clamp(userLens || 55, 50, 70), Hf: 0.8, a: 0.44, hRel: -0.04, fMin: 35 });
        break;
      }
      case 'pull_out': {
        k0 = solve({ f: clamp(userLens || 52, 50, 70), Hf: 0.8, a: 0.44, hRel: -0.04, fMin: 35 });
        k1 = solve({ f: 28, Hf: indoor ? 3.2 : 6.5, a: 0.74, hRel: indoor ? 0.3 : 2.2, pair: pairOK(12) });
        break;
      }
      case 'orbit': {
        const sweep = clamp(+cam.sweep || 0.65, 0.2, 0.72);
        const pair = pairOK(5);
        const f = userLens || 35;
        k0 = solve({ f, Hf: 2.3, a: 0.3, hRel: indoor ? 0.25 : 0.35, pair });
        k1 = solve({ f, Hf: 2.3, a: Math.min(MAX_OFF, 0.3 + sweep), hRel: indoor ? 0.3 : 0.5, pair });
        const d = Math.max(k0.dist, k1.dist);           // constant radius for a clean orbit
        k0.dist = d; k1.dist = d;
        break;
      }
      case 'drone': {
        if (indoor) {
          const f = userLens || 24;
          k0 = solve({ f, Hf: 3.4, a: 0.55, hRel: 1.0, pair: pairOK(8), third: 0.2 });
          k1 = solve({ f, Hf: 3.4, a: 0.66, hRel: 1.0, pair: pairOK(8), third: 0.2 });
        } else {
          const f = userLens || 24;
          const d = clamp(partner && pd < 20 ? pd + 16 : 18, 14, 40);
          k0 = solve({ f, dist: d, a: 0.5, hRel: d * 0.55, pair: pairOK(20), third: 0.12, lead: 0, fixedDist: true });
          k1 = solve({ f, dist: d * 0.88, a: 0.66, hRel: d * 0.48, pair: pairOK(20), third: 0.12, lead: 0, fixedDist: true });
        }
        break;
      }
      case 'medium':
      default: {
        const pair = pairOK(4.5);
        const f = userLens || 40;
        const base = pair ? 0.72 : 0.56;
        k0 = solve({ f, Hf: pair ? 1.9 : 1.75, a: base - 0.04, hRel: -0.1, pair, fMax: 55 });
        k1 = solve({ f, Hf: pair ? 1.9 : 1.75, a: base + 0.04, hRel: -0.08, pair, fMax: 55 });
        k1.dist *= 0.95;
        break;
      }
    }
  }

  const K = { ots: false, f: 40, dist: 3, a: 0.5, hRel: 0, pairW: 0, third: THIRD, lead: 0, back: 1 };
  function interp(u) {
    if (k0.ots) {
      K.ots = true; K.back = lerp(k0.back, k1.back, u); K.f = lerp(k0.f, k1.f, u);
      K.third = THIRD; K.lead = 0; K.pairW = 0;
      return K;
    }
    K.ots = false;
    K.f = lerp(k0.f, k1.f, u);
    K.dist = k0.dist * Math.pow(k1.dist / k0.dist, u);
    K.a = lerpAngle(k0.a, k1.a, u);
    K.hRel = lerp(k0.hRel, k1.hRel, u);
    K.pairW = lerp(k0.pairW, k1.pairW, u);
    K.third = lerp(k0.third, k1.third, u);
    K.lead = lerp(k0.lead, k1.lead, u);
    return K;
  }

  // ---------- face fill light rig (keeps faces readable at night / in storms) ----------
  const night = time === 'night';
  const storm = mood >= 4;
  let fillE = ({ day: 0.08, dawn: 0.3, dusk: 0.38, night: 0.85 })[time] ?? 0.1;
  if (storm) fillE = Math.max(fillE, 0.45 + (mood - 4) * 0.35);
  let fillColor = 0xfff4e6;
  if (night) fillColor = indoor ? 0xffc58f : 0xc4d2ff;
  else if (time === 'dusk') fillColor = 0xffcf9e;
  else if (time === 'dawn') fillColor = 0xffe0c0;
  if (storm && !indoor) fillColor = 0xc0ccff;

  const group = new THREE.Group();
  group.name = 'cp05_cam_fill';
  group.userData.cp05Rig = true;
  const spot = new THREE.SpotLight(fillColor, 0, 10, 0.4, 0.9, 2);
  spot.castShadow = false;
  group.add(spot);
  group.add(spot.target);
  const closeLike = type === 'close' || type === 'push_in' || type === 'ots' || !!otsCfg;
  const rig = { group, spot, expo: (night || storm) ? (closeLike ? 1.05 : 1.0) : null };
  camera.userData.cp05Rig = rig;
  installHook();

  const _r = new THREE.Vector3(), _lp = new THREE.Vector3();
  function updateRig(k) {
    _r.set(1, 0, 0).applyQuaternion(camera.quaternion);
    _r.y = 0;
    if (_r.lengthSq() < 1e-6) _r.set(1, 0, 0); else _r.normalize();
    const tgt = k.ots ? S : H;
    _lp.copy(camera.position).addScaledVector(UP, 0.45).addScaledVector(_r, 0.35 * side);
    const dl = Math.max(0.5, _lp.distanceTo(tgt));
    spot.position.copy(_lp);
    spot.target.position.copy(tgt);
    spot.intensity = fillE * dl * dl * (dl > 8 ? 0.6 : 1);
    spot.distance = dl * 2.5 + 2;
    spot.angle = clamp(Math.atan2(dl > 8 ? 3 : 1.4, dl), 0.1, 0.85);
    spot.updateMatrixWorld(true);
    spot.target.updateMatrixWorld(true);
  }

  function apply(t) {
    const u = easeInOut(t / dur);
    const k = interp(u);
    poseCamera(camera, k, t, true);
    camera.near = 0.05;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
    updateRig(k);
  }

  apply(0);

  return {
    camera,
    update(t) { apply(clamp(+t || 0, 0, dur * 1.5)); },
  };
}
