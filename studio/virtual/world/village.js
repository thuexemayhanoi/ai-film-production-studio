import * as THREE from 'three';
import { toThree, headingToRotY, rng, mat, uvMeters, shadowAll, box, cyl, placeData } from './core.js';

// Làng Bãi Dâu – các đối tượng ngoài trời, dựng thủ tục, tất định.
const D2R = Math.PI / 180;
const UP = new THREE.Vector3(0, 1, 0);
const V = (x, y, z = 0) => toThree([x, y, z]);
const M = (m) => (typeof m === 'string' ? mat(m) : m);

function root(o) { const g = new THREE.Group(); g.name = o.id; g.userData.id = o.id; return g; }
// Hộp kích thước dữ liệu: w theo x, d theo y, h theo z
function B(w, d, h, m, uv = 1) { const g = new THREE.BoxGeometry(w, h, d); uvMeters(g, uv); return new THREE.Mesh(g, M(m)); }
function at(mesh, x, y, z, parent) { mesh.position.copy(V(x, y, z)); if (parent) parent.add(mesh); return mesh; }
// Thanh trụ nối a→b (toạ độ dữ liệu cục bộ)
function rod(a, b, r0, r1, m, sides = 6) {
  const A = V(...a), Bv = V(...b), d = new THREE.Vector3().subVectors(Bv, A), len = d.length();
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, len, sides), M(m));
  mesh.position.copy(A).addScaledVector(d, 0.5);
  mesh.quaternion.setFromUnitVectors(UP, d.normalize());
  return mesh;
}
function rotXY(x, y, deg) { const a = deg * D2R, c = Math.cos(a), s = Math.sin(a); return [x * c - y * s, x * s + y * c]; }
function segInfo(f, t) {
  const dx = t[0] - f[0], dy = t[1] - f[1], L = Math.hypot(dx, dy) || 1e-6;
  return { L, a: Math.atan2(dy, dx), mx: (f[0] + t[0]) / 2, my: (f[1] + t[1]) / 2, ux: dx / L, uy: dy / L };
}
function inSeg(x, y, s, hw, ext = 0) {
  const rx = x - s.mx, ry = y - s.my, u = rx * s.ux + ry * s.uy, v = -rx * s.uy + ry * s.ux;
  return Math.abs(u) <= s.L / 2 + ext && Math.abs(v) <= hw;
}
function hitCollider(c, x, y, m) {
  if (c.kind === 'circle') return Math.hypot(x - c.cx, y - c.cy) < c.r + m;
  const rx = x - c.cx, ry = y - c.cy, co = Math.cos(c.rot), si = Math.sin(c.rot);
  return Math.abs(rx * co + ry * si) < c.hw + m && Math.abs(-rx * si + ry * co) < c.hh + m;
}
function noCast(o) { o.userData.noCast = true; return o; }

// Mái ngói hai mái: sống mái dọc x, hai mái xuôi về ±y
function gable(g, w, run, ez, rz, cy = 0) {
  const rise = rz - ez, len = Math.hypot(run, rise) + 0.06, ph = Math.atan2(rise, run);
  for (const s of [-1, 1]) {
    const m = B(w, len, 0.07, 'roof_tile', 0.5);
    m.position.copy(V(0, cy + s * run / 2, (ez + rz) / 2 + 0.035)); m.rotation.x = s < 0 ? ph : -ph; g.add(m);
    at(B(w + 0.04, 0.05, 0.12, 'wood_dark'), 0, cy + s * (run + 0.02), ez - 0.02, g); // diềm mái
  }
  const ridge = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, w + 0.1, 8).rotateZ(Math.PI / 2), mat('roof_tile'));
  at(ridge, 0, cy, rz + 0.06, g);
  for (const s of [-1, 1]) { // đầu đao cong nhẹ
    const c = at(B(0.12, 0.14, 0.42, 'roof_tile'), s * (w / 2 + 0.02), cy, rz + 0.22, g); c.rotation.z = -s * 0.35;
  }
}

function buildDyke(o, R) {
  const g = root(o), s = segInfo(o.from, o.to), w = o.width, h = o.height;
  g.position.copy(V(s.mx, s.my, 0)); g.rotation.y = s.a;
  const sh = new THREE.Shape();
  sh.moveTo(-w / 2, 0); sh.lineTo(w / 2, 0); sh.lineTo(w * 0.17, h); sh.lineTo(-w * 0.17, h); sh.closePath();
  const geo = new THREE.ExtrudeGeometry(sh, { depth: s.L, bevelEnabled: false, steps: 1 });
  geo.translate(0, 0, -s.L / 2); geo.rotateY(Math.PI / 2);
  g.add(new THREE.Mesh(geo, mat('grass')));
  // Bụi tre thấp trên đỉnh đê
  const n = 48, stG = new THREE.CylinderGeometry(0.025, 0.04, 1, 5).translate(0, 0.5, 0);
  const st = new THREE.InstancedMesh(stG, mat('bamboo'), n), lf = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 0), mat('leaf'), n);
  const d = new THREE.Object3D();
  for (let i = 0; i < n; i++) {
    const cl = Math.floor(i / 8), cx = -s.L / 2 + s.L * (cl + 0.5) / 6 + (R() - 0.5) * 4;
    const x = cx + (R() - 0.5) * 1.6, y = (R() - 0.5) * w * 0.25, hh = 2.5 + R() * 1.6;
    d.position.copy(V(x, y, h - 0.05)); d.rotation.set((R() - 0.5) * 0.25, 0, (R() - 0.5) * 0.25); d.scale.set(1, hh, 1);
    d.updateMatrix(); st.setMatrixAt(i, d.matrix);
    d.position.copy(V(x, y, h + hh * 0.85)); d.rotation.set(0, R() * 6, 0); d.scale.set(0.7, 0.5 + R() * 0.3, 0.7);
    d.updateMatrix(); lf.setMatrixAt(i, d.matrix);
  }
  g.add(st, noCast(lf));
  return g;
}

function buildGate(o, C) {
  const g = root(o), { clear_width: cw, clear_height: ch, depth: dp, pier_width: pw } = o, m = o.material;
  g.position.copy(V(...o.center)); g.rotation.y = headingToRotY(o.heading || 0);
  const xo = cw / 2 + pw / 2, ph = ch + 0.4;
  for (const s of [-1, 1]) {
    at(B(pw + 0.14, dp + 0.14, 0.25, m), s * xo, 0, 0.125, g);
    at(B(pw, dp, ph, m), s * xo, 0, ph / 2, g);
    at(B(pw + 0.12, dp + 0.12, 0.1, m), s * xo, 0, ph + 0.05, g);
    for (const z of [1.25, 2.6]) at(B(pw + 0.05, dp + 0.05, 0.06, 'stone'), s * xo, 0, z, g); // gờ ngang
    for (const f of [-1, 1]) at(B(pw * 0.6, 0.03, 1.1, 'lime_wall'), s * xo, f * (dp / 2 + 0.012), 1.9, g); // ô vôi hai mặt
    const [cx, cy] = rotXY(s * xo, 0, o.heading || 0);
    C.push({ id: o.id, kind: 'box', cx: o.center[0] + cx, cy: o.center[1] + cy, hw: pw / 2, hh: dp / 2, rot: (o.heading || 0) * D2R });
  }
  at(B(cw + 0.1, 0.26, 0.22, 'wood_dark'), 0, 0, ch + 0.11, g); // xà
  for (const f of [-1, 1]) at(B(cw + 2 * pw + 0.2, 0.12, 0.12, 'wood_dark'), 0, f * 0.3, ch + 0.48, g);
  for (const x of [-0.7, 0.7]) at(B(0.1, 0.1, 0.32, 'wood_dark'), x, 0, ch + 0.38, g);
  gable(g, cw + 2 * pw + 0.6, dp / 2 + 0.5, ch + 0.55, ch + 1.1);
  return g;
}

function buildWall(o, C) {
  const g = root(o), s = segInfo(o.from, o.to), t = o.thickness, h = o.height;
  g.position.copy(V(s.mx, s.my, 0)); g.rotation.y = s.a;
  at(B(s.L, t, h, o.material), 0, 0, h / 2, g);
  at(B(s.L + 0.08, t + 0.08, 0.06, o.material), 0, 0, h + 0.03, g);
  at(B(s.L + 0.02, t + 0.03, 0.18, 'stone'), 0, 0, 0.09, g); // chân tường
  C.push({ id: o.id, kind: 'box', cx: s.mx, cy: s.my, hw: s.L / 2, hh: t / 2 + 0.02, rot: s.a });
  return g;
}

function buildLane(o) {
  const g = root(o), s = segInfo(o.from, o.to), w = o.width;
  g.position.copy(V(s.mx, s.my, 0)); g.rotation.y = s.a;
  if (o.type === 'brick_lane') {
    at(B(s.L, w, 0.04, 'brick_old', 0.5), 0, 0, 0.02, g);
    for (const f of [-1, 1]) {
      at(B(s.L, 0.12, 0.055, 'brick_old', 0.25), 0, f * (w / 2 - 0.06), 0.0275, g);
      if (o.verge) at(B(s.L, o.verge, 0.015, 'earth', 2), 0, f * (w / 2 + o.verge / 2), 0.0075, g);
    }
  } else at(B(s.L, w, 0.02, o.material || 'earth', 2), 0, 0, 0.01, g);
  return g;
}

function buildWell(o, C) {
  const g = root(o), r0 = o.radius, r1 = o.radius + o.wall_thickness, h = o.height, c = o.center;
  g.position.copy(V(...c));
  const pts = [[r1 + 0.05, 0], [r1, 0.14], [r1, h - 0.07], [r1 + 0.04, h - 0.05], [r1 + 0.04, h], [r0 - 0.02, h], [r0, h - 0.06], [r0, -0.2]]
    .map(([x, y]) => new THREE.Vector2(x, y));
  g.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 28), mat(o.material)));
  const water = new THREE.Mesh(new THREE.CircleGeometry(r0 + 0.01, 28).rotateX(-Math.PI / 2), mat('water'));
  at(noCast(water), 0, 0, h - 0.6, g);
  const moss = new THREE.Mesh(new THREE.TorusGeometry(r1 + 0.05, 0.07, 5, 28).rotateX(Math.PI / 2), mat('moss'));
  moss.scale.y = 0.5; at(noCast(moss), 0, 0, 0.03, g);
  const px = r1 + 0.18, top = 2.25;
  for (const s of [-1, 1]) g.add(rod([s * px, 0, 0], [s * px, 0, top + 0.08], 0.055, 0.045, 'bamboo'));
  g.add(rod([-px - 0.12, 0, top], [px + 0.12, 0, top], 0.04, 0.04, 'bamboo'));
  const b = o.anchors.bucket, bx = b[0] - c[0], by = b[1] - c[1], bz = b[2] - c[2];
  at(new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.1, 10).rotateZ(Math.PI / 2), mat('wood_dark')), bx, 0, top, g);
  g.add(rod([bx, by, top - 0.05], [bx, by, bz + 0.2], 0.008, 0.008, 'rattan', 4));
  at(new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.11, 0.22, 12), mat('wood')), bx, by, bz, g);
  const bail = new THREE.Mesh(new THREE.TorusGeometry(0.13, 0.008, 4, 12, Math.PI), mat('wood_dark'));
  at(bail, bx, by, bz + 0.1, g);
  C.push({ id: o.id, kind: 'circle', cx: c[0], cy: c[1], r: r1 });
  return g;
}

function buildBanyan(o, R, C) {
  const g = root(o), c = o.center, tr = o.trunk_radius, Rc = o.canopy_radius, H = o.height;
  g.position.copy(V(...c));
  const th = 5.2, tg = new THREE.CylinderGeometry(tr * 0.7, tr * 1.1, th, 12, 5), p = tg.attributes.position;
  for (let i = 0; i < p.count; i++) { const t = p.getY(i) / th + 0.5; p.setX(i, p.getX(i) + 0.35 * t * t); p.setZ(i, p.getZ(i) + 0.15 * t * t); }
  tg.translate(0, th / 2, 0); tg.computeVertexNormals();
  g.add(new THREE.Mesh(tg, mat('wood_dark')));
  g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(tr * 1.05, tr * 1.6, 0.7, 12), mat('wood_dark')), 0, 0, 0.35));
  for (let i = 0; i < 5; i++) { // cành chính
    const a = i * 1.26 + R() * 0.5, r = Rc * (0.45 + R() * 0.2);
    g.add(rod([0.2, -0.1, 4.2], [Math.cos(a) * r, Math.sin(a) * r, 5.8 + R() * 1.2], 0.26, 0.1, 'wood_dark', 6));
  }
  const nr = 5 + Math.floor(R() * 3);
  for (let i = 0; i < nr; i++) { // rễ phụ nghiêng
    const a = R() * 6.283, r = 1.4 + R() * 1.6, l = 0.3 + R() * 0.6;
    g.add(rod([Math.cos(a) * r, Math.sin(a) * r, 4 + R() * 1.2], [Math.cos(a) * (r + l), Math.sin(a) * (r + l), -0.05], 0.06, 0.13 + R() * 0.06, 'wood_dark', 5));
  }
  const n = 40 + Math.floor(R() * 31), im = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 1), mat('leaf'), n);
  const d = new THREE.Object3D(), col = new THREE.Color();
  for (let i = 0; i < n; i++) {
    const a = R() * 6.283, rr = Math.sqrt(R()) * Rc * 0.9, f = 1 - (rr / Rc) ** 2;
    d.position.copy(V(Math.cos(a) * rr + 0.3, Math.sin(a) * rr, Math.min(H, 4.2 + f * (H - 5) + R() * 1.4)));
    const s = 1.2 + R() * 1.0; d.scale.set(s, s * (0.5 + R() * 0.15), s * (0.8 + R() * 0.3)); d.rotation.set(0, R() * 6.283, 0);
    d.updateMatrix(); im.setMatrixAt(i, d.matrix);
    im.setColorAt(i, col.setRGB(0.5 + R() * 0.25, 0.65 + R() * 0.3, 0.45 + R() * 0.25));
  }
  im.instanceColor.needsUpdate = true; g.add(im);
  C.push({ id: o.id, kind: 'circle', cx: c[0], cy: c[1], r: tr * 1.1 });
  return g;
}

const LEAF_GEO = new THREE.ConeGeometry(0.09, 0.8, 3).translate(0, 0.4, 0).scale(1, 1, 0.25);
function buildBamboo(o, R, C, A) {
  const g = root(o), c = o.center, H = o.height;
  g.position.copy(V(...c));
  const sg = new THREE.CylinderGeometry(0.6, 1, 1, 6, 1).translate(0, 0.5, 0), uv = sg.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setY(i, uv.getY(i) * H / 0.4); // vân đốt dọc thân
  const d = new THREE.Object3D();
  for (let i = 0; i < o.count; i++) {
    const a = R() * 6.283, r = Math.sqrt(R()) * o.radius * 0.85, dx = Math.cos(a), dy = Math.sin(a);
    const pv = new THREE.Group(); pv.position.copy(V(dx * r, dy * r, 0));
    const tilt = 0.04 + R() * 0.12 * (r / o.radius + 0.3);
    pv.rotation.set(tilt * -dy, 0, -tilt * dx); pv.userData.baseRot = pv.rotation.clone();
    const h = H * (0.75 + R() * 0.3), rad = 0.035 + R() * 0.02;
    const st = new THREE.Mesh(sg, mat('bamboo')); st.scale.set(rad, h, rad); pv.add(st);
    const lf = new THREE.InstancedMesh(LEAF_GEO, mat('leaf'), 7);
    for (let k = 0; k < 7; k++) {
      d.position.set(0, h * (0.68 + R() * 0.32), 0); d.rotation.set(0, R() * 6.283, Math.PI / 2 + 0.2 + R() * 0.5);
      const s = 0.8 + R() * 0.6; d.scale.set(s, s, s); d.updateMatrix(); lf.setMatrixAt(k, d.matrix);
    }
    pv.add(noCast(lf)); g.add(pv);
    A.push({ object: pv, phase: R() * 6.283, amp: 0.015 + R() * 0.025 });
  }
  C.push({ id: o.id, kind: 'circle', cx: c[0], cy: c[1], r: o.radius * 0.8 });
  return g;
}

function buildPosts(o, R, C) {
  const g = root(o), s = segInfo(o.from, o.to), n = Math.floor(s.L / o.spacing + 1e-6) + 1;
  g.position.copy(V(s.mx, s.my, 0)); g.rotation.y = s.a;
  const im = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.035, 0.042, 1, 6).translate(0, 0.5, 0), mat('bamboo'), n), d = new THREE.Object3D();
  for (let i = 0; i < n; i++) {
    d.position.copy(V(-s.L / 2 + i * o.spacing, 0, 0)); d.rotation.set((R() - 0.5) * 0.06, 0, (R() - 0.5) * 0.06);
    d.scale.set(1, o.height * (0.9 + R() * 0.2), 1); d.updateMatrix(); im.setMatrixAt(i, d.matrix);
  }
  g.add(im, rod([-s.L / 2, 0.04, o.height * 0.7], [s.L / 2, 0.04, o.height * 0.7], 0.02, 0.02, 'bamboo', 5));
  C.push({ id: o.id, kind: 'box', cx: s.mx, cy: s.my, hw: s.L / 2, hh: 0.06, rot: s.a });
  return g;
}

function buildYardGate(o, C) {
  const g = root(o), cw = o.clear_width, h = o.height, hd = o.heading || 0, c = o.center, ph = h + 0.25, pw = 0.35;
  g.position.copy(V(...c)); g.rotation.y = headingToRotY(hd);
  const push = (lx, ly, hw, hh, rot) => { const [x, y] = rotXY(lx, ly, hd); C.push({ id: o.id, kind: 'box', cx: c[0] + x, cy: c[1] + y, hw, hh, rot: rot + hd * D2R }); };
  for (const s of [-1, 1]) {
    const x = s * (cw / 2 + pw / 2);
    at(B(pw, pw, ph, 'lime_wall'), x, 0, ph / 2, g); at(B(pw + 0.08, pw + 0.08, 0.08, 'lime_wall'), x, 0, ph + 0.04, g);
    at(B(pw + 0.04, pw + 0.04, 0.2, 'stone'), x, 0, 0.1, g);
    push(x, 0, pw / 2, pw / 2, 0);
  }
  at(B(cw + 0.1, 0.18, 0.14, 'wood_dark'), 0, 0, ph - 0.07, g);
  gable(g, cw + 2 * pw + 0.5, 0.55, ph + 0.14, ph + 0.55);
  const a = (o.open_deg || 0) * D2R, lw = cw / 2 - 0.01, lh = h - 0.1;
  for (const s of [-1, 1]) {
    const pv = new THREE.Group(), dx = -s; pv.position.copy(V(s * cw / 2, 0, 0)); pv.rotation.y = s < 0 ? a : -a;
    for (const x of [0.035, lw - 0.035]) at(B(0.07, 0.05, lh, o.material), dx * x, 0, 0.05 + lh / 2, pv);
    for (const z of [0.12, lh / 2, lh - 0.0]) at(B(lw, 0.05, 0.07, o.material), dx * lw / 2, 0, 0.05 + z - 0.035, pv);
    for (let k = 1; k <= 5; k++) at(B(0.035, 0.025, lh - 0.1), dx * lw * k / 6, 0, 0.05 + lh / 2, pv).material = mat(o.material);
    g.add(pv);
    const ux = s < 0 ? Math.cos(a) : -Math.cos(a), uy = Math.sin(a);
    push(s * cw / 2 + ux * lw / 2, uy * lw / 2, lw / 2, 0.03, Math.atan2(uy, ux));
  }
  return g;
}

function buildYard(o, R) {
  const g = root(o), [x0, y0] = o.min, [x1, y1] = o.max, W = x1 - x0, Dp = y1 - y0;
  g.position.copy(V((x0 + x1) / 2, (y0 + y1) / 2, 0));
  at(B(W, Dp, 0.05, o.material, 0.4), 0, 0, 0.025, g);
  for (const f of [-1, 1]) {
    at(B(W, 0.14, 0.065, 'brick_old', 0.3), 0, f * (Dp / 2 - 0.07), 0.0325, g);
    at(B(0.14, Dp, 0.065, 'brick_old', 0.3), f * (W / 2 - 0.07), 0, 0.0325, g);
  }
  const mm = mat('moss').clone(); Object.assign(mm, { transparent: true, opacity: 0.5, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
  at(noCast(new THREE.Mesh(new THREE.PlaneGeometry(W - 0.3, 0.7).rotateX(-Math.PI / 2), mm)), 0, Dp / 2 - 0.5, 0.068, g);
  for (let i = 0; i < 6; i++) {
    const b = new THREE.Mesh(new THREE.CircleGeometry(0.3 + R() * 0.4, 10).rotateX(-Math.PI / 2), mm);
    b.scale.set(1 + R(), 1, 0.6 + R() * 0.5); at(noCast(b), (R() - 0.5) * (W - 1), Dp / 2 - 0.9 - R() * 1.2, 0.055, g);
  }
  return g;
}

function buildJar(o, C) {
  const g = root(o), c = o.center, sx = o.radius / 0.45, sy = o.height / 0.85;
  g.position.copy(V(...c));
  const prof = [[0, 0], [0.26, 0], [0.38, 0.12], [0.45, 0.38], [0.42, 0.6], [0.3, 0.76], [0.27, 0.8], [0.33, 0.85], [0.3, 0.86],
    [0.25, 0.8], [0.27, 0.74], [0.38, 0.55], [0.36, 0.2], [0, 0.06]].map(([x, y]) => new THREE.Vector2(x * sx, y * sy));
  g.add(new THREE.Mesh(new THREE.LatheGeometry(prof, 24), mat(o.material)));
  at(noCast(new THREE.Mesh(new THREE.CircleGeometry(0.32 * sx, 20).rotateX(-Math.PI / 2), mat('water'))), 0, 0, 0.66 * sy, g);
  const lime = new THREE.CylinderGeometry(0.453 * sx, 0.44 * sx, 0.2 * sy, 6, 1, true, Math.PI / 2 - 0.35, 0.7); // vệt vôi phía đông
  at(noCast(new THREE.Mesh(lime, mat('lime_wall'))), 0, 0, 0.4 * sy, g);
  C.push({ id: o.id, kind: 'circle', cx: c[0], cy: c[1], r: o.radius });
  return g;
}

function buildGround(o, R, bump, avoid, srcs) {
  const g = root(o), [sx, sy] = o.size, [cx, cy] = o.center;
  g.position.copy(V(cx, cy, 0));
  const geo = new THREE.PlaneGeometry(sx, sy, Math.round(sx * 1.5), Math.round(sy * 1.5)).rotateX(-Math.PI / 2), p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, bump(cx + p.getX(i), cy - p.getZ(i)));
  geo.computeVertexNormals(); uvMeters(geo, 2);
  g.add(noCast(new THREE.Mesh(geo, mat(o.material))));
  const inside = (x, y) => Math.abs(x - cx) < sx / 2 - 0.5 && Math.abs(y - cy) < sy / 2 - 0.5, d = new THREE.Object3D();
  // Vạt cỏ phẳng
  const pn = 44, pm = new THREE.InstancedMesh(new THREE.CircleGeometry(1, 10).rotateX(-Math.PI / 2), mat(o.grass_material || 'grass'), pn);
  let k = 0;
  for (let t = 0; t < 800 && k < pn; t++) {
    const x = cx + (R() - 0.5) * sx, y = cy + (R() - 0.5) * sy, rx = 0.5 + R() * 1.4, ry = 0.4 + R() * 1.0;
    if (!inside(x, y) || [[0, 0], [rx, 0], [-rx, 0], [0, ry], [0, -ry]].some(([a, b]) => avoid(x + a, y + b, 0.1))) continue;
    d.position.copy(V(x - cx, y - cy, 0.035)); d.rotation.set(0, 0, 0); d.scale.set(rx, 1, ry); d.updateMatrix(); pm.setMatrixAt(k++, d.matrix);
  }
  pm.count = k; g.add(noCast(pm));
  // Cỏ ngọn ven lối và chân tường
  const tn = 1400, tm = new THREE.InstancedMesh(new THREE.ConeGeometry(0.035, 0.22, 3, 1, true).translate(0, 0.11, 0).scale(1, 1, 0.4), mat(o.grass_material || 'grass'), tn);
  k = 0;
  for (let t = 0; t < 7000 && k < tn && srcs.length; t++) {
    const s = srcs[Math.floor(R() * srcs.length)]; let x, y;
    if (s.seg) { const u = (R() - 0.5) * s.seg.L, v = (R() < 0.5 ? -1 : 1) * (s.off + R() * s.spread); x = s.seg.mx + u * s.seg.ux - v * s.seg.uy; y = s.seg.my + u * s.seg.uy + v * s.seg.ux; }
    else { const a = R() * 6.283, r = s.r + R() * s.spread; x = s.cx + Math.cos(a) * r; y = s.cy + Math.sin(a) * r; }
    if (!inside(x, y) || avoid(x, y, 0.03)) continue;
    d.position.copy(V(x - cx, y - cy, bump(x, y))); d.rotation.set((R() - 0.5) * 0.4, R() * 6.283, (R() - 0.5) * 0.4);
    const s2 = 0.7 + R() * 0.8; d.scale.set(s2, s2 * (0.8 + R() * 0.5), s2); d.updateMatrix(); tm.setMatrixAt(k++, d.matrix);
  }
  tm.count = k; g.add(noCast(tm));
  return g;
}

export function buildVillage(set) {
  const group = new THREE.Group(); group.name = 'village';
  const colliders = [], animated = [], objs = set.objects || [], seed = set.seed ?? 0;
  const R = (id) => rng(`${seed}:${id}`);
  // Vùng phẳng (lối đi, sân, nhà) – không gồ đất
  const flats = [];
  for (const o of objs) {
    if (o.type === 'brick_lane' || o.type === 'earth_lane') flats.push({ s: segInfo(o.from, o.to), hw: o.width / 2 + (o.type === 'brick_lane' ? 0.2 : 0.1) });
    if (o.type === 'brick_yard') flats.push({ min: [o.min[0] - 0.35, o.min[1] - 0.35], max: [o.max[0] + 0.35, o.max[1] + 0.35] });
    if (o.type === 'house_three_bay') flats.push({ min: [o.min[0] - 0.6, o.min[1] - (o.porch_depth || 0) - 0.6], max: [o.max[0] + 0.6, o.max[1] + 0.6] });
  }
  const inFlat = (x, y) => flats.some((f) => (f.s ? inSeg(x, y, f.s, f.hw, 0.2) : x > f.min[0] && x < f.max[0] && y > f.min[1] && y < f.max[1]));
  const br = rng(`${seed}:bump`), ph = [0, 1, 2, 3].map(() => br() * 6.283);
  const bump = (x, y) => (inFlat(x, y) ? 0 : 0.03 * (0.5 * Math.sin(x * 1.3 + ph[0]) * Math.sin(y * 1.1 + ph[1])
    + 0.3 * Math.sin(x * 3.1 + y * 2.3 + ph[2]) + 0.2 * Math.sin(-x * 5.7 + y * 4.9 + ph[3])));
  const avoid = (x, y, m) => inFlat(x, y) || colliders.some((c) => hitCollider(c, x, y, m));
  const srcs = [], grounds = [];
  for (const o of objs) {
    let g = null;
    switch (o.type) {
      case 'ground': grounds.push(o); break;
      case 'dyke': g = buildDyke(o, R(o.id)); break;
      case 'village_gate': g = buildGate(o, colliders); break;
      case 'wall': g = buildWall(o, colliders); srcs.push({ seg: segInfo(o.from, o.to), off: o.thickness / 2 + 0.06, spread: 0.35 }); break;
      case 'brick_lane': srcs.push({ seg: segInfo(o.from, o.to), off: o.width / 2 + 0.22, spread: 0.6 }); g = buildLane(o); break;
      case 'earth_lane': g = buildLane(o); break;
      case 'well': g = buildWell(o, colliders); srcs.push({ cx: o.center[0], cy: o.center[1], r: o.radius + o.wall_thickness + 0.08, spread: 0.4 }); break;
      case 'tree_banyan': g = buildBanyan(o, R(o.id), colliders); srcs.push({ cx: o.center[0], cy: o.center[1], r: o.trunk_radius * 1.6, spread: 1.2 }); break;
      case 'bamboo_clump': g = buildBamboo(o, R(o.id), colliders, animated); srcs.push({ cx: o.center[0], cy: o.center[1], r: o.radius * 0.8, spread: 0.6 }); break;
      case 'bamboo_posts': g = buildPosts(o, R(o.id), colliders); break;
      case 'yard_gate': g = buildYardGate(o, colliders); break;
      case 'brick_yard': g = buildYard(o, R(o.id)); break;
      case 'water_jar': g = buildJar(o, colliders); break;
      default: break; // nội thất/nhà: module khác
    }
    if (g) group.add(g);
  }
  for (const o of grounds) group.add(buildGround(o, R(o.id), bump, avoid, srcs));
  shadowAll(group, true, true);
  group.traverse((m) => { if (m.userData.noCast) { m.castShadow = false; m.receiveShadow = true; } if (m.isInstancedMesh) m.instanceMatrix.needsUpdate = true; });
  return { group, colliders, animated };
}
