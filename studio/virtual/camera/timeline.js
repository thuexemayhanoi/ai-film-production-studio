// Timeline tất định cho một shot: camera, cửa, đèn tính thuần từ (shot, frame).
// Toạ độ trong shot là DỮ LIỆU Z-up (mét); chỉ đổi sang three tại toThree().
import * as THREE from 'three';
import { toThree } from '../world/build.js';

const SENSOR_W_MM = 36; // cảm biến full-frame, tiêu cự quy đổi theo chiều ngang

const smooth = (t) => t * t * (3 - 2 * t);

// Lấy giá trị một trường (mảng số hoặc số) theo frame bằng Hermite:
// tiếp tuyến Catmull-Rom không đều ở điểm giữa, 0 ở hai đầu (tự tăng/giảm tốc).
export function hermiteTrack(keys, field, frame) {
  if (!keys.length) return null;
  if (frame <= keys[0].f) return keys[0][field];
  const n = keys.length;
  if (frame >= keys[n - 1].f) return keys[n - 1][field];
  let i = 0;
  while (i < n - 2 && frame >= keys[i + 1].f) i++;
  const k1 = keys[i], k2 = keys[i + 1];
  const dt = k2.f - k1.f;
  const t = (frame - k1.f) / dt;
  const tan = (j) => {
    if (j <= 0 || j >= n - 1 || keys[j].hold) return null; // đầu/cuối hoặc điểm dừng: vận tốc 0
    const a = keys[j - 1], b = keys[j + 1];
    return { a: a[field], b: b[field], span: b.f - a.f };
  };
  const h00 = 2 * t ** 3 - 3 * t ** 2 + 1, h10 = t ** 3 - 2 * t ** 2 + t;
  const h01 = -2 * t ** 3 + 3 * t ** 2, h11 = t ** 3 - t ** 2;
  const m1 = tan(i), m2 = tan(i + 1);
  const one = (p1, p2, ma, mb) => {
    const t1 = ma ? ((ma.b - ma.a) / ma.span) * dt : 0;
    const t2 = mb ? ((mb.b - mb.a) / mb.span) * dt : 0;
    return h00 * p1 + h10 * t1 + h01 * p2 + h11 * t2;
  };
  const v1 = k1[field], v2 = k2[field];
  if (Array.isArray(v1)) {
    return v1.map((_, c) => one(v1[c], v2[c],
      m1 && { a: m1.a[c], b: m1.b[c], span: m1.span },
      m2 && { a: m2.a[c], b: m2.b[c], span: m2.span }));
  }
  return one(v1, v2, m1 && m1, m2 && m2);
}

// Track bậc thang/tuyến tính có làm mềm (cửa, then, đèn).
export function stepTrack(keys, field, frame, { ease = true, discrete = false } = {}) {
  if (!keys || !keys.length) return undefined;
  if (frame <= keys[0].f) return keys[0][field];
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i], b = keys[i + 1];
    if (frame < b.f) {
      if (discrete || typeof a[field] !== 'number') return a[field];
      const t = (frame - a.f) / (b.f - a.f);
      return a[field] + (b[field] - a[field]) * (ease ? smooth(t) : t);
    }
  }
  return keys[keys.length - 1][field];
}

function resolvePoint(p, world) {
  if (typeof p === 'string') return world.anchor(p); // "DOOR_01.inside"
  return toThree(p);
}

export function focalToVFov(focalMm, aspect) {
  const sensorH = SENSOR_W_MM / aspect;
  return THREE.MathUtils.radToDeg(2 * Math.atan(sensorH / (2 * focalMm)));
}

export function evalShot(shot, frame, world) {
  const cam = shot.camera;
  // Chuyển anchor chuỗi thành toạ độ dữ liệu trước khi nội suy.
  const keys = cam.keys.map((k) => ({
    ...k,
    pos: typeof k.pos === 'string' ? dataOf(world.anchor(k.pos)) : k.pos,
    look: typeof k.look === 'string' ? dataOf(world.anchor(k.look)) : k.look,
  }));
  const posD = hermiteTrack(keys, 'pos', frame);
  const lookD = hermiteTrack(keys, 'look', frame);
  const focal = hermiteTrack(keys, 'focal_mm', frame) ?? 28;
  const door = shot.door || [{ f: 0, open_deg: 0, latched: true, lift: 0 }];
  const lampKeys = shot.lamp || [{ f: 0, lit: true, at: 'TABLE_01.top_lamp' }];
  const at = stepTrack(lampKeys, 'at', frame, { discrete: true });
  return {
    frame,
    lighting: stepTrack(shot.lighting_keys, 'preset', frame, { discrete: true }) || shot.lighting || 'night_oil_lamp',
    camera: { pos: toThree(posD), look: toThree(lookD), focal_mm: focal, pos_data: posD.map((v) => +v.toFixed(3)) },
    door: {
      open_deg: stepTrack(door, 'open_deg', frame),
      lift: stepTrack(door, 'lift', frame) ?? 0,
      latched: stepTrack(door, 'latched', frame, { discrete: true }),
    },
    lamp: { lit: stepTrack(lampKeys, 'lit', frame, { discrete: true }), at, pos: at && at.includes('.') ? resolvePoint(at, world) : null },
  };
}

function dataOf(v3) { return [v3.x, -v3.z, v3.y]; }

export function applyCamera(camera, c, renderer) {
  const size = renderer.getSize(new THREE.Vector2());
  camera.aspect = size.x / size.y;
  camera.fov = focalToVFov(c.focal_mm, camera.aspect);
  camera.position.copy(c.pos);
  camera.up.set(0, 1, 0);
  camera.lookAt(c.look);
  camera.updateProjectionMatrix();
}
