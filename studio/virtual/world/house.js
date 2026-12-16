import * as THREE from 'three';
import { toThree, headingToRotY, rng, mat, uvMeters, shadowAll, box, cyl, placeData } from './core.js';

// Nhà ba gian + cửa + nội thất + đèn dầu. Dữ liệu Z-up, three Y-up qua toThree.
const D2R = Math.PI / 180;
const V = (x, y, z) => toThree([x, y, z]);
const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const ZAX = new THREE.Vector3(0, 0, 1);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

function named(obj, id) { obj.name = id; obj.userData.id = id; return obj; }

// Hộp theo min/max DỮ LIỆU (x,y,z) → Mesh three
function bmm(parent, m, a, b, uvs = 1) {
  const g = new THREE.BoxGeometry(Math.abs(b[0] - a[0]), Math.abs(b[2] - a[2]), Math.abs(b[1] - a[1]));
  uvMeters(g, uvs);
  const me = new THREE.Mesh(g, m);
  me.position.copy(V((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2));
  parent.add(me);
  return me;
}
// Hộp theo tọa độ cục bộ THREE (w=x, h=y, d=z)
function lb(parent, m, w, h, d, x, y, z, uvs = 1) {
  const g = new THREE.BoxGeometry(w, h, d);
  uvMeters(g, uvs);
  const me = new THREE.Mesh(g, m);
  me.position.set(x, y, z);
  parent.add(me);
  return me;
}
// Trụ đứng theo dữ liệu: tại (x,y) từ z0 tới z1
function cz(parent, m, x, y, z0, z1, r0, r1 = r0, seg = 12) {
  const me = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, z1 - z0, seg), m);
  me.position.copy(V(x, y, (z0 + z1) / 2));
  parent.add(me);
  return me;
}
// Trụ cục bộ three (trục Y)
function lc(parent, m, r0, r1, h, x, y, z, seg = 12) {
  const me = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, h, seg), m);
  me.position.set(x, y, z);
  parent.add(me);
  return me;
}
// Dầm hộp giữa hai điểm three
function beam(parent, m, p0, p1, w, h) {
  const dir = p1.clone().sub(p0);
  const g = new THREE.BoxGeometry(w, h, dir.length());
  uvMeters(g, 1);
  const me = new THREE.Mesh(g, m);
  me.position.copy(p0).add(p1).multiplyScalar(0.5);
  me.quaternion.setFromUnitVectors(ZAX, dir.normalize());
  parent.add(me);
  return me;
}
// Ống cong (tay vịn, quai đèn)
function tube(parent, m, pts, r, seg = 20) {
  const me = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), seg, r, 6, false), m);
  parent.add(me);
  return me;
}
const cb = (id, x0, y0, x1, y1) => ({ id, kind: 'box', cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, hw: Math.abs(x1 - x0) / 2, hh: Math.abs(y1 - y0) / 2, rot: 0 });
const cc = (id, x, y, r) => ({ id, kind: 'circle', cx: x, cy: y, r });

// ---------------- NHÀ BA GIAN ----------------
function buildShell(H, Dd, colliders) {
  const id = H.id, g = named(new THREE.Group(), id);
  const FZ = H.floor_z, WH = H.wall_height, RH = H.ridge_height, T = 0.22, WT = FZ + WH;
  const [X0, Y0] = H.min, [X1, Y1] = H.max, RY = (Y0 + Y1) / 2;
  const EAVE_F = 16.6, EAVE_Z = 2.75, EAVE_B = Y1 + 0.6;
  const k = (RH - EAVE_Z) / (RY - EAVE_F);
  const roofZ = (y) => RH - k * Math.abs(y - RY); // mặt trên mái
  const UNDER = 0.1; // ngói 0.08 + ván 0.02
  const W = mat('lime_wall'), WD = mat('wood_dark'), WO = mat('wood'), ST = mat('stone');

  // Nền thềm + hiên + gạch lát trong
  bmm(g, mat('laterite'), [X0 - 0.5, Y0, 0], [X1 + 0.5, Y1 + 0.4, FZ]);
  bmm(g, mat('brick_yard'), [X0 - 0.5, 16.75, 0], [X1 + 0.5, Y0, 0.12]);
  bmm(g, mat('tile_floor'), [X0 + T, Y0 + T, FZ], [X1 - T, Y1 - T, FZ + 0.008], 0.4);

  // Vách dọc trục X có lỗ (z0/z1 tương đối FZ)
  function wallX(ya, yb, holes) {
    let cur = X0;
    for (const h of [...holes].sort((a, b) => a.cx - b.cx)) {
      const hx0 = h.cx - h.w / 2, hx1 = h.cx + h.w / 2;
      if (hx0 > cur) bmm(g, W, [cur, ya, FZ], [hx0, yb, WT]);
      if (h.z0 > 0) bmm(g, W, [hx0, ya, FZ], [hx1, yb, FZ + h.z0]);
      if (h.z1 < WH) bmm(g, W, [hx0, ya, FZ + h.z1], [hx1, yb, WT]);
      cur = hx1;
    }
    if (cur < X1) bmm(g, W, [cur, ya, FZ], [X1, yb, WT]);
  }
  // Khung cửa sổ + 5 song gỗ dọc
  function windowFrame(w, yc) {
    const z0 = FZ + w.sill, z1 = z0 + w.height, a = w.center_x - w.width / 2, b = w.center_x + w.width / 2, f = 0.06;
    bmm(g, WO, [a, yc - 0.13, z0], [a + f, yc + 0.13, z1]);
    bmm(g, WO, [b - f, yc - 0.13, z0], [b, yc + 0.13, z1]);
    bmm(g, WO, [a, yc - 0.13, z0], [b, yc + 0.13, z0 + f]);
    bmm(g, WO, [a, yc - 0.13, z1 - f], [b, yc + 0.13, z1]);
    const iw = w.width - 2 * f;
    for (let i = 1; i <= 5; i++) {
      const x = a + f + (i * iw) / 6;
      bmm(g, WO, [x - 0.0175, yc - 0.0175, z0 + f], [x + 0.0175, yc + 0.0175, z1 - f]);
    }
  }
  const dcx = H.door_opening.center_x;
  const dw = Dd ? Dd.clear_width : H.door_opening.width;
  const dh = Dd ? Dd.sill_height + Dd.clear_height + 0.1 : H.door_opening.height + 0.1;
  const holesF = [{ cx: dcx, w: dw + 0.2, z0: 0, z1: dh }], holesB = [];
  for (const w of H.windows || []) (w.wall === 'front' ? holesF : holesB).push({ cx: w.center_x, w: w.width, z0: w.sill, z1: w.sill + w.height });
  wallX(Y0, Y0 + T, holesF);
  wallX(Y1 - T, Y1, holesB);
  bmm(g, W, [X0, Y0 + T, FZ], [X0 + T, Y1 - T, WT]);
  bmm(g, W, [X1 - T, Y0 + T, FZ], [X1, Y1 - T, WT]);
  for (const w of H.windows || []) windowFrame(w, w.wall === 'front' ? Y0 + T / 2 : Y1 - T / 2);
  colliders.push(cb(id + '/wall_front_w', X0, Y0, dcx - dw / 2, Y0 + T), cb(id + '/wall_front_e', dcx + dw / 2, Y0, X1, Y0 + T),
    cb(id + '/wall_back', X0, Y1 - T, X1, Y1), cb(id + '/wall_w', X0, Y0, X0 + T, Y1), cb(id + '/wall_e', X1 - T, Y0, X1, Y1));

  // Hồi tam giác (ngũ giác) vôi kín: Extrude trong mặt (u=y, v=z), dày theo x
  function gable(x0) {
    const s = new THREE.Shape();
    s.moveTo(Y0, WT); s.lineTo(Y1, WT); s.lineTo(Y1, roofZ(Y1) - UNDER); s.lineTo(RY, RH - UNDER); s.lineTo(Y0, roofZ(Y0) - UNDER); s.closePath();
    const geo = new THREE.ExtrudeGeometry(s, { depth: T, bevelEnabled: false });
    // (u,v,w) → three (x0+w, v, -u): phép quay đúng (det=+1), pháp tuyến giữ nguyên
    geo.applyMatrix4(new THREE.Matrix4().set(0, 0, 1, x0, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 0, 1));
    uvMeters(geo, 1);
    g.add(new THREE.Mesh(geo, W));
  }
  gable(X0); gable(X1 - T);
  // Lá gió: bịt khe giữa đỉnh tường trước/sau và mặt dưới mái
  bmm(g, WD, [X0 + T, Y0 + 0.05, WT], [X1 - T, Y0 + 0.17, roofZ(Y0 + 0.17) - UNDER]);
  bmm(g, WD, [X0 + T, Y1 - 0.17, WT], [X1 - T, Y1 - 0.05, roofZ(Y1 - 0.17) - UNDER]);

  // Mái: hai tấm nghiêng (ngói + ván), rui dạng InstancedMesh
  function slope(y1) {
    const z1 = roofZ(y1), dy = y1 - RY;
    const a = dy < 0 ? Math.atan2(RH - z1, -dy) : -Math.atan2(RH - z1, dy);
    return { a, len: Math.hypot(dy, RH - z1), n: V3(0, Math.cos(a), Math.sin(a)), mid: V(0, (RY + y1) / 2, (RH + z1) / 2) };
  }
  function layer(s, below, th, width, m, uvs = 1) {
    const me = lb(g, m, width, th, s.len, 0, 0, 0, uvs);
    me.rotation.x = s.a;
    me.position.copy(s.mid).addScaledVector(s.n, -(below + th / 2));
    return me;
  }
  for (const s of [slope(EAVE_F), slope(EAVE_B)]) {
    layer(s, 0, 0.08, 9.4, mat('roof_tile'));
    layer(s, 0.08, 0.02, 9.3, WD);
    const n = 19, rg = new THREE.BoxGeometry(0.05, 0.04, s.len);
    uvMeters(rg, 1);
    const im = new THREE.InstancedMesh(rg, WD, n), d = new THREE.Object3D();
    for (let i = 0; i < n; i++) {
      d.rotation.set(s.a, 0, 0);
      d.position.copy(s.mid).addScaledVector(s.n, -(UNDER + 0.02));
      d.position.x = -4.5 + i * 0.5;
      d.updateMatrix(); im.setMatrixAt(i, d.matrix);
    }
    g.add(im);
  }
  // Bờ nóc + đầu nóc
  bmm(g, mat('roof_tile'), [-4.8, RY - 0.16, RH - 0.05], [4.8, RY + 0.16, RH + 0.22]);
  for (const sx of [-1, 1]) bmm(g, mat('roof_tile'), [sx * 4.8, RY - 0.12, RH + 0.15], [sx * 4.98, RY + 0.12, RH + 0.45]);
  // Xà nóc, hoành
  bmm(g, WD, [X0 - 0.4, RY - 0.08, RH - UNDER - 0.2], [X1 + 0.4, RY + 0.08, RH - UNDER]);
  for (const y of [17.0, 18.0, 19.0, 20.0, 22.0, 23.0, 24.0]) bmm(g, WD, [-4.6, y - 0.04, roofZ(y) - UNDER - 0.08], [4.6, y + 0.04, roofZ(y) - UNDER]);
  // Vì kèo tại x=±1.35 và sát hai hồi
  for (const x of [-3.7, -1.35, 1.35, 3.7]) {
    bmm(g, WD, [x - 0.07, Y0, WT], [x + 0.07, Y1, WT + 0.16]);
    beam(g, WD, V(x, Y0, roofZ(Y0) - 0.18), V(x, RY, RH - 0.18), 0.12, 0.14);
    beam(g, WD, V(x, RY, RH - 0.18), V(x, Y1, roofZ(Y1) - 0.18), 0.12, 0.14);
    bmm(g, WD, [x - 0.06, RY - 0.06, WT + 0.16], [x + 0.06, RY + 0.06, RH - 0.2]);
  }
  // Cột cái
  for (const x of [-1.35, 1.35]) for (const y of [19.6, 22.4]) {
    cz(g, ST, x, y, FZ, FZ + 0.06, 0.2, 0.18, 10);
    cz(g, WD, x, y, FZ + 0.06, roofZ(y) - 0.2, 0.13, 0.12);
    colliders.push(cc(`${id}/col_${x}_${y}`, x, y, 0.15));
  }
  // Hiên: tảng đá, cột, xà hiên, xà nách
  for (const [x, y] of H.columns) {
    cz(g, ST, x, y, 0.12, 0.22, 0.2, 0.17, 10);
    cz(g, WD, x, y, 0.22, 2.67, 0.12, 0.11);
    bmm(g, WD, [x - 0.05, y + 0.06, 2.68], [x + 0.05, Y0, 2.8]);
    colliders.push(cc(`${id}/porch_${x}`, x, y, 0.15));
  }
  bmm(g, WD, [X0 - 0.3, 16.84, 2.67], [X1 + 0.3, 16.96, 2.81]);
  // Phên tre gian bên (chỉ đoạn sau, không chắn lối cửa→bàn→ghế)
  for (const x of [-1.35, 1.35]) {
    bmm(g, mat('bamboo'), [x - 0.02, 22.53, FZ], [x + 0.02, Y1 - T, FZ + 1.8], 0.5);
    colliders.push(cb(`${id}/screen_${x}`, x - 0.03, 22.53, x + 0.03, Y1 - T));
  }
  return g;
}

// ---------------- CỬA BẢN LỀ ----------------
// Kiểm hướng mở: trả độ dịch y DỮ LIỆU của mép tự do sau khi xoay pivot.rotation.y = s*sw*deg.
// Quay quanh Y three: z' = -x·sinθ (x = s·cw/2). y_dữ_liệu = -z'.
// Kết quả: west(s=1), inward(sw=1), 90° → +cw/2 = +0.625 (đi về +Y = vào trong) ✔.
function swingCheck(s, sw, deg, cw) {
  const a = s * sw * deg * D2R, x = s * cw / 2;
  return -(-x * Math.sin(a));
}

function buildDoor(Dd) {
  const id = Dd.id, g = named(new THREE.Group(), id);
  const cw = Dd.clear_width, ch = Dd.clear_height, th = Dd.thickness, sill = Dd.sill_height;
  const [tx, ty, tz] = Dd.threshold, yc = ty + 0.11; // giữa chiều dày vách
  const s = Dd.hinge_side === 'east' ? -1 : 1, sw = Dd.swing === 'outward' ? -1 : 1;
  const WD = mat('wood_dark'), WO = mat('wood');
  if (swingCheck(s, sw, 90, cw) * sw <= 0) console.warn('DOOR_01: sai hướng mở');
  // Khung + ngưỡng (cửa giả định heading 0, nằm trên vách trước)
  const ztop = tz + sill + ch;
  bmm(g, WD, [tx - cw / 2 - 0.1, yc - 0.08, tz], [tx - cw / 2, yc + 0.08, ztop + 0.1]);
  bmm(g, WD, [tx + cw / 2, yc - 0.08, tz], [tx + cw / 2 + 0.1, yc + 0.08, ztop + 0.1]);
  bmm(g, WD, [tx - cw / 2 - 0.1, yc - 0.08, ztop], [tx + cw / 2 + 0.1, yc + 0.08, ztop + 0.1]);
  bmm(g, WO, [tx - cw / 2, yc - 0.08, tz], [tx + cw / 2, yc + 0.08, tz + sill]);
  // Pivot tại bản lề
  const px = tx - s * cw / 2, pz = tz + sill;
  const pivot = new THREE.Group();
  pivot.name = id + '_pivot';
  pivot.position.copy(V(px, yc, pz));
  g.add(pivot);
  const leaf = new THREE.Group();
  leaf.name = id + '_leaf';
  leaf.position.x = s * cw / 2;
  pivot.add(leaf);
  const lh = ch - 0.02, bw = cw / 5, battens = [0.25, 1.45, lh - 0.2];
  for (let i = 0; i < 5; i++) lb(leaf, WO, bw - 0.004, lh, th, -cw / 2 + bw * (i + 0.5), lh / 2, 0);
  for (const hy of battens) lb(leaf, WO, cw - 0.08, 0.1, 0.025, 0, hy, -(th / 2 + 0.0125)); // nẹp mặt trong
  const ng = new THREE.CylinderGeometry(0.008, 0.008, 0.006, 6).rotateX(Math.PI / 2);
  const nails = new THREE.InstancedMesh(ng, new THREE.MeshStandardMaterial({ color: '#2b2a28', metalness: 0.6, roughness: 0.6 }), 15);
  const dm = new THREE.Object3D();
  let ni = 0;
  for (const hy of battens) for (let i = 0; i < 5; i++) {
    dm.position.set(-cw / 2 + bw * (i + 0.5), hy, th / 2 + 0.003); dm.updateMatrix(); nails.setMatrixAt(ni++, dm.matrix);
  }
  leaf.add(nails);
  // Then nâng: thanh ngang 0.5 m mặt ngoài + mặt trong, gắn theo cánh
  const L = Dd.latch, lx = L.x - px, lz = L.z - sill, oz = th / 2 + 0.03;
  function bar(z) {
    const b = new THREE.Group();
    b.position.set(lx, lz, z);
    lb(b, WD, 0.5, 0.05, 0.04, 0, 0, 0);
    pivot.add(b);
    return b;
  }
  const latchBar = bar(oz), latchIn = bar(-oz);
  latchBar.name = id + '_latch';
  const lo = Dd.anchors.latch_outside;
  const hz = -(lo[1] - yc) - oz; // độ nhô tay nắm ra ngoài
  lc(latchBar, WD, 0.015, 0.015, Math.max(0.02, hz), 0, 0, Math.max(0.02, hz) / 2).rotation.x = Math.PI / 2;
  const latchMark = new THREE.Object3D();
  latchMark.position.set(lo[0] - px - lx, lo[2] - pz - lz, hz);
  latchBar.add(latchMark);
  const pp = Dd.anchors.push_point, pushMark = new THREE.Object3D();
  pushMark.position.set(pp[0] - px, pp[2] - pz, -(pp[1] - yc));
  pivot.add(pushMark);

  const st = { openDeg: 0, latched: true, lift01: 0 };
  const api = {
    group: g, pivot, leaf, latchBar,
    set(openDeg, latched, lift01) {
      st.openDeg = clamp(openDeg ?? st.openDeg, 0, Dd.max_open_deg);
      st.latched = latched ?? st.latched;
      st.lift01 = clamp(lift01 ?? (st.latched ? 0 : 1), 0, 1);
      pivot.rotation.y = s * sw * st.openDeg * D2R; // dương = vào trong (xem swingCheck)
      for (const b of [latchBar, latchIn]) {
        b.position.y = lz + L.lift_m * st.lift01;
        b.rotation.z = 8 * D2R * st.lift01;
      }
    },
    collider() {
      const t = st.openDeg * D2R, dx = s * Math.cos(t), dy = sw * Math.sin(t);
      return { id, kind: 'box', cx: px + dx * cw / 2, cy: yc + dy * cw / 2, hw: cw / 2, hh: th / 2 + 0.01, rot: Math.atan2(dy, dx) };
    },
    latchWorld() { latchMark.updateWorldMatrix(true, false); return latchMark.getWorldPosition(new THREE.Vector3()); },
    pushWorld() { pushMark.updateWorldMatrix(true, false); return pushMark.getWorldPosition(new THREE.Vector3()); },
    state() { return { ...st }; },
  };
  const sd = Dd.state_default || {};
  api.set(sd.open_deg ?? 0, sd.latched ?? true);
  return api;
}

// ---------------- NỘI THẤT ----------------
function buildTable(o, colliders) {
  const g = named(new THREE.Group(), o.id), W = mat(o.material || 'wood');
  const [cx, cy, z0] = o.center, [sx, sy] = o.size, top = o.top_z;
  const x0 = cx - sx / 2, x1 = cx + sx / 2, y0 = cy - sy / 2, y1 = cy + sy / 2, i = 0.05;
  bmm(g, W, [x0, y0, top - 0.05], [x1, y1, top]);
  for (const x of [x0 + i, x1 - i - 0.06]) for (const y of [y0 + i, y1 - i - 0.06]) bmm(g, W, [x, y, z0], [x + 0.06, y + 0.06, top - 0.05]);
  bmm(g, W, [x0 + i, y0 + i, top - 0.13], [x1 - i, y0 + i + 0.025, top - 0.05]);
  bmm(g, W, [x0 + i, y1 - i - 0.025, top - 0.13], [x1 - i, y1 - i, top - 0.05]);
  for (const y of [y0 + i + 0.02, y1 - i - 0.04]) bmm(g, W, [x0 + i, y, z0 + 0.15], [x1 - i, y + 0.03, z0 + 0.19]);
  bmm(g, W, [cx - 0.015, y0 + i, z0 + 0.15], [cx + 0.015, y1 - i, z0 + 0.19]);
  colliders.push(cb(o.id, x0, y0, x1, y1));
  return g;
}

function buildChair(o, colliders) {
  // Ghế đặt tại center; mặt ngồi hướng về -Y cục bộ (khớp anchors.front), lưng tựa phía +Y cục bộ.
  const g = named(new THREE.Group(), o.id), R = mat(o.material || 'rattan');
  const R2 = R.clone(); R2.side = THREE.DoubleSide;
  g.position.copy(toThree(o.center));
  g.rotation.y = headingToRotY(o.heading || 0);
  lb(g, R, 0.5, 0.06, 0.5, 0, 0.42, 0.02, 0.3);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) tube(g, R, [V3(sx * 0.21, 0.4, sz * 0.21), V3(sx * 0.25, 0, sz * 0.26)], 0.02, 2);
  for (const sx of [-1, 1]) tube(g, R, [V3(sx * 0.22, 0.12, -0.24), V3(sx * 0.22, 0.12, 0.24)], 0.012, 2);
  const back = new THREE.Mesh(new THREE.CylinderGeometry(0.33, 0.3, 0.5, 16, 1, true, Math.PI - 1.05, 2.1), R2);
  back.position.set(0, 0.72, 0.06);
  g.add(back);
  const rim = [];
  for (let t = -1; t <= 1.001; t += 0.25) { const a = Math.PI + t * 1.05; rim.push(V3(0.33 * Math.sin(a), 0.97, 0.06 + 0.33 * Math.cos(a))); }
  tube(g, R, rim, 0.02, 24);
  for (const sx of [-1, 1]) tube(g, R, [V3(sx * 0.24, 0.42, 0.24), V3(sx * 0.27, 0.62, 0.18), V3(sx * 0.28, 0.66, 0.0), V3(sx * 0.26, 0.68, -0.08)], 0.022, 16);
  colliders.push(cc(o.id, o.center[0], o.center[1], 0.38));
  return g;
}

function buildAltar(o, colliders) {
  const g = named(new THREE.Group(), o.id), W = mat(o.material || 'wood_dark');
  const [cx, cy, z0] = o.center, [sx, sy] = o.size, top = z0 + o.height;
  const x0 = cx - sx / 2, x1 = cx + sx / 2, y0 = cy - sy / 2, y1 = cy + sy / 2;
  bmm(g, W, [x0 + 0.04, y0 + 0.04, z0], [x1 - 0.04, y1 - 0.04, z0 + 0.08]);
  bmm(g, W, [x0 + 0.02, y0 + 0.02, z0 + 0.08], [x1 - 0.02, y1, top - 0.05]);
  bmm(g, W, [x0 - 0.03, y0 - 0.03, top - 0.05], [x1 + 0.03, y1, top]);
  for (const s of [-1, 1]) bmm(g, mat('wood'), [cx + s * 0.05, y0 + 0.005, z0 + 0.2], [cx + s * (sx / 2 - 0.12), y0 + 0.02, top - 0.2]);
  const brass = new THREE.MeshStandardMaterial({ color: '#b08a3e', metalness: 0.8, roughness: 0.35 });
  const porc = new THREE.MeshStandardMaterial({ color: '#e9e6dc', roughness: 0.3 });
  const candle = new THREE.MeshStandardMaterial({ color: '#efe7d2', roughness: 0.6 });
  const fruit = new THREE.MeshStandardMaterial({ color: '#d08a2a', roughness: 0.55 });
  // Bát hương + chân hương
  cz(g, porc, cx, cy, top, top + 0.11, 0.07, 0.09, 16);
  cz(g, mat('earth'), cx, cy, top + 0.105, top + 0.112, 0.085, 0.085, 16);
  const red = new THREE.MeshStandardMaterial({ color: '#7a2a1e', roughness: 0.8 });
  for (let i = 0; i < 5; i++) cz(g, red, cx - 0.04 + i * 0.02, cy, top + 0.11, top + 0.3, 0.0025, 0.0025, 4);
  // Đôi đèn nến (không phát sáng)
  for (const s of [-1, 1]) {
    const x = cx + s * 0.62;
    cz(g, brass, x, cy, top, top + 0.02, 0.05, 0.045, 12);
    cz(g, brass, x, cy, top + 0.02, top + 0.22, 0.012, 0.012, 8);
    cz(g, brass, x, cy, top + 0.22, top + 0.24, 0.02, 0.03, 12);
    cz(g, candle, x, cy, top + 0.24, top + 0.32, 0.012, 0.012, 8);
  }
  // Mâm bồng + quả
  const fg = new THREE.SphereGeometry(0.035, 8, 6);
  for (const s of [-1, 1]) {
    const x = cx + s * 0.32;
    cz(g, brass, x, cy, top, top + 0.02, 0.07, 0.06, 12);
    cz(g, brass, x, cy, top + 0.02, top + 0.14, 0.022, 0.022, 8);
    cz(g, brass, x, cy, top + 0.14, top + 0.16, 0.12, 0.14, 16);
    for (let i = 0; i < 4; i++) {
      const f = new THREE.Mesh(fg, fruit), a = i * Math.PI / 2;
      f.position.copy(V(x + 0.055 * Math.cos(a), cy + 0.055 * Math.sin(a), top + 0.19));
      g.add(f);
    }
  }
  colliders.push(cb(o.id, x0 - 0.03, y0 - 0.03, x1 + 0.03, y1));
  return g;
}

function buildBed(o, colliders) {
  const g = named(new THREE.Group(), o.id), W = mat(o.material || 'wood');
  const [cx, cy, z0] = o.center, [sx, sy] = o.size, top = z0 + o.height;
  const x0 = cx - sx / 2, y0 = cy - sy / 2, y1 = cy + sy / 2;
  for (const s of [-1, 1]) bmm(g, mat('wood_dark'), [cx + s * 0.55 - 0.09, y0 + 0.08, z0], [cx + s * 0.55 + 0.09, y1 - 0.08, top - 0.08]);
  for (let i = 0; i < 4; i++) {
    const a = x0 + i * (sx / 4);
    bmm(g, W, [a + 0.004, y0, top - 0.08], [a + sx / 4 - 0.004, y1, top]);
  }
  colliders.push(cb(o.id, x0, y0, x0 + sx, y1));
  return g;
}

// ---------------- ĐÈN DẦU ----------------
function buildLamp(P) {
  const g = named(new THREE.Group(), P.id);
  const tin = new THREE.MeshStandardMaterial({ color: '#8c8f91', metalness: 0.7, roughness: 0.45 });
  const brass = new THREE.MeshStandardMaterial({ color: '#b08a3e', metalness: 0.8, roughness: 0.35 });
  const steel = new THREE.MeshStandardMaterial({ color: '#4a4d50', metalness: 0.8, roughness: 0.5 });
  const amber = new THREE.MeshStandardMaterial({ color: '#c8862a', transparent: true, opacity: 0.55, roughness: 0.1 });
  const glass = new THREE.MeshStandardMaterial({ color: '#f2efe6', transparent: true, opacity: 0.25, depthWrite: false, roughness: 0.05, side: THREE.DoubleSide });
  lc(g, tin, 0.065, 0.055, 0.018, 0, 0.009, 0, 20);
  const font = new THREE.Mesh(new THREE.SphereGeometry(0.055, 18, 12), amber);
  font.scale.y = 0.7; font.position.y = 0.06; g.add(font);
  lc(g, brass, 0.026, 0.022, 0.03, 0, 0.11, 0, 14);
  lc(g, brass, 0.03, 0.03, 0.03, 0, 0.14, 0, 16);
  const chim = new THREE.Mesh(new THREE.LatheGeometry([
    new THREE.Vector2(0.028, 0.155), new THREE.Vector2(0.036, 0.17), new THREE.Vector2(0.045, 0.2),
    new THREE.Vector2(0.04, 0.225), new THREE.Vector2(0.026, 0.245), new THREE.Vector2(0.024, 0.26)], 20), glass);
  chim.renderOrder = 2; g.add(chim);
  const flame = new THREE.Mesh(new THREE.LatheGeometry([
    new THREE.Vector2(0, 0), new THREE.Vector2(0.005, 0.006), new THREE.Vector2(0.006, 0.011),
    new THREE.Vector2(0.004, 0.02), new THREE.Vector2(0, 0.032)], 10),
    new THREE.MeshBasicMaterial({ color: '#ffc061', toneMapped: false }));
  flame.position.y = 0.185; flame.name = P.id + '_flame'; g.add(flame);
  const hp = [[-0.062, 0.02], [-0.07, 0.12], [-0.06, 0.22], [-0.03, 0.265], [0, 0.272], [0.03, 0.265], [0.06, 0.22], [0.07, 0.12], [0.062, 0.02]];
  tube(g, steel, hp.map(([x, y]) => V3(x, y, 0)), 0.0028, 40);
  const Lc = P.light || {};
  const base = Lc.intensity ?? 6, flick = Lc.flicker ?? 0.08;
  const light = new THREE.PointLight(Lc.color || '#ffb35c', base, Lc.distance ?? 7.5, 2);
  light.position.set(0, 0.205, 0);
  light.castShadow = true;
  light.shadow.mapSize.set(512, 512);
  light.shadow.bias = -0.002;
  light.shadow.camera.near = 0.02;
  light.shadow.camera.far = Lc.distance ?? 7.5;
  g.add(light);
  // Kính/quai không đổ bóng (đèn nằm bên trong)
  g.traverse((m) => { if (m.isMesh) { m.castShadow = false; m.receiveShadow = false; } });
  let lit = true, cur = base;
  return {
    group: g, light, flame, grip: toThree(P.grip || [0, 0, 0.27]),
    isLit: () => lit,
    setLit(b) { lit = !!b; light.intensity = lit ? cur : 0; flame.visible = lit; }, // không ẩn light → tránh biên dịch lại shader
    setFrame(frame) {
      const f = frame | 0, r = rng(`${P.id}:flicker:${f}`)();
      const k = 1 + flick * (0.6 * Math.sin(f * 0.9) + 0.4 * Math.sin(f * 2.3 + 1.7)) + (r - 0.5) * 0.03;
      cur = base * k;
      light.intensity = lit ? cur : 0;
      flame.scale.set(1 / Math.sqrt(k), k, 1 / Math.sqrt(k));
    },
  };
}

// ---------------- XUẤT ----------------
export function buildHouse(set) {
  const group = new THREE.Group();
  group.name = 'HOUSE_MODULE';
  const colliders = [];
  const first = (t) => set.objects.find((o) => o.type === t);
  const H = first('house_three_bay'), Dd = first('door_hinged');
  if (H) group.add(buildShell(H, Dd, colliders));
  let door = null;
  if (Dd) { door = buildDoor(Dd); group.add(door.group); } // collider cửa động: gọi door.collider()
  const t = first('table'), c = first('chair_rattan'), a = first('altar_cabinet'), b = first('plank_bed');
  if (t) group.add(buildTable(t, colliders));
  if (c) group.add(buildChair(c, colliders));
  if (a) group.add(buildAltar(a, colliders));
  if (b) group.add(buildBed(b, colliders));
  shadowAll(group, true, true);

  let lamp = null;
  const P = (set.props || []).find((p) => p.type === 'oil_lamp');
  if (P) {
    lamp = buildLamp(P);
    const [oid, an] = String(P.default_location || '').split('.');
    const o = set.objects.find((x) => x.id === oid);
    const p = o && o.anchors && o.anchors[an];
    if (p) lamp.group.position.copy(toThree(p));
    lamp.setFrame(0);
    group.add(lamp.group);
  }

  const FZ = H ? H.floor_z : 0.15;
  const [X0, Y0] = H ? H.min : [-4, 18], [X1, Y1] = H ? H.max : [4, 24];
  function floorHeight(x, y) {
    if (x >= X0 && x <= X1 && y >= Y0 && y <= Y1) return FZ;
    if (x >= X0 - 0.5 && x <= X1 + 0.5 && y >= 16.75 && y < Y0) return 0.12;
    if (x >= X0 - 0.5 && x <= X1 + 0.5 && y >= Y0 && y <= Y1 + 0.4) return FZ; // thềm quanh nhà
    return null;
  }
  return { group, colliders, door, lamp, floorHeight };
}
