// Bộ giải lần diễn (studio.performance.compiled/1): tư thế diễn viên, cửa, đèn cho MỌI khung.
// Mọi kết quả là hàm thuần của số khung. Kế hoạch (dấu chân, lịch chớp, điểm cửa) được tính sẵn khi tạo.
import * as THREE from 'three';
import { toThree, rng } from '../world/core.js';
import { buildBody } from './body.js';

const SCHEMA = 'studio.performance.compiled/1';
const D2R = Math.PI / 180, R2D = 180 / Math.PI;
const SWING = 0.78;        // tỉ lệ pha vung trong một nhịp
const BLEND_FR = 10;       // số khung trả tay về nghỉ
const LATCH_LIFT = 0.025;  // độ nhấc then (m) nếu world không tự nâng điểm then
const TOE_OUT = 4;         // độ xoay mũi chân ra ngoài
const DIM_KEYS = ['height', 'eyeHeight', 'shoulderHeight', 'hipHeight', 'thigh', 'shin', 'ankleHeight',
  'footLen', 'upperArm', 'forearm', 'handLen', 'hipHalfWidth', 'shoulderHalfWidth'];
const LOWER_ACTS = ['walk_to', 'turn_to', 'sit', 'stand_up'];
const DOOR_ACTS = ['unlatch', 'latch', 'push_open', 'pull_open', 'close'];

// ---- tiện ích số học ----
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const clamp01 = (v) => clamp(v, 0, 1);
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => { t = clamp01(t); return t * t * (3 - 2 * t); };
const smoother = (t) => { t = clamp01(t); return t * t * t * (t * (t * 6 - 15) + 10); };
const wrap = (a) => ((((a + 180) % 360) + 360) % 360) - 180;
const lerpAng = (a, b, t) => a + wrap(b - a) * t;
const circMean2 = (a, b) => wrap(a + wrap(b - a) * 0.5);
const fwdX = (h) => -Math.sin(h * D2R), fwdY = (h) => Math.cos(h * D2R);
const rightX = (h) => Math.cos(h * D2R), rightY = (h) => Math.sin(h * D2R);
const headingOf = (dx, dy) => Math.atan2(-dx, dy) * R2D;
const fromThree = (v) => [v.x, -v.z, v.y];
const v3lerp = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const add3 = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const dist3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const isNum = (x) => x !== null && x !== '' && Number.isFinite(Number(x));

function normHand(h, def) {
  if (!h) return def;
  const s = String(h).toLowerCase();
  if (s === 'l' || s.startsWith('left')) return 'L';
  if (s === 'r' || s.startsWith('right')) return 'R';
  return def;
}
function parseHandOwner(own) {
  if (!own) return null;
  const m = /^([^.]+)\.(left|right)_hand$/i.exec(String(own));
  return m ? { actor: m[1], hand: m[2].toLowerCase() === 'left' ? 'L' : 'R' } : null;
}
async function loadJSON(path, what) {
  let res;
  try { res = await fetch(path); } catch (err) { throw new Error(`Không tải được ${what} (${path}): ${err.message}`); }
  if (!res.ok) throw new Error(`Không tải được ${what} (${path}): HTTP ${res.status}`);
  try { return await res.json(); } catch (err) { throw new Error(`${what} không phải JSON hợp lệ (${path})`); }
}

// ---- đường đi theo độ dài cung ----
function makePath(pts) {
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  return { pts, cum, L: cum[cum.length - 1] };
}
function pathPoint(P, s) {
  const { pts, cum, L } = P;
  if (s <= 0 || pts.length < 2) return [pts[0][0], pts[0][1]];
  if (s >= L) { const q = pts[pts.length - 1]; return [q[0], q[1]]; }
  let i = 1;
  while (i < cum.length - 1 && cum[i] < s) i++;
  const len = cum[i] - cum[i - 1];
  const u = len > 1e-9 ? (s - cum[i - 1]) / len : 0;
  return [lerp(pts[i - 1][0], pts[i][0], u), lerp(pts[i - 1][1], pts[i][1], u)];
}
function pathHeading(P, s) {
  const d = Math.min(0.2, P.L * 0.5);
  const a = pathPoint(P, s - d), b = pathPoint(P, s + d);
  return headingOf(b[0] - a[0], b[1] - a[1]);
}
// pitch bàn chân theo pha vung: −12° lúc nhấc, +8° trước khi chạm
function swingPitch(s) {
  if (s < 0.2) return -12 * ease(s / 0.2);
  if (s < 0.55) return lerp(-12, 0, ease((s - 0.2) / 0.35));
  if (s < 0.85) return 8 * ease((s - 0.55) / 0.3);
  return 8 * (1 - ease((s - 0.85) / 0.15));
}
// trạng thái một bàn chân trong đoạn có bước: chân trụ cố định tuyệt đối tại dấu chân
function footState(startFoot, steps, t) {
  let cur = null;
  for (let i = steps.length - 1; i >= 0; i--) if (steps[i].t0 <= t) { cur = steps[i]; break; }
  const g0 = cur ? cur.to : startFoot;
  if (!cur || t >= cur.t1) return { x: g0.x, y: g0.y, z: g0.z, h: g0.h, arc: g0.arc || 0, pitch: 0, s: -1 };
  const s = (t - cur.t0) / (cur.t1 - cur.t0), e = smoother(s), f = cur.from, g = cur.to;
  return {
    x: lerp(f.x, g.x, e), y: lerp(f.y, g.y, e),
    z: lerp(f.z, g.z, e) + cur.lift * Math.sin(Math.PI * s),
    h: wrap(lerpAng(f.h, g.h, e)), arc: lerp(f.arc || 0, g.arc || 0, e), pitch: swingPitch(s), s,
  };
}
const stillFoot = (f) => ({ x: f.x, y: f.y, z: f.z, h: f.h, arc: f.arc || 0, pitch: 0, s: -1 });

const VISEME = {
  sil: [0, 0], x: [0, 0], pp: [0.04, 0.1], b: [0.04, 0.1], m: [0.04, 0.1], p: [0.04, 0.1], ff: [0.12, 0.3], f: [0.12, 0.3],
  th: [0.2, 0.3], dd: [0.28, 0.35], d: [0.28, 0.35], kk: [0.3, 0.3], k: [0.3, 0.3], ch: [0.25, 0.2], ss: [0.15, 0.5], s: [0.15, 0.5],
  nn: [0.2, 0.35], rr: [0.3, 0.2], aa: [0.6, 0.35], a: [0.6, 0.35], e: [0.42, 0.6], i: [0.28, 0.7], ih: [0.28, 0.7],
  o: [0.5, 0.05], oh: [0.5, 0.05], u: [0.3, 0.0], ou: [0.3, 0.0],
};
const visemeShape = (v) => VISEME[String(v || '').toLowerCase()] || [0.3, 0.3];
function smooth3(arr) {
  const c = Float32Array.from(arr);
  for (let i = 1; i < arr.length - 1; i++) arr[i] = (c[i - 1] + 2 * c[i] + c[i + 1]) / 4;
}

export async function createActors(world, shot, { quality = 'high' } = {}) {
  // ---- kiểm tra đầu vào ----
  if (!world || !world.scene) throw new Error('createActors: thiếu world hoặc world.scene');
  if (!shot || !Array.isArray(shot.frames) || shot.frames.length < 2 || !isNum(shot.frames[0]))
    throw new Error('createActors: shot.frames phải có dạng [đầu, cuối)');
  if (!shot.performance) throw new Error('createActors: shot.performance trống — shot có diễn viên cần lần diễn đã biên dịch');
  const ids = Array.isArray(shot.actors) ? shot.actors.map(String) : [];
  if (ids.length && !shot.cast_dir) throw new Error('createActors: thiếu shot.cast_dir để tải hồ sơ diễn viên');

  const perf = await loadJSON(shot.performance, 'lần diễn');
  if (!perf || typeof perf !== 'object') throw new Error('Lần diễn rỗng hoặc sai định dạng');
  if (perf.schema && perf.schema !== SCHEMA) throw new Error(`Lần diễn sai schema: "${perf.schema}" (cần "${SCHEMA}")`);
  const F0 = Number(shot.frames[0]);
  const P0 = Number(shot.perf_frame0) || 0;
  const fps = Number(perf.fps) > 0 ? Number(perf.fps) : 24;
  const dur = Math.floor(Number(perf.duration_frames));
  if (!(dur > 0)) throw new Error('Lần diễn thiếu duration_frames hợp lệ');
  const start = perf.start_state || {};
  const attachments = Array.isArray(perf.attachments) ? perf.attachments : [];
  const events = (Array.isArray(perf.events) ? perf.events : []).map((e, i) => {
    const fl = e && e.frames_local;
    if (!Array.isArray(fl) || fl.length < 2 || !isNum(fl[0]) || !isNum(fl[1]))
      throw new Error(`Sự kiện #${i} (${e && e.action}) thiếu frames_local [a,b) hợp lệ`);
    const a = Math.max(0, Number(fl[0]));
    return Object.assign({}, e, { _a: a, _b: Math.max(a + 1, Number(fl[1])), _i: i });
  }).sort((x, y) => x._a - y._a || x._i - y._i);

  const floorZ = (x, y) => {
    const z = typeof world.floorHeight === 'function' ? Number(world.floorHeight(x, y)) : 0;
    return Number.isFinite(z) ? z : 0;
  };
  const anchorCache = new Map();
  function safeAnchor(name) {
    if (anchorCache.has(name)) return anchorCache.get(name);
    let p = null;
    const mk = /^MARK\.(.+)$/.exec(String(name));
    if (mk && perf.marks && Array.isArray(perf.marks[mk[1]])) { p = perf.marks[mk[1]].map(Number); anchorCache.set(name, p); return p; }
    try {
      const q = world.anchor(name);
      if (Array.isArray(q) && q.length >= 3) p = [+q[0], +q[1], +q[2]];
      else if (q && q.isVector3) p = [q.x, -q.z, q.y]; // world.anchor trả Vector3 three → đổi về dữ liệu
    } catch (err) { console.warn(`[actors] Không tìm thấy anchor "${name}": ${err.message}`); }
    anchorCache.set(name, p);
    return p;
  }
  function resolvePoint(tp, target, zOff = 0) {
    if (Array.isArray(tp) && tp.length >= 2 && isNum(tp[0]) && isNum(tp[1])) {
      const x = +tp[0], y = +tp[1];
      return [x, y, isNum(tp[2]) ? +tp[2] : floorZ(x, y) + zOff];
    }
    if (typeof target === 'string' && target.includes('.')) return safeAnchor(target);
    if (typeof target === 'string' && start[target] && Array.isArray(start[target].pos)) {
      const p = start[target].pos, x = +p[0], y = +p[1];
      return [x, y, isNum(p[2]) ? +p[2] + zOff : floorZ(x, y) + zOff];
    }
    return null;
  }

  // ---- tải hồ sơ & dựng thân ----
  const profiles = new Map();
  await Promise.all(ids.map(async (id) => profiles.set(id, await loadJSON(`${shot.cast_dir}/${id}.json`, `hồ sơ diễn viên ${id}`))));
  const bodies = new Map();
  const actors = [];
  for (const id of ids) {
    const body = buildBody(profiles.get(id), { quality });
    if (!body || !body.root || typeof body.setPose !== 'function') throw new Error(`buildBody(${id}) trả về đối tượng không hợp lệ`);
    const d = body.dims || {};
    for (const k of DIM_KEYS) if (!(Number(d[k]) > 0)) throw new Error(`Diễn viên ${id}: dims.${k} không hợp lệ (${d[k]})`);
    bodies.set(id, body);
    world.scene.add(body.root);
    actors.push({
      id, body, dims: d, stride: 0.36 * d.height, spread: d.hipHalfWidth * 1.1,
      reach: d.upperArm + d.forearm + 0.45 * d.handLen, hasPole: !!(profiles.get(id) || {}).pole,
      evs: events.filter((e) => String(e.actor) === id),
    });
  }
  const actorById = new Map(actors.map((A) => [A.id, A]));

  // ---- hiện/ẩn: start_state[id].visible + sự kiện appear/disappear (đổi ngay tại khung đầu sự kiện) ----
  for (const A of actors) {
    const v0 = !(start[A.id] && start[A.id].visible === false);
    A.vis = [{ f: -Infinity, v: v0 }].concat(A.evs.filter((e) => e.action === 'appear' || e.action === 'disappear')
      .map((e) => ({ f: e._a, v: e.action === 'appear' })));
  }
  const visibleAt = (A, t) => { let v = true; for (const k of A.vis) if (t >= k.f) v = k.v; return v; };

  // ---- sự kiện thế giới có chủ ý (ví dụ ghế tự dịch): không phải lỗi vật lý ----
  const worldEvents = (Array.isArray(perf.world_events) ? perf.world_events : []).map((w) => {
    const o = world.objects && world.objects.get(w.object);
    if (!o) { console.warn(`[actors] world_event: không thấy đối tượng ${w.object}`); return null; }
    return { ...w, o, base: o.position.clone(), baseRotY: o.rotation.y, a: +w.frames_local[0], b: +w.frames_local[1] };
  }).filter(Boolean);
  function applyWorldEvents(t, dbg) {
    for (const w of worldEvents) {
      const u = smoother(clamp01((t - w.a) / Math.max(1, w.b - w.a)));
      w.o.position.set(w.base.x + w.delta[0] * u, w.base.y, w.base.z - w.delta[1] * u);
      w.o.rotation.y = w.baseRotY + (w.dheading * u * Math.PI) / 180;
      if (dbg) (dbg.world = dbg.world || {})[w.object] = { u, offset: [w.delta[0] * u, w.delta[1] * u], dheading: w.dheading * u, intentional: true };
    }
  }

  // ---- cửa: suy từ sự kiện + start_state ----
  const doorId = Object.keys(start).find((k) => /^DOOR/i.test(k)) || 'DOOR_01';
  const ds0 = start[doorId] || {};
  const door0 = { open_deg: Number(ds0.open_deg) || 0, latched: !!ds0.latched, lift: ds0.latched ? 0 : 1 };
  const doorEvs = events.filter((e) => DOOR_ACTS.includes(e.action) &&
    (!e.target || String(e.target) === doorId || /^DOOR/i.test(String(e.target))));
  {
    let cur = { ...door0 };
    for (const e of doorEvs) {
      e._before = { ...cur };
      const nx = { ...cur };
      if (e.action === 'unlatch') { nx.latched = false; nx.lift = 1; }
      else if (e.action === 'latch') { nx.latched = true; nx.lift = 0; }
      else if (e.action === 'push_open' || e.action === 'pull_open') nx.open_deg = isNum(e.end_deg) ? +e.end_deg : 90;
      else nx.open_deg = 0;
      e._after = nx;
      cur = nx;
    }
  }
  function doorAt(t) {
    let k = -1;
    for (let i = 0; i < doorEvs.length; i++) { if (doorEvs[i]._a <= t) k = i; else break; }
    if (k < 0) return { ...door0 };
    const e = doorEvs[k], B = e._before, Af = e._after;
    if (t >= e._b) return { open_deg: Af.open_deg, latched: Af.latched, lift: Af.lift };
    const u = (t - e._a) / (e._b - e._a);
    switch (e.action) {
      case 'unlatch': return { open_deg: B.open_deg, latched: true, lift: lerp(B.lift, 1, ease((u - 0.4) / 0.3)) };
      case 'latch': return { open_deg: B.open_deg, latched: false, lift: lerp(B.lift, 0, ease((u - 0.4) / 0.3)) };
      case 'push_open': case 'pull_open': return { open_deg: lerp(B.open_deg, Af.open_deg, smoother(u)), latched: B.latched, lift: B.lift };
      default: return { open_deg: lerp(B.open_deg, 0, smoother(u)), latched: B.latched, lift: B.lift };
    }
  }
  {
    const dsl = perf.door_states && perf.door_states[doorId];
    if (Array.isArray(dsl)) {
      let bad = 0;
      for (const s of dsl) {
        if (!s || !isNum(s.frame_local)) continue;
        const v = doorAt(+s.frame_local);
        if (Math.abs(v.open_deg - (+s.open_deg || 0)) > 2 || (s.latched !== undefined && !!s.latched !== v.latched)) bad++;
      }
      if (bad) console.warn(`[actors] ${bad} mốc door_states lệch với trạng thái suy từ sự kiện (dùng sự kiện làm nguồn sự thật)`);
    }
  }
  const hasDoorApi = typeof world.setDoor === 'function' && typeof world.doorLatchWorld === 'function' &&
    typeof world.doorPushWorld === 'function';
  function doorPoint(kind, ds) {
    if (kind === 'latch') {
      world.setDoor(ds.open_deg, ds.latched, 0);
      const p0 = fromThree(world.doorLatchWorld());
      if (ds.lift > 0) {
        world.setDoor(ds.open_deg, ds.latched, ds.lift);
        const p1 = fromThree(world.doorLatchWorld());
        if (dist3(p0, p1) > 0.001) return p1; // world đã tự nâng then
      }
      return [p0[0], p0[1], p0[2] + LATCH_LIFT * ds.lift];
    }
    world.setDoor(ds.open_deg, ds.latched, ds.lift);
    return fromThree(world.doorPushWorld());
  }

  // ---- đèn: chủ sở hữu theo attachments ----
  const lampId = Object.keys(start).find((k) => /^LAMP/i.test(k)) || 'LAMP_01';
  const lampStart = start[lampId] || {};
  const lampLit = lampStart.lit === undefined ? true : !!lampStart.lit;
  const lampGrip = world.lampApi && world.lampApi.grip ? fromThree(world.lampApi.grip) : [0, 0, 0.27];
  const lampAtt = attachments.filter((x) => x && x.prop === lampId && x.owner).map((x) => ({
    owner: String(x.owner), from: Number(x.from_frame_local) || 0,
    to: x.to_frame_local == null ? Infinity : Number(x.to_frame_local),
  })).sort((p, q) => p.from - q.from);
  function lampOwnerRaw(t) {
    let own = lampStart.attached_to ? String(lampStart.attached_to) : null;
    for (const x of lampAtt) { if (x.from <= t) own = x.owner; else break; }
    return own;
  }
  const lampOverrides = []; // pha với tay của 'pick': đèn còn nằm ở anchor
  function lampOwner(t) {
    for (const o of lampOverrides) if (o.a <= t && t < o.b) return o.owner;
    return lampOwnerRaw(t);
  }
  for (const own of [lampStart.attached_to, ...lampAtt.map((x) => x.owner)]) if (own && !parseHandOwner(own)) safeAnchor(String(own));

  // ---- đạo cụ phim chung (perf.film_props có kind, dựng bằng world/props.js) ----
  // Chủ sở hữu theo attachments giống đèn; trạng thái (quạt xoè, nến tắt) theo perf.prop_states.
  const gprops = [];
  {
    const defs = (Array.isArray(perf.film_props) ? perf.film_props : []).filter((p) => p && p.kind && p.id !== lampId);
    if (defs.length) {
      const { buildFilmProp } = await import('../world/props.js');
      const pstates = Array.isArray(perf.prop_states) ? perf.prop_states : [];
      for (const d of defs) {
        let P;
        try { P = buildFilmProp(d); } catch (err) { console.warn(`[actors] đạo cụ ${d.id}: ${err.message}`); continue; }
        const st = start[d.id] || {};
        const s0 = { ...(d.state || {}), ...(st.state || {}) };
        if (P.setState) P.setState(s0);
        world.scene.add(P.group);
        if (world.objects && !world.objects.has(d.id)) world.objects.set(d.id, P.group);
        const att = attachments.filter((x) => x && x.prop === d.id && x.owner).map((x) => ({
          owner: String(x.owner), from: Number(x.from_frame_local) || 0,
          to: x.to_frame_local == null ? Infinity : Number(x.to_frame_local),
        })).sort((p, q) => p.from - q.from);
        const owner0 = st.attached_to ? String(st.attached_to) : (d.default_location ? String(d.default_location) : null);
        const pos0 = Array.isArray(st.pos) ? st.pos : (Array.isArray(d.pos) ? d.pos : null);
        const states = pstates.filter((x) => x && x.prop === d.id && Array.isArray(x.frames_local))
          .map((x) => ({ a: +x.frames_local[0], b: +x.frames_local[1], to: x.state || {} })).sort((p, q) => p.a - q.a);
        const g = { id: d.id, P, att, owner0, pos0, s0, states, overrides: [], heading: isNum(st.heading) ? +st.heading : (isNum(d.heading) ? +d.heading : 0) };
        gprops.push(g);
        for (const own of [owner0, ...att.map((x) => x.owner)]) if (own && !parseHandOwner(own)) safeAnchor(own);
      }
    }
  }
  const gpropById = new Map(gprops.map((g) => [g.id, g]));
  function gOwnerRaw(g, t) { let own = g.owner0; for (const x of g.att) { if (x.from <= t) own = x.owner; else break; } return own; }
  function gOwner(g, t) { for (const o of g.overrides) if (o.a <= t && t < o.b) return o.owner; return gOwnerRaw(g, t); }
  const gGrip = (g) => fromThree(g.P.grip);
  function gStateAt(g, t) {
    let cur = { ...g.s0 };
    for (const k of g.states) {
      if (t < k.a) break;
      const u = t >= k.b ? 1 : smoother((t - k.a) / Math.max(1, k.b - k.a));
      const nx = { ...cur };
      for (const [key, v] of Object.entries(k.to)) nx[key] = (typeof v === 'number' && typeof cur[key] === 'number') ? lerp(cur[key], v, u) : (u >= 0.5 ? v : cur[key]);
      cur = nx;
    }
    return cur;
  }

  // ---- tay đang cầm đồ (mọi đạo cụ) ----
  const holdIv = new Map();
  for (const A of actors) {
    const H = {};
    for (const hand of ['L', 'R']) {
      const key = hand === 'L' ? 'left_hand' : 'right_hand';
      const list = attachments.filter((x) => x && String(x.owner) === `${A.id}.${key}`).map((x) => ({
        from: Number(x.from_frame_local) || 0, to: x.to_frame_local == null ? Infinity : Number(x.to_frame_local),
      }));
      const st = start[A.id] || {};
      H[hand] = { list, always: list.length === 0 && !!st[key] };
    }
    holdIv.set(A.id, H);
  }
  function holding(id, hand, t) {
    const H = holdIv.get(id);
    if (!H) return false;
    const h = H[hand];
    if (h.always) return true;
    for (const x of h.list) if (x.from <= t && t < x.to) return true;
    return false;
  }
  const heldHand = (id, t) => (holding(id, 'R', t) ? 'R' : holding(id, 'L', t) ? 'L' : null);

  // ---- dấu chân & khung chậu ----
  function footprint(A, cx, cy, h, foot, arc) {
    const s = foot === 'R' ? 1 : -1;
    const x = cx + s * A.spread * rightX(h), y = cy + s * A.spread * rightY(h);
    return { x, y, z: floorZ(x, y) + A.dims.ankleHeight, h: wrap(h - s * TOE_OUT), arc: arc || 0 };
  }
  const midFeet = (st) => [(st.feet.L.x + st.feet.R.x) / 2, (st.feet.L.y + st.feet.R.y) / 2];
  function standPelvis(A, st) {
    const [cx, cy] = midFeet(st);
    return [cx, cy, floorZ(cx, cy) + A.dims.hipHeight - 0.025];
  }
  function planWalk(A, e, st, a, b) {
    const raw = Array.isArray(e.path) && e.path.length ? e.path : (Array.isArray(e.target_pos) ? [e.target_pos] : null);
    if (!raw) { console.warn(`[actors] walk_to của ${A.id} tại khung ${e._a} thiếu path/target_pos — bỏ qua`); return null; }
    const pts = [];
    for (const q of raw) {
      if (!Array.isArray(q) || q.length < 2 || !isNum(q[0]) || !isNum(q[1])) continue;
      const x = +q[0], y = +q[1], lp = pts[pts.length - 1];
      if (lp && Math.hypot(x - lp[0], y - lp[1]) < 1e-4) continue;
      pts.push([x, y]);
    }
    if (!pts.length) return null;
    const [cx, cy] = midFeet(st);
    if (Math.hypot(pts[0][0] - cx, pts[0][1] - cy) < 0.3) pts[0] = [cx, cy]; else pts.unshift([cx, cy]);
    const path = makePath(pts);
    if (path.L < 0.05) return null;
    const n = Math.max(2, Math.round(path.L / A.stride) + 1);
    const first = holding(A.id, 'R', a) ? 'R' : 'L', other = first === 'R' ? 'L' : 'R';
    const T = (b - a) / n;
    const startFeet = { L: { ...st.feet.L, arc: 0 }, R: { ...st.feet.R, arc: 0 } };
    const last = { L: startFeet.L, R: startFeet.R };
    const steps = { L: [], R: [] }, list = [];
    for (let k = 1; k <= n; k++) {
      const foot = k % 2 === 1 ? first : other;
      const ak = Math.min((k * path.L) / (n - 1), path.L);
      const pp = pathPoint(path, ak);
      const to = footprint(A, pp[0], pp[1], pathHeading(path, ak), foot, ak);
      const step = { foot, t0: a + (k - 1) * T, t1: a + (k - 1 + SWING) * T, from: last[foot], to, lift: 0.08 };
      steps[foot].push(step); list.push(step); last[foot] = to;
    }
    return { type: 'walk', a, b, path, startFeet, steps, list, end: { h: wrap(pathHeading(path, path.L)), feet: { L: last.L, R: last.R }, sit: null } };
  }
  function planTurn(A, e, st, a, b) {
    const [cx, cy] = midFeet(st);
    let ht = null;
    const tp = resolvePoint(e.target_pos, e.target);
    if (tp && Math.hypot(tp[0] - cx, tp[1] - cy) > 0.05) ht = headingOf(tp[0] - cx, tp[1] - cy);
    else if (isNum(e.heading)) ht = +e.heading;
    else if (isNum(e.end_heading)) ht = +e.end_heading;
    if (ht === null) return null;
    const delta = wrap(ht - st.h);
    if (Math.abs(delta) < 3) return null;
    const pairs = Math.max(1, Math.ceil(Math.abs(delta) / 40)), m = 2 * pairs;
    const first = delta > 0 ? 'L' : 'R', other = first === 'R' ? 'L' : 'R'; // quay trái → chân trái bước trước
    const T = (b - a) / m;
    const startFeet = { L: st.feet.L, R: st.feet.R };
    const last = { L: startFeet.L, R: startFeet.R };
    const steps = { L: [], R: [] }, list = [];
    for (let j = 0; j < m; j++) {
      const foot = j % 2 === 0 ? first : other;
      const hj = st.h + (delta * (Math.floor(j / 2) + 1)) / pairs;
      const to = footprint(A, cx, cy, hj, foot, 0);
      const step = { foot, t0: a + j * T, t1: a + (j + SWING) * T, from: last[foot], to, lift: 0.035 };
      steps[foot].push(step); list.push(step); last[foot] = to;
    }
    return { type: 'turn', a, b, center: [cx, cy], startFeet, steps, list, end: { h: wrap(st.h + delta), feet: { L: last.L, R: last.R }, sit: null } };
  }
  function planSit(A, e, st, a, b) {
    if (st.sit) return null;
    const d = A.dims, [cx, cy] = midFeet(st);
    const tp = resolvePoint(e.target_pos, e.target);
    const sp = tp ? [tp[0], tp[1], tp[2] + 0.07]
      : [cx - fwdX(st.h) * d.thigh * 0.9, cy - fwdY(st.h) * d.thigh * 0.9, floorZ(cx, cy) + d.shin + d.ankleHeight + 0.05];
    return { type: 'sit', a, b, sitPelvis: sp, end: { h: st.h, feet: st.feet, sit: sp } };
  }
  function planStand(A, e, st, a, b) {
    if (!st.sit) return null;
    return { type: 'stand', a, b, sitPelvis: st.sit, end: { h: st.h, feet: st.feet, sit: null } };
  }
  function buildGait(A) {
    const d = A.dims;
    let ss = start[A.id];
    if (!ss || !Array.isArray(ss.pos)) {
      console.warn(`[actors] start_state thiếu diễn viên ${A.id} — đặt tại gốc tọa độ`);
      ss = { pos: [0, 0, 0], heading: 0 };
    }
    const px = +ss.pos[0] || 0, py = +ss.pos[1] || 0, h0 = wrap(Number(ss.heading) || 0);
    let st;
    if (ss.sitting) {
      const fx = px + fwdX(h0) * d.thigh * 0.9, fy = py + fwdY(h0) * d.thigh * 0.9;
      st = { h: h0, feet: { L: footprint(A, fx, fy, h0, 'L'), R: footprint(A, fx, fy, h0, 'R') },
        sit: [px, py, floorZ(px, py) + d.shin + d.ankleHeight + 0.05] };
    } else st = { h: h0, feet: { L: footprint(A, px, py, h0, 'L'), R: footprint(A, px, py, h0, 'R') }, sit: null };
    A.stance0 = st;
    const segs = [];
    let cursor = -Infinity;
    for (const e of A.evs) {
      if (!LOWER_ACTS.includes(e.action)) continue;
      const a = Math.max(e._a, cursor), b = e._b;
      if (b - a < 2) { console.warn(`[actors] ${e.action} của ${A.id} tại khung ${e._a} chồng lấn/quá ngắn — bỏ qua`); continue; }
      let seg = null;
      if (e.action === 'walk_to') seg = planWalk(A, e, st, a, b);
      else if (e.action === 'turn_to') seg = planTurn(A, e, st, a, b);
      else if (e.action === 'sit') seg = planSit(A, e, st, a, b);
      else seg = planStand(A, e, st, a, b);
      if (!seg) continue;
      segs.push(seg);
      st = seg.end;
      cursor = b;
    }
    A.segs = segs;
  }
  function legZmax(A, pel, h, f, s) {
    const maxL = A.dims.thigh + A.dims.shin - 0.005;
    const hx = pel[0] + s * A.dims.hipHalfWidth * rightX(h), hy = pel[1] + s * A.dims.hipHalfWidth * rightY(h);
    const h2 = (hx - f.x) ** 2 + (hy - f.y) ** 2;
    return h2 >= maxL * maxL * 0.96 ? f.z + maxL * 0.2 : f.z + Math.sqrt(maxL * maxL - h2);
  }
  function lowerAt(A, t) {
    const d = A.dims;
    let st = A.stance0, seg = null;
    for (const s of A.segs) { if (t < s.a) break; if (t < s.b) { seg = s; break; } st = s.end; }
    let fL, fR, pel, heading, roll = 0, lean = 0, moving = false;
    if (seg && (seg.type === 'walk' || seg.type === 'turn')) {
      moving = true;
      fL = footState(seg.startFeet.L, seg.steps.L, t);
      fR = footState(seg.startFeet.R, seg.steps.R, t);
      heading = circMean2(fL.h, fR.h);
      let s = -1, side = 0; // side: phía chân trụ (+1 phải)
      if (fL.s >= 0) { s = fL.s; side = 1; } else if (fR.s >= 0) { s = fR.s; side = -1; }
      const sw = s >= 0 ? Math.sin(Math.PI * s) : 0;
      const walk = seg.type === 'walk';
      let px, py;
      if (walk) { const p = pathPoint(seg.path, (fL.arc + fR.arc) / 2); px = p[0]; py = p[1]; lean = 3; }
      else { px = seg.center[0]; py = seg.center[1]; }
      const amp = (walk ? 0.018 : 0.008) * side * sw;
      px += amp * rightX(heading); py += amp * rightY(heading);
      pel = [px, py, floorZ(px, py) + d.hipHeight - 0.025 + (walk ? 0.022 : 0.006) * Math.abs(sw)];
      roll = (walk ? 3 : 1.5) * side * sw;
    } else {
      fL = stillFoot(st.feet.L); fR = stillFoot(st.feet.R); heading = st.h;
      if (seg) {
        const u = ease((t - seg.a) / (seg.b - seg.a));
        const w = seg.type === 'sit' ? u : 1 - u;
        pel = v3lerp(standPelvis(A, st), seg.sitPelvis, w);
        lean = 22 * Math.sin(Math.PI * u) + 5 * w;
      } else if (st.sit) { pel = st.sit.slice(); lean = 5; }
      else pel = standPelvis(A, st);
    }
    // giới hạn hông–mắt cá ≤ thigh+shin−0.005: hạ chậu nếu vượt
    pel[2] = Math.min(pel[2], legZmax(A, pel, heading, fL, -1), legZmax(A, pel, heading, fR, 1));
    const legPhase = clamp(((fR.x - fL.x) * fwdX(heading) + (fR.y - fL.y) * fwdY(heading)) / (A.stride * 0.5), -1, 1);
    return { pelvis: pel, heading, roll, lean, fL, fR, legPhase, moving, seg };
  }

  // ---- điểm tay theo thân ----
  function shoulderPos(A, low, hand) {
    const d = A.dims, s = hand === 'R' ? 1 : -1, up = d.shoulderHeight - d.hipHeight, ln = (low.lean || 0) * D2R, h = low.heading;
    return [
      low.pelvis[0] + s * d.shoulderHalfWidth * rightX(h) + fwdX(h) * up * Math.sin(ln),
      low.pelvis[1] + s * d.shoulderHalfWidth * rightY(h) + fwdY(h) * up * Math.sin(ln),
      low.pelvis[2] + up * Math.cos(ln),
    ];
  }
  function restPos(A, low, hand) {
    const sh = shoulderPos(A, low, hand), s = hand === 'R' ? 1 : -1, h = low.heading;
    return [sh[0] + 0.03 * s * rightX(h) + 0.02 * fwdX(h), sh[1] + 0.03 * s * rightY(h) + 0.02 * fwdY(h), sh[2] - A.reach * 0.9];
  }
  // tay xách: cạnh hông, trước 0.12 m, thấp hơn vai 0.55·height (kẹp trong tầm với), lắc 1 cm theo nhịp
  function carryPos(A, low, hand) {
    const d = A.dims, sh = shoulderPos(A, low, hand), s = hand === 'R' ? 1 : -1, h = low.heading;
    const lat = s * (d.hipHalfWidth + 0.06), fw = 0.12 + 0.01 * low.legPhase;
    return [low.pelvis[0] + lat * rightX(h) + fw * fwdX(h), low.pelvis[1] + lat * rightY(h) + fw * fwdY(h),
      sh[2] - Math.min(0.55 * d.height, 0.92 * A.reach)];
  }
  function frontPoint(A, low, hand, hFrac) {
    const d = A.dims, s = hand === 'R' ? 1 : -1, h = low.heading;
    return [low.pelvis[0] + 0.42 * fwdX(h) + 0.12 * s * rightX(h), low.pelvis[1] + 0.42 * fwdY(h) + 0.12 * s * rightY(h),
      low.pelvis[2] + (d.shoulderHeight - d.hipHeight) * hFrac];
  }
  function towardFrom(A, low, hand, T, k) {
    const sh = shoulderPos(A, low, hand), dd = dist3(sh, T);
    const r = Math.min(dd, A.reach * k);
    return dd < 1e-6 ? sh : v3lerp(sh, T, r / dd);
  }

  // ---- nhiệm vụ tay (tính sẵn điểm cửa theo khung) ----
  function buildTasks(A) {
    const tasks = { L: [], R: [] };
    for (const e of A.evs) {
      const a = e._a, b = e._b, act = e.action;
      if (act === 'unlatch' || act === 'latch') {
        if (!hasDoorApi) { console.warn('[actors] world thiếu setDoor/doorLatchWorld — bỏ qua tay ' + act); continue; }
        const hand = normHand(e.hand, 'L');
        const a0 = Math.floor(a), b0 = Math.ceil(b), pts = [];
        for (let f = a0; f < b0; f++) pts.push(doorPoint('latch', doorAt(f)));
        tasks[hand].push({ kind: 'latch', act, a, b, end: b, a0, pts, endPos: pts[pts.length - 1], palm: 'down', reach: true });
      } else if (act === 'push_open' || act === 'close' || act === 'pull_open') {
        if (!hasDoorApi) { console.warn('[actors] world thiếu doorPushWorld — bỏ qua tay ' + act); continue; }
        // kéo cửa (đứng phía cánh mở về): tay nắm then/tay nắm trên mép cánh và đi theo cánh
        const pk = act === 'pull_open' ? 'latch' : 'push';
        const hand = normHand(e.hand, holding(A.id, 'R', a) ? 'L' : 'R');
        const maxR = A.dims.upperArm + A.dims.forearm - 0.03;
        const a0 = Math.floor(a), b0 = Math.ceil(b), pts = [];
        let rel = b;
        for (let f = a0; f < b0; f++) {
          const p = doorPoint(pk, doorAt(f));
          pts.push(p);
          if (f > a0 && dist3(shoulderPos(A, lowerAt(A, f), hand), p) > maxR) { rel = f; break; }
        }
        rel = Math.max(rel, a + 1);
        const appr = Math.max(1, Math.min(10, 0.25 * (rel - a)));
        const ie = clamp(Math.ceil(rel) - 1 - a0, 0, pts.length - 1);
        tasks[hand].push({ kind: 'push', act, a, b, end: rel, a0, pts, endPos: pts[ie], appr, palm: 'forward', reach: true });
      } else if (act === 'place') {
        const gp = gpropById.get(e.prop);
        const isLamp = !gp && (e.prop === lampId || e.target === lampId || (!e.prop && parseHandOwner(lampOwnerRaw(a)) && parseHandOwner(lampOwnerRaw(a)).actor === A.id));
        const hand = normHand(e.hand, heldHand(A.id, a) || 'R');
        let anc = null;
        const ownAfter = isLamp ? lampOwnerRaw(b + 0.01) : gp ? gOwnerRaw(gp, b + 0.01) : null;
        if (ownAfter && !parseHandOwner(ownAfter)) anc = safeAnchor(ownAfter);
        if (!anc) anc = resolvePoint(e.target_pos, e.target);
        const P = anc ? (isLamp ? add3(anc, lampGrip) : gp ? add3(anc, gGrip(gp)) : [anc[0], anc[1], anc[2] + 0.03]) : null;
        tasks[hand].push({ kind: 'place', act, a, b, end: b, A: P, endPos: P, palm: 'down', reach: true });
      } else if (act === 'pick') {
        const gp = gpropById.get(e.prop);
        const isLamp = !gp && (e.prop === lampId || e.target === lampId);
        const hand = normHand(e.hand, heldHand(A.id, b + 0.01) || 'R');
        let anc = null;
        const ownBefore = isLamp ? lampOwnerRaw(a - 0.5) : gp ? gOwnerRaw(gp, a - 0.5) : null;
        const beforeIsAnchor = ownBefore && !parseHandOwner(ownBefore);
        if (beforeIsAnchor) anc = safeAnchor(ownBefore);
        if (!anc) anc = resolvePoint(e.target_pos, e.target);
        const P = anc ? (isLamp ? add3(anc, lampGrip) : gp ? add3(anc, gGrip(gp)) : [anc[0], anc[1], anc[2] + 0.03]) : null;
        tasks[hand].push({ kind: 'pick', act, a, b, end: b, A: P, endPos: null, palm: 'down', reach: true });
        if (isLamp && beforeIsAnchor) lampOverrides.push({ a, b: a + 0.3 * (b - a), owner: ownBefore });
        if (gp && beforeIsAnchor) gp.overrides.push({ a, b: a + 0.3 * (b - a), owner: ownBefore });
      } else if (act === 'give' || act === 'receive') {
        const hand = normHand(e.hand, heldHand(A.id, a) || 'R');
        tasks[hand].push({ kind: 'reach', act, a, b, end: b, T: resolvePoint(e.target_pos, e.target, 1.0), endPos: null, palm: 'in', reach: false });
      } else if (act === 'gesture') {
        const hand = normHand(e.hand, 'R');
        tasks[hand].push({ kind: 'gesture', act, a, b, end: b, T: resolvePoint(e.target_pos, e.target, 1.0), endPos: null, palm: 'in', reach: false });
      }
    }
    tasks.L.sort((p, q) => p.a - q.a);
    tasks.R.sort((p, q) => p.a - q.a);
    A.tasks = tasks;
  }
  const ptAt = (k, t) => k.pts[clamp(Math.floor(t) - k.a0, 0, k.pts.length - 1)];
  function taskTarget(A, k, hand, t, low, hold) {
    const u = clamp01((t - k.a) / Math.max(1e-6, k.b - k.a));
    const base = hold ? carryPos(A, low, hand) : restPos(A, low, hand);
    switch (k.kind) {
      case 'latch': {
        const P = ptAt(k, t);
        return { pos: u < 0.4 ? v3lerp(base, P, ease(u / 0.4)) : P, palm: 'down', reachW: ease(u / 0.3) };
      }
      case 'push': {
        const w = ease((t - k.a) / k.appr);
        return { pos: v3lerp(base, ptAt(k, t), w), palm: 'forward', reachW: w };
      }
      case 'place': {
        const T = k.A || frontPoint(A, low, hand, 0.35);
        return { pos: u < 0.7 ? v3lerp(base, T, ease(u / 0.7)) : T, palm: 'down', reachW: ease(u / 0.3) };
      }
      case 'pick': {
        const T = k.A || frontPoint(A, low, hand, 0.35);
        if (u < 0.3) return { pos: v3lerp(restPos(A, low, hand), T, ease(u / 0.3)), palm: 'down', reachW: ease(u / 0.3) };
        const w = ease((u - 0.3) / 0.7);
        return { pos: v3lerp(T, carryPos(A, low, hand), w), palm: w > 0.5 ? 'in' : 'down', reachW: 1 - w };
      }
      case 'reach': {
        const T = k.T ? towardFrom(A, low, hand, k.T, 0.95) : frontPoint(A, low, hand, 0.6);
        const w = u < 0.4 ? ease(u / 0.4) : u < 0.6 ? 1 : 1 - ease((u - 0.6) / 0.4);
        return { pos: v3lerp(base, T, w), palm: 'in', reachW: 0.5 * w };
      }
      case 'gesture': {
        let G;
        if (k.T) G = towardFrom(A, low, hand, k.T, 0.85);
        else {
          const sh = shoulderPos(A, low, hand), s = hand === 'R' ? 1 : -1, h = low.heading;
          G = [sh[0] + 0.3 * fwdX(h) - 0.05 * s * rightX(h), sh[1] + 0.3 * fwdY(h) - 0.05 * s * rightY(h), sh[2] - 0.22];
        }
        const w = ease(u / 0.3) * ease((1 - u) / 0.3);
        return { pos: v3lerp(base, G, w), palm: 'in', reachW: 0 };
      }
    }
    return null;
  }
  function handAt(A, hand, t, low) {
    let act = null, last = null;
    for (const k of A.tasks[hand]) {
      if (k.a <= t && t < k.end) act = k;
      else if (k.end <= t && (!last || k.end >= last.end)) last = k;
    }
    const hold = holding(A.id, hand, t);
    if (act) return taskTarget(A, act, hand, t, low, hold);
    const base = hold ? carryPos(A, low, hand) : null;
    if (last && last.endPos && t < last.end + BLEND_FR) {
      const w = ease((t - last.end) / BLEND_FR);
      return { pos: v3lerp(last.endPos, base || restPos(A, low, hand), w), palm: hold ? 'in' : last.palm, reachW: last.reach ? 1 - w : 0 };
    }
    return hold ? { pos: base, palm: 'in', reachW: 0 } : null;
  }

  // ---- nhìn, chớp, miệng ----
  function angTo(ex, ey, ez, T, h) {
    const dx = T[0] - ex, dy = T[1] - ey, dz = T[2] - ez;
    return [wrap(headingOf(dx, dy) - h), Math.atan2(dz, Math.hypot(dx, dy)) * R2D];
  }
  function lookAngles(A, t, low, lows, reachPos, reachW) {
    const d = A.dims, h = low.heading;
    const ex = low.pelvis[0], ey = low.pelvis[1], ez = low.pelvis[2] + d.eyeHeight - d.hipHeight;
    // mặc định: nhìn theo hướng đi xa 3 m, hơi cúi (pitch dương = ngẩng)
    let [yaw, pitch] = angTo(ex, ey, ez, [ex + 3 * fwdX(h), ey + 3 * fwdY(h), ez - 0.3], h);
    if (reachPos && reachW > 0) {
      const [y2, p2] = angTo(ex, ey, ez, reachPos, h);
      yaw = lerp(yaw, y2, reachW); pitch = lerp(pitch, p2, reachW);
    }
    for (const L of A.looks) {
      if (t < L.a || t >= L.b) continue;
      let T = L.T;
      if (L.actor && lows.has(L.actor)) {
        const o = lows.get(L.actor), od = actorById.get(L.actor).dims;
        T = [o.pelvis[0], o.pelvis[1], o.pelvis[2] + od.eyeHeight - od.hipHeight];
      }
      if (!T) continue;
      const w = ease(Math.min((t - L.a) / 8, (L.b - t) / 8, 1));
      const [y2, p2] = angTo(ex, ey, ez, T, h);
      yaw = lerp(yaw, y2, w); pitch = lerp(pitch, p2, w);
    }
    return [yaw, pitch];
  }
  function blinkVal(A, fi) {
    const B = A.blinks;
    let lo = 0, hi = B.length - 1, k = -1;
    while (lo <= hi) { const mid = (lo + hi) >> 1; if (B[mid] <= fi) { k = mid; lo = mid + 1; } else hi = mid - 1; }
    let v = 0;
    for (let j = k; j >= 0 && fi - B[j] < 5; j--) {
      const dd = fi - B[j]; // đóng 2 khung, mở 3 khung
      v = Math.max(v, dd < 2 ? (dd + 1) / 2 : 1 - (dd - 1) / 4);
    }
    return v;
  }
  let lipsync = null;
  if (shot.lipsync) {
    try { lipsync = await loadJSON(shot.lipsync, 'lipsync'); }
    catch (err) { console.warn(`[actors] ${err.message} — dùng miệng giả lập`); }
  }
  function lipsyncFor(id, speaks) {
    if (!lipsync) return null;
    if (Array.isArray(lipsync)) return speaks ? lipsync : null;
    const v = lipsync[id] || (lipsync.actors && lipsync.actors[id]) || (speaks ? (lipsync.cues || lipsync.visemes || lipsync.frames) : null);
    return Array.isArray(v) ? v : null;
  }
  // thời gian lipsync tính theo giây cục bộ của lần diễn (lf / fps)
  function fillLipsync(list, O, W) {
    const cues = list.filter((c) => c && typeof c === 'object');
    if (!cues.length) return false;
    if (cues[0].start_s !== undefined) {
      for (const c of cues) {
        const f0 = Math.max(0, Math.floor(+c.start_s * fps)), f1 = Math.min(dur, Math.ceil(+c.end_s * fps));
        const [o, w] = visemeShape(c.viseme);
        for (let f = f0; f < f1; f++) { O[f] = o; W[f] = w; }
      }
      smooth3(O); smooth3(W);
      return true;
    }
    const keys = cues.filter((c) => isNum(c.t)).sort((p, q) => p.t - q.t);
    if (!keys.length) return false;
    let j = 0;
    for (let f = 0; f < dur; f++) {
      const ts = f / fps;
      while (j < keys.length - 1 && keys[j + 1].t <= ts) j++;
      const k0 = keys[j], k1 = keys[j + 1];
      let o = 0;
      if (ts >= k0.t && k1) o = lerp(+k0.open || 0, +k1.open || 0, (ts - k0.t) / Math.max(1e-6, k1.t - k0.t));
      else if (Math.abs(ts - k0.t) < 0.5 / fps) o = +k0.open || 0;
      O[f] = clamp01(o); W[f] = 0.3 * O[f];
    }
    return true;
  }

  // ---- tính sẵn mọi kế hoạch ----
  for (const A of actors) buildGait(A);
  for (const A of actors) buildTasks(A);
  for (const A of actors) {
    A.looks = A.evs.filter((e) => e.action === 'look_at').map((e) => ({
      a: e._a, b: e._b, T: resolvePoint(e.target_pos, e.target, 1.2),
      actor: typeof e.target === 'string' && actorById.has(e.target) && e.target !== A.id ? e.target : null,
    }));
    const r = rng(A.id + ':blink'), bl = [];
    let s = Math.round((0.3 + r() * 2.0) * fps);
    while (s < dur) { bl.push(s); s += Math.max(1, Math.round((2.2 + r() * 2.8) * fps)); }
    for (const e of A.evs) if (e.action === 'blink') bl.push(Math.floor(e._a));
    bl.sort((p, q) => p - q);
    A.blinks = bl.filter((v, i) => i === 0 || v !== bl[i - 1]);
    A.mouthO = new Float32Array(dur); A.mouthW = new Float32Array(dur);
    const says = A.evs.filter((e) => e.action === 'say');
    const ls = lipsyncFor(A.id, says.length > 0);
    if (!(ls && fillLipsync(ls, A.mouthO, A.mouthW))) {
      const period = fps / 4.5;
      let base = 0;
      for (const e of says) {
        const nSyl = Math.ceil((e._b - e._a) / period);
        const amps = [], wides = [];
        for (let i = 0; i < nSyl; i++) { const rr = rng(A.id + ':say:' + (base + i)); amps.push(0.15 + 0.4 * rr()); wides.push(0.1 + 0.35 * rr()); }
        for (let f = Math.max(0, Math.ceil(e._a)); f < Math.min(dur, Math.ceil(e._b)); f++) {
          const x = (f - e._a) / period, i = Math.min(nSyl - 1, Math.floor(x));
          const o = amps[i] * Math.sin(Math.PI * (x - i));
          if (o > A.mouthO[f]) { A.mouthO[f] = o; A.mouthW[f] = wides[i] * (o / amps[i]); }
        }
        base += nSyl;
      }
    }
  }
  lampOverrides.sort((p, q) => p.a - q.a);
  if (hasDoorApi) { const d0 = doorAt(clamp(P0, 0, dur - 1)); world.setDoor(d0.open_deg, d0.latched, d0.lift); }

  const plan = {
    fps, duration_frames: dur, frame_offset: P0 - F0,
    door: doorEvs.map((e) => ({ action: e.action, actor: e.actor, frames: [e._a, e._b], before: { ...e._before }, after: { ...e._after } })),
    lamp: { id: lampId, start_owner: lampStart.attached_to || null, attachments: lampAtt, overrides: lampOverrides },
    props: gprops.map((g) => ({ id: g.id, kind: g.P.kind, start_owner: g.owner0, attachments: g.att, overrides: g.overrides, states: g.states })),
    actors: {},
  };
  for (const A of actors) {
    const footsteps = [];
    for (const s of A.segs) if (s.list) for (const st of s.list) {
      footsteps.push({ foot: st.foot, segment: s.type, swing: [st.t0, st.t1], pos: [st.to.x, st.to.y, st.to.z], heading: st.to.h, arc: st.to.arc });
    }
    plan.actors[A.id] = {
      stride: A.stride, start: A.stance0,
      segments: A.segs.map((s) => ({ type: s.type, frames: [s.a, s.b], steps: s.list ? s.list.length : 0, length: s.path ? s.path.L : 0 })),
      footsteps, blinks: A.blinks.slice(),
      handTasks: ['L', 'R'].flatMap((h) => A.tasks[h].map((k) => ({ hand: h, kind: k.kind, action: k.act, frames: [k.a, k.end] }))),
    };
  }

  // ---- biểu cảm (emote): đường bao vào/ra 8 khung, nhiều biểu cảm chồng thì trộn ----
  function faceAt(A, t) {
    const blend = {};
    let best = null, bw = 0;
    for (const e of A.evs) {
      if (e.action !== 'emote' || t < e._a || t >= e._b + 8) continue;
      const env = Math.min(smoother((t - e._a) / 8), 1 - smoother((t - e._b) / 8));
      const w = clamp01(env) * (isNum(e.amount) ? +e.amount : 1);
      if (w <= 0) continue;
      blend[e.expr] = Math.max(blend[e.expr] || 0, w);
      if (w > bw) { bw = w; best = e.expr; }
    }
    return best ? { expr: best, amount: bw, blend } : undefined;
  }

  // ---- giải từng khung ----
  const cache = new Map();
  function solve(state, frame) {
    if (!state || typeof state !== 'object') throw new Error('solve: state không hợp lệ');
    const f = Number(frame);
    if (!Number.isFinite(f)) throw new Error(`solve: số khung không hợp lệ (${frame})`);
    const lf = clamp(f - F0 + P0, 0, dur - 1);
    const fi = Math.floor(lf);

    const door = doorAt(lf);
    state.door = door;
    if (hasDoorApi) world.setDoor(door.open_deg, door.latched, door.lift);

    const own = lampOwner(lf), ho = parseHandOwner(own);
    let lampPos = null;
    if (own && !ho) { const ap = anchorCache.has(own) ? anchorCache.get(own) : safeAnchor(own); lampPos = ap ? toThree(ap) : null; }
    state.lamp = { lit: lampLit, at: own, pos: lampPos };
    const gHands = [];
    state.props = {};
    for (const g of gprops) {
      const gown = gOwner(g, lf), gho = parseHandOwner(gown);
      let gpos = null;
      if (gown && !gho) { const ap = anchorCache.has(gown) ? anchorCache.get(gown) : safeAnchor(gown); gpos = ap ? toThree(ap) : null; }
      else if (!gown && g.pos0) { const x = +g.pos0[0], y = +g.pos0[1]; gpos = toThree([x, y, isNum(g.pos0[2]) ? +g.pos0[2] : floorZ(x, y)]); }
      const gst = gStateAt(g, lf);
      state.props[g.id] = { at: gown, pos: gpos, state: gst };
      if (gho && actorById.has(gho.actor)) gHands.push({ id: g.id, ...gho });
    }

    const lows = new Map();
    for (const A of actors) lows.set(A.id, lowerAt(A, lf));
    const dbgActors = {}, poses = {}, targets = {};
    const breath = 0.5 + 0.5 * Math.sin((2 * Math.PI * lf) / (24 * 3.6));
    for (const A of actors) {
      const low = lows.get(A.id), fL = low.fL, fR = low.fR;
      const hL = handAt(A, 'L', lf, low), hR = handAt(A, 'R', lf, low);
      let rw = 0, rpos = null, rside = 0;
      if (hL && hL.reachW > rw) { rw = hL.reachW; rpos = hL.pos; rside = -1; }
      if (hR && hR.reachW > rw) { rw = hR.reachW; rpos = hR.pos; rside = 1; }
      const [yaw, pitch] = lookAngles(A, lf, low, lows, rpos, rw);
      // nhìn ra sau quá 60°: vặn thân trên (ngực + cột sống) gánh bớt, cổ không vặn quá giới hạn người thật
      const lookTw = Math.sign(yaw) * clamp((Math.abs(yaw) - 60) * 0.55, 0, 35);
      const headYaw = clamp((yaw - lookTw) * 0.8, -70, 70), eyeYaw = clamp(yaw - lookTw - headYaw, -30, 30);
      const headPitch = clamp(pitch * 0.75, -40, 35), eyePitch = clamp(pitch - headPitch, -20, 20);
      const walkK = low.moving && low.seg && low.seg.type === 'walk' ? 1 : 0.3;
      const pose = {
        pelvis: { pos: low.pelvis, heading: low.heading, roll: low.roll, pitch: 0 },
        spine: { lean: low.lean + 8 * rw, twist: 6 * rside * rw + lookTw, side: 2 * rside * rw },
        feet: { L: { pos: [fL.x, fL.y, fL.z], heading: fL.h, pitch: fL.pitch }, R: { pos: [fR.x, fR.y, fR.z], heading: fR.h, pitch: fR.pitch } },
        hands: { L: hL ? { pos: hL.pos, palm: hL.palm } : null, R: hR ? { pos: hR.pos, palm: hR.palm } : null },
        armSwing: { L: hL ? 0 : 14 * low.legPhase * walkK, R: hR ? 0 : -14 * low.legPhase * walkK },
        head: { yaw: headYaw, pitch: headPitch },
        eyes: { blink: blinkVal(A, fi), yaw: eyeYaw, pitch: eyePitch },
        mouth: { open: A.mouthO[fi] || 0, wide: A.mouthW[fi] || 0 },
        face: faceAt(A, lf),
        breath,
        pole: A.hasPole ? { swing: low.legPhase * walkK } : undefined,
      };
      poses[A.id] = pose;
      targets[A.id] = { L: hL ? hL.pos : null, R: hR ? hR.pos : null };
      let action = '';
      for (const e of A.evs) { if (e._a > lf) break; if (lf < e._b) action += (action ? ',' : '') + e.action; }
      dbgActors[A.id] = {
        pos: low.pelvis.slice(), heading: low.heading,
        stance: { L: fL.s < 0, R: fR.s < 0 }, feet: { L: pose.feet.L.pos, R: pose.feet.R.pos },
        handTarget: { L: targets[A.id].L, R: targets[A.id].R }, action: action || 'idle',
        // contact: tay đang chạm vật (then, cửa, bàn) hoặc đang xách đèn → QA đo sai số ≤ 1 cm
        contact: { L: !!hL && (hL.reachW >= 0.999 || (ho && ho.actor === A.id && ho.hand === 'L') || gHands.some((q) => q.actor === A.id && q.hand === 'L')), R: !!hR && (hR.reachW >= 0.999 || (ho && ho.actor === A.id && ho.hand === 'R') || gHands.some((q) => q.actor === A.id && q.hand === 'R')) },
      };
    }
    state.actorsDebug = { lf, actors: dbgActors, door: state.door, lamp_owner: own, props: state.props };
    cache.set(lf, { poses, targets, lampHand: ho && actorById.has(ho.actor) ? ho : null, gHands });
    while (cache.size > 6) cache.delete(cache.keys().next().value);
    return state;
  }

  function apply(state) {
    const dbg = state && state.actorsDebug;
    if (!dbg || !Number.isFinite(dbg.lf)) throw new Error('apply: chưa gọi solve(state, frame) cho khung này');
    const entry = cache.get(dbg.lf);
    if (!entry) throw new Error(`apply: không có tư thế đã giải cho khung cục bộ ${dbg.lf}`);
    const errOf = (g, tg) => (g && tg ? Math.round(dist3(g, tg) * 10000) / 100 : null);
    applyWorldEvents(dbg.lf, dbg);
    const grips = new Map();
    for (const [id, body] of bodies) {
      const pose = entry.poses[id];
      if (!pose) continue;
      const Av = actorById.get(id);
      body.root.visible = Av ? visibleAt(Av, dbg.lf) : true;
      if (dbg.actors[id]) dbg.actors[id].visible = body.root.visible;
      body.setPose(pose);
      let m = null;
      try { m = typeof body.measure === 'function' ? body.measure() : null; }
      catch (err) { console.warn(`[actors] measure() của ${id} lỗi: ${err.message}`); }
      if (m) grips.set(id, m);
      const tg = entry.targets[id] || { L: null, R: null };
      if (dbg.actors[id]) {
        dbg.actors[id].fk = {
          gripL: m ? m.gripL : null, gripR: m ? m.gripR : null, footL: m ? m.footL : null, footR: m ? m.footR : null,
          errL_cm: errOf(m && m.gripL, tg.L), errR_cm: errOf(m && m.gripR, tg.R),
        };
      }
      // đèn trong tay: đặt theo grip thực tế, luôn thẳng đứng
      if (entry.lampHand && entry.lampHand.actor === id && world.lamp && m) {
        const g = entry.lampHand.hand === 'L' ? m.gripL : m.gripR;
        if (g) {
          world.lamp.position.copy(toThree(g));
          if (world.lampApi && world.lampApi.grip) world.lamp.position.sub(world.lampApi.grip);
          world.lamp.rotation.set(0, 0, 0);
          if (state.lamp) state.lamp.pos = world.lamp.position.clone();
        }
      }
    }
    if (!entry.lampHand && world.lamp && state.lamp && state.lamp.pos instanceof THREE.Vector3) {
      world.lamp.position.copy(state.lamp.pos);
      world.lamp.rotation.set(0, 0, 0);
    }
    // đạo cụ chung: trong tay → theo grip đo được + hướng thân; trên anchor → đặt đáy lên anchor
    for (const g of gprops) {
      const ps = state.props && state.props[g.id];
      if (!ps) continue;
      if (g.P.setState) g.P.setState(ps.state);
      const hh = (entry.gHands || []).find((q) => q.id === g.id);
      const grp = g.P.group;
      if (hh) {
        const gm = grips.get(hh.actor);
        const gw = gm ? (hh.hand === 'L' ? gm.gripL : gm.gripR) : null;
        const pose = entry.poses[hh.actor];
        const hr = g.P.holdRot || { x: 0, y: 0, z: 0 };
        grp.rotation.set(hr.x || 0, (pose ? pose.pelvis.heading * D2R : 0) + (hr.y || 0), hr.z || 0);
        if (gw) {
          const off = g.P.grip.clone().applyEuler(grp.rotation);
          grp.position.copy(toThree(gw)).sub(off);
        }
        const Av = actorById.get(hh.actor);
        grp.visible = Av ? visibleAt(Av, dbg.lf) : true;
        ps.pos = grp.position.clone();
      } else if (ps.pos instanceof THREE.Vector3) {
        grp.position.copy(ps.pos);
        grp.rotation.set(0, g.heading * D2R, 0);
        grp.visible = true;
      }
    }
    return state;
  }

  // HQ bake: tư thế đã giải (mặt, mắt, miệng) của khung cục bộ lf
  const posesAt = (lf) => (cache.get(lf) || {}).poses || null;
  return { bodies, solve, apply, plan, posesAt };
}
