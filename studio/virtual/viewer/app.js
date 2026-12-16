// Trình xem phim trường 3D STUDIO-01 — three.js r170, ES module, không bundler
const SET_URL = '../../../sets/STUDIO-01/set.json';
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const coarse = matchMedia('(pointer: coarse)').matches;
const quality = params.get('q') === 'low' ? 'low' : params.get('q') === 'high' ? 'high' : (coarse ? 'low' : 'high');
const DEG = Math.PI / 180;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const r2 = (n) => Math.round(n * 100) / 100;
const smooth = (k) => k * k * (3 - 2 * k);
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));

let THREE, W, world, renderer, camera, set;
let O, EX, EY, EZ, turnSign = 1, doorPt = null, bounds = null;
let EYE = 1.6, RAD = 0.3, STEP = 0.3;

// Trạng thái người xem (tọa độ DỮ LIỆU, Z hướng lên). Đi bộ: z = chân; Khảo sát: z = mắt
const S = {
  mode: 'walk', tab: 'walk', light: 'night_oil_lamp', noclip: false,
  x: 0, y: 0, z: 0, heading: 0, pitch: 0,
  stuckT: 0, fps: 0, frame: 0, nearest: '-', drawErr: false,
  door: { open_deg: 0, latched: true, lift: 0 }, doorAnim: null,
};

// ---------- Tiện ích giao diện ----------
let toastTimer = 0;
function toast(msg, sec = 2.5) {
  const t = $('toast');
  t.textContent = msg;
  t.style.display = 'block';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.style.display = 'none'; }, sec * 1000);
}

function showError(html) {
  $('loading').style.display = 'none';
  $('errMsg').innerHTML = '<h2>Không mở được phim trường</h2><p>' + html + '</p>' +
    '<p>Gợi ý: mở trang qua máy chủ web cục bộ (ví dụ chạy <code>python3 -m http.server</code> ở thư mục gốc dự án rồi vào <code>/studio/virtual/viewer/</code>), không mở trực tiếp bằng file://.</p>' +
    '<p>Nếu chỉ cần xem nhanh, hãy xem video xem trước (preview) trong thư mục <code>runs/</code>.</p>';
  $('err').style.display = 'flex';
}

// ---------- Đổi hệ trục: three (Y-up) và dữ liệu (Z-up) ----------
function initAxes() {
  O = W.toThree([0, 0, 0]);
  EX = W.toThree([1, 0, 0]).sub(O);
  EY = W.toThree([0, 1, 0]).sub(O);
  EZ = W.toThree([0, 0, 1]).sub(O);
}
const dirToData = (v) => [v.dot(EX), v.dot(EY), v.dot(EZ)];
const toData = (v) => dirToData(v.clone().sub(O));

// Hướng nhìn ngang (dữ liệu) ứng với heading, theo đúng quy ước headingToRotY của build.js
function fwdData(h) {
  const v = new THREE.Vector3(0, 0, -1).applyEuler(new THREE.Euler(0, W.headingToRotY(h), 0, 'YXZ'));
  const d = dirToData(v);
  const L = Math.hypot(d[0], d[1]) || 1;
  return [d[0] / L, d[1] / L];
}

const fh = (x, y) => { const h = world.floorHeight(x, y); return Number.isFinite(h) ? h : 0; };
const findObj = (id) => (Array.isArray(set.objects) ? set.objects.find((o) => o.id === id) : set.objects?.[id]);
const findLoc = (id) => (set.locations || []).find((l) => l.id === id);

function parseBounds(b) {
  if (!b) return null;
  if (Array.isArray(b) && b.length >= 4) return { x0: b[0], y0: b[1], x1: b[2], y1: b[3] };
  if (b.min && b.max) return { x0: b.min[0], y0: b.min[1], x1: b.max[0], y1: b.max[1] };
  if (Array.isArray(b.x) && Array.isArray(b.y)) return { x0: b.x[0], x1: b.x[1], y0: b.y[0], y1: b.y[1] };
  if ('xmin' in b) return { x0: b.xmin, x1: b.xmax, y0: b.ymin, y1: b.ymax };
  return null;
}

// ---------- Va chạm: hình tròn người xem với collider (box xoay / circle) ----------
// Trả về [dx, dy, độ sâu] để đẩy ra, hoặc null nếu không chồng lấn. rot của box tính bằng độ.
function pushOut(px, py, R, c) {
  const dx = px - c.cx, dy = py - c.cy;
  if (c.kind === 'circle') {
    const d = Math.hypot(dx, dy), pen = c.r + R - d;
    if (pen <= 0) return null;
    if (d < 1e-6) return [pen, 0, pen];
    return [(dx / d) * pen, (dy / d) * pen, pen];
  }
  if (Math.abs(dx) > c.hw + c.hh + R || Math.abs(dy) > c.hw + c.hh + R) return null;
  const a = c.rot || 0, ca = Math.cos(a), sa = Math.sin(a); // rot là radian theo hợp đồng collider
  const lx = dx * ca + dy * sa, ly = -dx * sa + dy * ca; // vào hệ trục của hộp
  const ox = lx - clamp(lx, -c.hw, c.hw), oy = ly - clamp(ly, -c.hh, c.hh);
  const d = Math.hypot(ox, oy);
  let mx, my, pen;
  if (d > 1e-6) {
    pen = R - d;
    if (pen <= 0) return null;
    mx = (ox / d) * pen; my = (oy / d) * pen;
  } else { // tâm nằm trong hộp: đẩy theo trục lấn ít nhất
    const penX = c.hw - Math.abs(lx), penY = c.hh - Math.abs(ly);
    if (penX < penY) { pen = penX + R; mx = Math.sign(lx || 1) * pen; my = 0; }
    else { pen = penY + R; mx = 0; my = Math.sign(ly || 1) * pen; }
  }
  return [mx * ca - my * sa, mx * sa + my * ca, pen];
}

function overlapAt(x, y) {
  let m = 0;
  for (const c of world.colliders) { const p = pushOut(x, y, RAD, c); if (p && p[2] > m) m = p[2]; }
  return m;
}

// Giải lặp 4 lần, rồi chặn trong set.bounds
function solve(px, py) {
  let hitDoor = false;
  for (let it = 0; it < 4; it++) {
    let moved = false;
    for (const c of world.colliders) {
      const p = pushOut(px, py, RAD, c);
      if (!p) continue;
      px += p[0]; py += p[1]; moved = true;
      if (c.id === 'DOOR_01') hitDoor = true;
    }
    if (bounds) {
      px = clamp(px, bounds.x0 + RAD, bounds.x1 - RAD);
      py = clamp(py, bounds.y0 + RAD, bounds.y1 - RAD);
    }
    if (!moved) break;
  }
  return { x: px, y: py, rest: overlapAt(px, py), hitDoor };
}

// ---------- Di chuyển ----------
let lastDoorMsg = 0;
function walkStep(dt, mx, my, run) {
  const f = fwdData(S.heading);
  let vx = f[0] * my + f[1] * mx, vy = f[1] * my - f[0] * mx; // phải = (fy, -fx)
  const L = Math.hypot(vx, vy);
  if (L > 1) { vx /= L; vy /= L; }
  const sp = run ? 3 : 1.4;
  const dist = Math.min(L, 1) * sp * dt;
  const n = Math.max(1, Math.ceil(dist / 0.1)); // bước con ≤ 0.1 m
  const sx = (vx * sp * dt) / n, sy = (vy * sp * dt) / n;
  let rest = 0, hitDoor = false;
  for (let i = 0; i < n; i++) {
    const h0 = fh(S.x, S.y);
    let nx = S.x + sx, ny = S.y + sy;
    if (fh(nx, ny) - h0 > STEP) { // quá cao: thử trượt theo một trục
      if (fh(nx, S.y) - h0 <= STEP) ny = S.y;
      else if (fh(S.x, ny) - h0 <= STEP) nx = S.x;
      else { nx = S.x; ny = S.y; }
    }
    const r = solve(nx, ny);
    if (fh(r.x, r.y) - h0 <= STEP) { S.x = r.x; S.y = r.y; rest = r.rest; }
    else rest = overlapAt(S.x, S.y);
    hitDoor = hitDoor || r.hitDoor;
  }
  S.z += (fh(S.x, S.y) - S.z) * Math.min(1, dt * 12); // làm mượt khi lên/xuống bậc
  // Kẹt quá 1.5 s thì về điểm an toàn gần nhất
  if (rest > 0.02) { S.stuckT += dt; if (S.stuckT > 1.5) goSafe(true); } else S.stuckT = 0;
  if (hitDoor && L > 0.1 && S.door.open_deg < 1 && performance.now() - lastDoorMsg > 3000) {
    lastDoorMsg = performance.now();
    toast(S.door.latched ? 'Cửa còn cài then — nhấn E để nhấc then' : 'Cửa đang khép — nhấn E để mở');
  }
}

function surveyStep(dt, mx, my, mz, run) {
  const f = fwdData(S.heading), sp = run ? 8 : 3;
  let vx = f[0] * my + f[1] * mx, vy = f[1] * my - f[0] * mx;
  const L = Math.hypot(vx, vy);
  if (L > 1) { vx /= L; vy /= L; }
  S.x += vx * sp * dt; S.y += vy * sp * dt; S.z += mz * sp * dt;
  if (!S.noclip) S.z = Math.max(S.z, 0.2, fh(S.x, S.y) + 0.2); // không chui xuống đất
  S.stuckT = 0;
}

function placeAt(pos, heading) {
  S.x = pos[0]; S.y = pos[1];
  S.z = S.mode === 'walk' ? fh(S.x, S.y) : (pos[2] > 0.3 ? pos[2] : fh(S.x, S.y) + EYE);
  if (heading != null) S.heading = ((heading % 360) + 360) % 360;
  S.pitch = 0; S.stuckT = 0;
}

function teleport(id) {
  const l = findLoc(id);
  if (l?.view?.pos) { placeAt(l.view.pos, l.view.heading); toast('Tới: ' + (l.label || l.id), 1.5); return true; }
  const sp = (set.walk?.safe_points || []).find((p) => p.id === id);
  if (sp) { placeAt(sp.pos, sp.heading); return true; }
  toast('Không tìm thấy địa điểm ' + id);
  return false;
}

function goSafe(stuck) {
  const wk = set.walk || {};
  const pts = [...(wk.safe_points || [])];
  if (wk.spawn?.pos) pts.push({ id: 'spawn', ...wk.spawn });
  if (!pts.length) { toast('Không có điểm an toàn trong set.json'); return; }
  let best = pts[0], bd = Infinity;
  for (const p of pts) {
    const d = Math.hypot(p.pos[0] - S.x, p.pos[1] - S.y);
    if (d < bd) { bd = d; best = p; }
  }
  placeAt(best.pos, best.heading);
  toast(stuck ? 'Bị kẹt quá 1,5 giây — đã đưa về điểm an toàn ' + best.id : 'Về điểm an toàn: ' + best.id, stuck ? 4 : 2);
}

function setMode(m) {
  m = m === 'survey' ? 'survey' : 'walk';
  if (m === S.mode) return;
  if (m === 'survey') S.z += EYE;
  else { const r = solve(S.x, S.y); S.x = r.x; S.y = r.y; S.z = fh(S.x, S.y); S.stuckT = 0; }
  S.mode = m; S.tab = m;
  refreshUI();
}

// ---------- Cửa DOOR_01 ----------
function findDoorPoint(door) {
  const t = door?.threshold ?? door?.anchors?.threshold;
  if (Array.isArray(t)) return t;
  if (Array.isArray(t?.pos)) return t.pos;
  for (const ref of [t, 'DOOR_01.threshold', 'DOOR_01:threshold']) {
    if (typeof ref !== 'string') continue;
    try { const v = world.anchor(ref); if (v?.isVector3) return toData(v); } catch (e) { /* thử cách khác */ }
  }
  try { const v = world.doorLatchWorld(); if (v?.isVector3) return toData(v); } catch (e) { /* bỏ qua */ }
  return Array.isArray(door?.pos) ? door.pos : null;
}

const doorDist = () => (doorPt ? Math.hypot(S.x - doorPt[0], S.y - doorPt[1]) : Infinity);

function toggleDoor() {
  if (S.doorAnim) return;
  const dd = doorDist();
  if (dd > 2) { toast(doorPt ? 'Hãy lại gần cửa (còn ' + dd.toFixed(1) + ' m, cần ≤ 2 m)' : 'Không tìm thấy cửa DOOR_01'); return; }
  const d = S.door;
  if (d.open_deg < 0.5 && d.latched) S.doorAnim = { kind: 'lift', t: 0, dur: 0.4 };
  else if (d.open_deg < 0.5) S.doorAnim = { kind: 'open', t: 0, dur: 1.2, from: d.open_deg, to: 85 };
  else S.doorAnim = { kind: 'close', t: 0, dur: 1.2, from: d.open_deg, to: 0 };
}

function updateDoor(dt) {
  const a = S.doorAnim, d = S.door;
  if (!a) return;
  a.t = Math.min(a.dur, a.t + dt);
  const k = smooth(a.t / a.dur);
  if (a.kind === 'lift') d.lift = k;
  else if (a.kind === 'lower') d.lift = 1 - k;
  else d.open_deg = a.from + (a.to - a.from) * k;
  if (a.t >= a.dur) {
    if (a.kind === 'lift') { d.latched = false; S.doorAnim = null; }
    else if (a.kind === 'close') S.doorAnim = { kind: 'lower', t: 0, dur: 0.4 }; // đóng xong thì hạ then
    else if (a.kind === 'lower') { d.latched = true; S.doorAnim = null; }
    else S.doorAnim = null;
  }
  world.setDoor(d.open_deg, d.latched, d.lift);
}

function doorText() {
  const a = S.doorAnim, d = S.door;
  if (a) return { lift: 'Đang nhấc then…', open: 'Đang mở…', close: 'Đang đóng…', lower: 'Đang hạ then…' }[a.kind];
  if (d.open_deg >= 0.5) return 'Mở ' + Math.round(d.open_deg) + '°';
  return d.latched ? 'Đóng, đã cài then' : 'Đóng, chưa cài then';
}

// ---------- Ánh sáng & chất lượng ----------
function setLighting(name) {
  name = name === 'day' || name === 'day_morning' ? 'day_morning' : 'night_oil_lamp';
  const r = world.applyLighting(name) || {};
  renderer.toneMappingExposure = r.exposure ?? 1;
  world.setLampLit(name === 'night_oil_lamp'); // đêm bật đèn dầu, ngày tắt
  S.light = name;
  return r;
}

function setQuality(q) {
  if (q === quality) return;
  const u = new URL(location.href);
  u.searchParams.set('q', q);
  u.searchParams.set('mode', S.mode);
  u.searchParams.set('light', S.light === 'day_morning' ? 'day' : 'night');
  toast('Đang nạp lại với chất lượng ' + (q === 'low' ? 'Nhẹ' : 'Đẹp') + '…');
  location.href = u.toString();
}

// ---------- Trạng thái ----------
function nearestObject() {
  let best = null, bd = Infinity;
  const tmp = new THREE.Vector3();
  for (const [id, o] of world.objects) {
    const o3 = o?.isObject3D ? o : (o?.object3d || o?.group || o?.mesh || o?.root);
    if (!o3?.isObject3D) continue;
    o3.getWorldPosition(tmp);
    const d = tmp.distanceTo(camera.position);
    if (d < bd) { bd = d; best = id; }
  }
  return best ? best + ' (' + bd.toFixed(1) + ' m)' : '-';
}

function updateStatus() {
  const p = toData(camera.position);
  S.nearest = nearestObject();
  const dd = doorDist();
  const lines = [
    'Chế độ: ' + (S.mode === 'walk' ? 'Đi bộ' : 'Khảo sát') + (S.mode === 'survey' && S.noclip ? ' (xuyên vật)' : '') +
      ' · ' + (S.light === 'day_morning' ? 'Ngày' : 'Đêm (đèn dầu)'),
    'Vị trí: x ' + p[0].toFixed(2) + '  y ' + p[1].toFixed(2) + '  z ' + p[2].toFixed(2),
    'Hướng: ' + Math.round(S.heading) + '° · Ngước: ' + Math.round(S.pitch / DEG) + '°',
    'Gần nhất: ' + S.nearest,
    'Cửa: ' + doorText() + (Number.isFinite(dd) ? ' · cách ' + dd.toFixed(1) + ' m' : ''),
    'FPS: ' + S.fps.toFixed(0) + ' · Chất lượng: ' + (quality === 'low' ? 'Nhẹ' : 'Đẹp'),
  ];
  $('status').replaceChildren(...lines.map((t) => { const d = document.createElement('div'); d.textContent = t; return d; }));
}

// ---------- Lưu / mở cảnh (studio.scene/1) ----------
// Chỉ lưu trạng thái người xem + cửa + ánh sáng; thế giới luôn dựng lại từ set.json.
const SCENE_KEY = 'studio.scene/1:' + (typeof location !== 'undefined' ? location.pathname : '');
function saveScene() {
  return {
    schema: 'studio.scene/1', set_id: set.set_id || set.id || null, set_version: set.set_version || null,
    mode: S.mode, light: S.light, quality,
    pos: [r2(S.x), r2(S.y), r2(S.z)], heading: r2(S.heading), pitch: r2(S.pitch / DEG),
    door: { open_deg: r2(S.door.open_deg), latched: !!S.door.latched, lift: r2(S.door.lift ?? 0) },
  };
}
function loadScene(sc) {
  if (typeof sc === 'string') sc = JSON.parse(sc);
  const errs = [];
  if (!sc || sc.schema !== 'studio.scene/1') errs.push('schema phải là studio.scene/1');
  const sid = set.set_id || set.id || null;
  if (sc?.set_id && sid && sc.set_id !== sid) errs.push(`cảnh thuộc set ${sc.set_id}, đang mở ${sid}`);
  if (!Array.isArray(sc?.pos) || sc.pos.length !== 3 || !sc.pos.every(Number.isFinite)) errs.push('pos phải là [x,y,z]');
  const d = sc?.door || {};
  if (d.open_deg != null && !(d.open_deg >= 0 && d.open_deg <= 100)) errs.push('door.open_deg ngoài 0–100');
  if (d.latched && d.open_deg > 0) errs.push('cửa đang cài then thì không thể mở');
  if (errs.length) { toast('Không mở được cảnh: ' + errs.join('; '), 4); return { ok: false, errors: errs }; }
  if (sc.mode && sc.mode !== S.mode) setMode(sc.mode);
  if (sc.light && sc.light !== S.light) setLighting(sc.light);
  S.x = sc.pos[0]; S.y = sc.pos[1]; S.z = sc.pos[2];
  S.heading = ((sc.heading || 0) % 360 + 360) % 360; S.pitch = (sc.pitch || 0) * DEG; S.stuckT = 0;
  S.doorAnim = null;
  S.door = { open_deg: d.open_deg || 0, latched: !!d.latched, lift: d.lift ?? (d.latched ? 0 : 1) };
  world.setDoor(S.door.open_deg, S.door.latched, S.door.lift);
  toast('Đã mở cảnh', 1.5);
  return { ok: true };
}
function saveSceneUI() {
  const sc = saveScene(), txt = JSON.stringify(sc, null, 2);
  try { localStorage.setItem(SCENE_KEY, txt); } catch { /* chế độ riêng tư */ }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([txt], { type: 'application/json' }));
  a.download = `canh_${sc.set_id || 'set'}_${Math.round(sc.pos[0])}_${Math.round(sc.pos[1])}.json`;
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  toast('Đã lưu cảnh (tải về + nhớ trong trình duyệt)', 2);
}

function getState() {
  const p = toData(camera.position);
  return {
    mode: S.mode, tab: S.tab, light: S.light, quality, noclip: S.noclip,
    pos: [r2(S.x), r2(S.y), r2(S.z)], eye: p.map(r2),
    heading: r2(S.heading), pitch: r2(S.pitch / DEG),
    door: { ...S.door, animating: S.doorAnim ? S.doorAnim.kind : null, distance: r2(doorDist()) },
    nearest: S.nearest, fps: Math.round(S.fps), frame: S.frame, stuck_s: r2(S.stuckT),
  };
}

// ---------- Giao diện ----------
function buildUI() {
  const box = $('locs');
  for (const l of set.locations || []) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'big'; b.textContent = '📍 ' + (l.label || l.id);
    b.onclick = () => teleport(l.id);
    box.appendChild(b);
  }
  if (!box.children.length) box.textContent = '(Chưa có địa điểm)';
  $('btnLight').onclick = () => setLighting(S.light === 'night_oil_lamp' ? 'day_morning' : 'night_oil_lamp');
  $('btnSafe').onclick = () => goSafe(false);
  $('btnDoor').onclick = () => toggleDoor();
  $('btnSave').onclick = () => saveSceneUI();
  $('btnLoad').onclick = () => $('fileScene').click();
  $('fileScene').onchange = async (e) => {
    const f = e.target.files?.[0]; if (!f) return;
    try { loadScene(await f.text()); } catch (err) { toast('Tệp cảnh lỗi: ' + err.message, 4); }
    e.target.value = '';
  };
  $('noclip').onchange = (e) => { S.noclip = e.target.checked; e.target.blur(); };
  $('qLow').onclick = () => setQuality('low');
  $('qHigh').onclick = () => setQuality('high');
  $('btnPanel').onclick = () => {
    const p = $('panel');
    p.classList.toggle('closed');
    $('btnPanel').textContent = p.classList.contains('closed') ? '☰ Mở bảng' : '☰ Thu gọn bảng';
  };
  if (coarse && innerWidth < 700) $('btnPanel').click();
  document.querySelectorAll('.tab').forEach((t) => { t.onclick = () => setTab(t.dataset.tab); });
  $('planFile').onchange = onPlanFile;
  refreshUI();
}

function refreshUI() {
  document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('on', t.dataset.tab === S.tab));
  $('film').style.display = S.tab === 'film' ? 'block' : 'none';
  $('noclipRow').style.display = S.mode === 'survey' ? 'flex' : 'none';
  $('qLow').classList.toggle('on', quality === 'low');
  $('qHigh').classList.toggle('on', quality === 'high');
}

function setTab(t) {
  S.tab = t;
  if (t !== 'film') setMode(t);
  refreshUI();
}

// Tab Làm phim: chỉ đọc kế hoạch cảnh, KHÔNG giả lập render
async function onPlanFile(e) {
  const file = e.target.files && e.target.files[0];
  if (!file) return;
  const info = $('planInfo'), ol = $('scenes');
  ol.textContent = '';
  let plan;
  try { plan = JSON.parse(await file.text()); }
  catch (err) { info.textContent = 'Tệp không phải JSON hợp lệ: ' + err.message; return; }
  const scenes = Array.isArray(plan) ? plan : (plan.scenes || plan.shots || []);
  info.textContent = file.name + ': ' + scenes.length + ' cảnh' + (plan.title ? ' — ' + plan.title : '');
  if (!scenes.length) info.textContent += ' (không thấy mảng scenes)';
  scenes.forEach((s0, i) => {
    const s = s0 || {};
    const li = document.createElement('li');
    const title = s.title || s.label || s.name || s.description || '';
    const dur = s.duration ?? s.duration_s ?? s.seconds;
    li.textContent = (s.id ?? '#' + (i + 1)) + (title ? ' — ' + title : '') + (dur != null ? ' (' + dur + ' s)' : '');
    const loc = s.location || s.location_id || s.at;
    if (typeof loc === 'string' && findLoc(loc)) {
      li.className = 'link'; li.title = 'Bấm để tới địa điểm ' + loc;
      li.onclick = () => teleport(loc);
    }
    ol.appendChild(li);
  });
}

// ---------- Điều khiển: phím, chuột, chạm ----------
const keys = new Set();
const joy = { id: null, x: 0, y: 0, ox: 0, oy: 0 };
const look = { id: null, lx: 0, ly: 0 };

function bindInput() {
  addEventListener('keydown', (e) => {
    if (e.code.startsWith('Arrow') || e.code === 'Space') e.preventDefault();
    keys.add(e.code);
    if (e.repeat) return;
    if (e.code === 'KeyE' && S.mode === 'walk') toggleDoor();
    if (e.code === 'KeyR') goSafe(false);
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  addEventListener('blur', () => keys.clear());

  const cv = $('view');
  cv.addEventListener('contextmenu', (e) => e.preventDefault());
  cv.addEventListener('webglcontextlost', (e) => { e.preventDefault(); toast('Mất ngữ cảnh WebGL — hãy tải lại trang', 8); });
  cv.addEventListener('pointerdown', (e) => {
    cv.setPointerCapture(e.pointerId);
    if (e.pointerType === 'touch' && e.clientX < innerWidth / 2 && joy.id === null) {
      // Joystick ảo xuất hiện tại chỗ chạm (nửa trái)
      joy.id = e.pointerId; joy.ox = e.clientX; joy.oy = e.clientY; joy.x = 0; joy.y = 0;
      const j = $('joy');
      j.style.left = (e.clientX - 60) + 'px'; j.style.top = (e.clientY - 60) + 'px'; j.style.display = 'block';
      $('knob').style.transform = '';
    } else if (look.id === null) {
      look.id = e.pointerId; look.lx = e.clientX; look.ly = e.clientY;
    }
  });
  cv.addEventListener('pointermove', (e) => {
    if (e.pointerId === joy.id) {
      let dx = e.clientX - joy.ox, dy = e.clientY - joy.oy;
      const L = Math.hypot(dx, dy);
      if (L > 50) { dx *= 50 / L; dy *= 50 / L; }
      joy.x = dx / 50; joy.y = -dy / 50;
      $('knob').style.transform = `translate(${dx}px, ${dy}px)`;
    } else if (e.pointerId === look.id) {
      const dx = e.clientX - look.lx, dy = e.clientY - look.ly;
      look.lx = e.clientX; look.ly = e.clientY;
      const k = e.pointerType === 'touch' ? 0.3 : 0.25; // độ / pixel
      S.heading = (((S.heading + turnSign * dx * k) % 360) + 360) % 360;
      S.pitch = clamp(S.pitch - dy * k * DEG, -1.45, 1.45);
    }
  });
  const end = (e) => {
    if (e.pointerId === joy.id) { joy.id = null; joy.x = 0; joy.y = 0; $('joy').style.display = 'none'; }
    if (e.pointerId === look.id) look.id = null;
  };
  cv.addEventListener('pointerup', end);
  cv.addEventListener('pointercancel', end);
}

function inputAxes() {
  const k = (...c) => c.some((x) => keys.has(x));
  let mx = joy.x, my = joy.y, mz = 0;
  if (k('KeyW', 'ArrowUp')) my += 1;
  if (k('KeyS', 'ArrowDown')) my -= 1;
  if (k('KeyA', 'ArrowLeft')) mx -= 1;
  if (k('KeyD', 'ArrowRight')) mx += 1;
  if (S.mode === 'survey') { if (k('KeyQ')) mz -= 1; if (k('KeyE')) mz += 1; }
  const run = k('ShiftLeft', 'ShiftRight') || Math.hypot(joy.x, joy.y) > 0.95;
  return { mx, my, mz, run };
}

// ---------- Vòng lặp ----------
function applyCamera() {
  const zEye = S.mode === 'walk' ? S.z + EYE : S.z;
  camera.position.copy(W.toThree([S.x, S.y, zEye]));
  camera.rotation.set(S.pitch, W.headingToRotY(S.heading), 0, 'YXZ');
}

function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}

let t0 = 0, last = 0, fpsT = 0, fpsN = 0, statusT = 1;
function tick(now) {
  requestAnimationFrame(tick);
  const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
  last = now;
  try {
    const a = inputAxes();
    if (S.mode === 'walk') walkStep(dt, a.mx, a.my, a.run);
    else surveyStep(dt, a.mx, a.my, a.mz, a.run);
    updateDoor(dt);
    S.frame = Math.max(0, Math.floor(((now - t0) / 1000) * 24)); // khung theo thời gian thực, 24 fps
    world.update(S.frame);
    applyCamera();
    renderer.render(world.scene, camera);
    fpsT += dt; fpsN++;
    if (fpsT >= 0.5) { S.fps = fpsN / fpsT; fpsT = 0; fpsN = 0; }
    statusT += dt;
    if (statusT >= 0.25) { statusT = 0; updateStatus(); }
  } catch (e) {
    if (!S.drawErr) { S.drawErr = true; console.error(e); toast('Lỗi khi vẽ: ' + e.message, 6); }
  }
}

// ---------- Khởi động ----------
async function main() {
  const probe = document.createElement('canvas');
  if (!(probe.getContext('webgl2') || probe.getContext('webgl'))) {
    showError('Trình duyệt hoặc thiết bị này không hỗ trợ WebGL (hoặc đã tắt tăng tốc phần cứng).');
    return;
  }
  try {
    THREE = await import('three');
    W = await import('../world/build.js');
  } catch (e) {
    showError('Không nạp được thư viện (three.js hoặc world/build.js): ' + esc(e.message) + '. Kiểm tra đã chạy <code>npm install</code> trong thư mục studio/virtual.');
    return;
  }
  try {
    const res = await fetch(SET_URL);
    if (!res.ok) throw new Error('HTTP ' + res.status);
    set = JSON.parse(await res.text());
  } catch (e) {
    showError('Không đọc được <code>set.json</code> (' + esc(SET_URL) + '): ' + esc(e.message));
    return;
  }
  try {
    renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: quality !== 'low', preserveDrawingBuffer: true });
  } catch (e) {
    showError('Không tạo được WebGL renderer: ' + esc(e.message));
    return;
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, quality === 'high' ? 1.5 : 1));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.05, 200);

  try {
    world = await W.buildWorld(set, { quality });
  } catch (e) {
    console.error(e);
    showError('Dựng phim trường thất bại: ' + esc(e.message));
    return;
  }

  initAxes();
  const f0 = fwdData(0), f1 = fwdData(10);
  turnSign = f0[0] * f1[1] - f0[1] * f1[0] > 0 ? -1 : 1; // kéo sang phải = quay phải
  const wk = set.walk || {};
  EYE = wk.eye_height ?? 1.6; RAD = wk.radius ?? 0.3; STEP = wk.step_height ?? 0.3;
  bounds = parseBounds(set.bounds);

  const door = findObj('DOOR_01');
  const sd = door?.state_default || {};
  S.door.open_deg = sd.open_deg ?? 0;
  S.door.latched = sd.latched ?? S.door.open_deg < 0.5;
  S.door.lift = S.door.latched ? 0 : 1;
  world.setDoor(S.door.open_deg, S.door.latched, S.door.lift);
  doorPt = findDoorPoint(door);

  S.mode = params.get('mode') === 'survey' ? 'survey' : 'walk';
  S.tab = S.mode;
  placeAt(wk.spawn?.pos || [0, 0, 0], wk.spawn?.heading ?? 0);
  setLighting(params.get('light') === 'day' ? 'day_morning' : 'night_oil_lamp');
  const at = params.get('at');
  if (at) teleport(at);

  buildUI();
  resize();
  addEventListener('resize', resize);
  bindInput();

  // API cho kiểm thử tự động (Playwright)
  window.studio = {
    world, camera, renderer, set, ready: true,
    setLighting, teleport, getState, setMode, goSafe, toggleDoor, saveScene, loadScene,
    setDoor(openDeg = 0, latched = false, lift) {
      S.doorAnim = null;
      S.door = { open_deg: openDeg, latched: !!latched, lift: lift ?? (latched ? 0 : 1) };
      world.setDoor(S.door.open_deg, S.door.latched, S.door.lift);
      return { ...S.door };
    },
  };

  $('loading').style.display = 'none';
  t0 = last = performance.now();
  requestAnimationFrame(tick);
}

main().catch((e) => { console.error(e); showError('Lỗi không mong đợi: ' + esc(e?.message || e)); });
