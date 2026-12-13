// camera.js — CP05 camera rig (three.js r170). Deterministic, no clocks, no randomness.
import * as THREE from 'three';

const FILM_GAUGE = 36;                       // mm, horizontal (full frame); with 16:9 → 20.25 mm film height
const FILM_H = FILM_GAUGE / (16 / 9);
const THIRD_NDC = 1 / 3;                     // upper third line in NDC (y = +1/3)

// ---------- small deterministic helpers ----------
function hashStr(s) {
  let h = 2166136261 >>> 0;
  s = String(s);
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
  return h;
}
function rand(seed) {                        // mulberry32 → returns function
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
function easeInOut(u) {                      // smootherstep — gentle start & stop
  u = clamp(u, 0, 1);
  return u * u * u * (u * (u * 6 - 15) + 10);
}
function lerpAngle(a, b, k) {
  let d = b - a;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  return a + d * k;
}
function toV3(v, fb) {
  if (!v) return fb ? fb.clone() : new THREE.Vector3(0, 1.4, 0);
  if (v.isVector3) return v.clone();
  if (Array.isArray(v)) return new THREE.Vector3(v[0] || 0, v[1] || 0, v[2] || 0);
  return new THREE.Vector3(v.x || 0, v.y || 0, v.z || 0);
}
// focal length that makes a subject of `size` metres fill `frac` of frame height at distance d
function distForFrame(size, frac, f) { return (size / frac) * f / FILM_H; }
// smooth pseudo-noise from summed sines (deterministic)
function wobble(t, ph, speed) {
  return Math.sin(t * 0.71 * speed + ph) * 0.6 + Math.sin(t * 1.37 * speed + ph * 2.3) * 0.3 +
         Math.sin(t * 2.91 * speed + ph * 0.7) * 0.1;
}

// ---------- main ----------
export function makeCamera(shot, info) {
  shot = shot || {};
  info = info || {};
  const cam = shot.camera || {};
  const type = cam.type || 'medium';
  const dur = Math.max(0.5, +shot.dur || +cam.dur || 4);
  const seed = hashStr((shot.id ?? shot.index ?? '') + '|' + type + '|' + (shot.set || ''));
  const rnd = rand(seed);
  const mood = clamp(+shot.sea_mood || 0, 0, 5);
  const outdoorsSea = shot.set === 'sea' || shot.set === 'shore';

  const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.05, 3000);
  camera.filmGauge = FILM_GAUGE;

  // --- subject / focus geometry ---
  const focus = toV3(info.focus, new THREE.Vector3(0, 1.3, 0));
  const subject = info.subject ? toV3(info.subject) : focus.clone();
  if (subject.y < 0.4) subject.y += 1.45;    // if given a foot position, lift to head height
  if (focus.y < 0.2) focus.y = Math.max(focus.y, subject.y * 0.85);

  const pairVec = new THREE.Vector3(focus.x - subject.x, 0, focus.z - subject.z);
  const pairDist = pairVec.length();
  const isPair = pairDist > 0.6 && pairDist < 25;
  const mid = subject.clone().lerp(focus, 0.5);

  // --- base azimuth (direction from pivot to camera, 0 = +Z) ---
  const side = cam.side === -1 || cam.side === 'left' ? -1 : 1;
  let baseAz;
  if (typeof cam.yaw === 'number') baseAz = cam.yaw;
  else if (isPair) {
    // perpendicular to the line of action (180° rule), choose the side facing +Z by default
    const perp = new THREE.Vector3(-pairVec.z, 0, pairVec.x).normalize();
    if (perp.z < 0) perp.negate();
    if (side < 0) perp.negate();
    baseAz = Math.atan2(perp.x, perp.z);
    // slight 3/4 bias toward the subject's face
    const toSubj = Math.atan2(subject.x - focus.x, subject.z - focus.z);
    baseAz = lerpAngle(baseAz, toSubj, 0.18);
  } else {
    baseAz = side * (0.28 + rnd() * 0.22);   // 3/4 front view of a +Z-facing actor
  }

  const userLens = typeof cam.lens === 'number' ? cam.lens : null;
  const drift = (rnd() < 0.5 ? -1 : 1);      // lateral drift direction

  // keyframes: {pivot:'subject'|'mid', f, dist, az, h(height above pivot), third:bool, pitchDown}
  let k0, k1;
  const P = (o) => Object.assign({ pivot: 'subject', f: 40, dist: 3, az: baseAz, h: 0.05, third: true, extraPitch: 0 }, o);

  switch (type) {
    case 'wide': {
      const f = userLens || 28;
      const span = isPair ? pairDist + 4 : 5;
      const d = clamp(distForFrame(span, 0.95, f) * 0.6, 7, 16);
      k0 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d, az: baseAz - drift * 0.06, h: 0.35 });
      k1 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d * 0.97, az: baseAz + drift * 0.06, h: 0.45 });
      break;
    }
    case 'medium': {
      const f = userLens || 40;
      const d = isPair ? clamp(distForFrame(pairDist + 1.6, 0.95, f) * 0.6, 3, 7) : distForFrame(1.0, 0.75, f);
      k0 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d, az: baseAz - drift * 0.04, h: 0.1 });
      k1 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d * 0.95, az: baseAz + drift * 0.04, h: 0.08 });
      break;
    }
    case 'close': {
      const f = userLens || 60;
      const d = distForFrame(0.25, 1 / 3, f);  // face ≈ 1/3 of frame height
      k0 = P({ f, dist: d * 1.04, az: baseAz * 0.8 - drift * 0.025, h: 0.03 });
      k1 = P({ f, dist: d, az: baseAz * 0.8 + drift * 0.025, h: 0.02 });
      break;
    }
    case 'push_in': {
      const fa = userLens ? userLens * 0.7 : 35, fb = userLens || 55;
      k0 = P({ f: fa, dist: distForFrame(1.7, 0.7, fa), az: baseAz, h: 0.2 });
      k1 = P({ f: fb, dist: distForFrame(0.25, 0.3, fb), az: baseAz * 0.7, h: 0.03 });
      break;
    }
    case 'pull_out': {
      const fa = userLens || 50, fb = 28;
      const endD = clamp(isPair ? pairDist + 9 : 10, 8, 18);
      k0 = P({ f: fa, dist: distForFrame(0.25, 0.3, fa), az: baseAz * 0.7, h: 0.03 });
      k1 = P({ pivot: isPair ? 'mid' : 'subject', f: fb, dist: endD, az: baseAz + drift * 0.12, h: 2.2, third: true });
      break;
    }
    case 'orbit': {
      const f = userLens || 35;
      const d = isPair ? clamp(pairDist + 3, 3.5, 9) : 4.2;
      const sweep = (cam.sweep || 0.75) * drift;
      k0 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d, az: baseAz - sweep * 0.5, h: 0.4 });
      k1 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d, az: baseAz + sweep * 0.5, h: 0.55 });
      break;
    }
    case 'drone': {
      const f = userLens || 24;
      const d = clamp(isPair ? pairDist + 16 : 18, 14, 40);
      k0 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d, az: baseAz - drift * 0.15, h: d * 0.55, third: false });
      k1 = P({ pivot: isPair ? 'mid' : 'subject', f, dist: d * 0.88, az: baseAz + drift * 0.15, h: d * 0.48, third: false });
      break;
    }
    case 'ots': default: {
      k0 = null; k1 = null;                   // handled separately
      break;
    }
  }

  // --- OTS setup: behind the subject's shoulder, looking at focus (the other party) ---
  let ots = null;
  if (type === 'ots' || !k0) {
    const fwd = isPair ? pairVec.clone().normalize() : new THREE.Vector3(0, 0, 1);
    const right = new THREE.Vector3(fwd.z, 0, -fwd.x);  // right of subject as he faces target
    const target = isPair ? focus.clone() : subject.clone().addScaledVector(fwd, 3);
    const f = userLens || 45;
    ots = { fwd, right, target, f };
  }

  // --- handheld / sea motion amplitudes ---
  const baseShake = outdoorsSea ? 0.006 + mood * 0.006 : 0.004;
  const shakeK = type === 'drone' ? 2.5 : 1;
  const rollAmp = (shot.set === 'sea' ? 0.004 + mood * 0.006 : 0.0015);
  const phA = rnd() * 6.283, phB = rnd() * 6.283, phC = rnd() * 6.283;

  const tmpPivot = new THREE.Vector3();
  const pos = new THREE.Vector3();
  const look = new THREE.Vector3();

  function thirdsTilt(fovDeg) {
    // angle that puts the look point on the upper-third line
    return Math.atan(THIRD_NDC * Math.tan(THREE.MathUtils.degToRad(fovDeg) * 0.5));
  }

  function apply(t) {
    const u = easeInOut(t / dur);
    let f, third = true;

    if (ots) {
      f = ots.f;
      const subj = subject;
      // camera behind & to the right of subject's shoulder, slow creep forward
      const back = lerp(1.05, 0.95, u);
      pos.copy(subj)
        .addScaledVector(ots.fwd, -back)
        .addScaledVector(ots.right, lerp(0.5, 0.44, u) * side)
        .add(new THREE.Vector3(0, lerp(0.12, 0.1, u), 0));
      look.copy(ots.target).addScaledVector(ots.right, 0.15 * side);
    } else {
      f = lerp(k0.f, k1.f, u);
      const dist = lerp(k0.dist, k1.dist, u);
      const az = lerpAngle(k0.az, k1.az, u);
      const h = lerp(k0.h, k1.h, u);
      const pv0 = k0.pivot === 'mid' ? mid : subject;
      const pv1 = k1.pivot === 'mid' ? mid : subject;
      tmpPivot.copy(pv0).lerp(pv1, u);
      // horizontal distance chosen so that true distance ≈ dist
      const horiz = Math.sqrt(Math.max(0.01, dist * dist - h * h * 0.5));
      pos.set(tmpPivot.x + Math.sin(az) * horiz, tmpPivot.y + h, tmpPivot.z + Math.cos(az) * horiz);
      look.copy(tmpPivot);
      third = !(k0.third === false && k1.third === false);
      if (type === 'pull_out') third = true;
    }

    // handheld breathing
    const sh = baseShake * shakeK * Math.max(1, pos.distanceTo(look) * 0.25);
    pos.x += wobble(t, phA, 1) * sh;
    pos.y += wobble(t, phB, 0.8) * sh * 0.7;
    pos.z += wobble(t, phC, 0.9) * sh;
    pos.y = Math.max(pos.y, shot.set === 'sea' ? 0.9 : 0.35);  // never under the sand / water

    camera.setFocalLength(f);
    camera.position.copy(pos);
    camera.up.set(0, 1, 0);
    camera.lookAt(look);

    if (third) {
      // tilt down so the subject's head sits on the upper-third line (never in subtitle zone)
      let tilt = thirdsTilt(camera.fov);
      // if camera is well above the subject, don't over-tilt
      const elev = Math.atan2(pos.y - look.y, Math.hypot(pos.x - look.x, pos.z - look.z));
      if (elev > 0.5) tilt *= 0.5;
      camera.rotateX(-tilt);
    }
    // gentle roll (boat sway / handheld)
    camera.rotateZ(wobble(t, phA + 1.7, 0.6) * rollAmp);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
  }

  apply(0);

  return {
    camera,
    update(t) { apply(clamp(+t || 0, 0, dur * 1.5)); },
  };
}
