import * as THREE from 'three';

// ============================================================================
// props.js — Thư viện đạo cụ phim dựng thủ tục (phim ma / dân gian Việt Nam)
// - Three.js r170, chạy CPU (SwiftShader): mỗi đạo cụ ≤ 3000 tam giác.
// - Tất định: mọi ngẫu nhiên đi qua rng(seed) (mulberry32), không Math.random.
// - Gốc mỗi đạo cụ = điểm tựa đáy; Y lên; đơn vị mét.
// ============================================================================

export const PROP_KINDS = [
  'non_la', 'quat_nan', 'gach_rong', 'nen',
  'khan_tang', 'bat_huong', 'gay_tre', 'guong_dong',
];

// ---------------------------------------------------------------------------
// Tiện ích chung
// ---------------------------------------------------------------------------

/** Bộ sinh số giả ngẫu nhiên mulberry32, trả hàm () => [0,1). */
export function rng(seed) {
  let a = (seed >>> 0) || 0x9e3779b9;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Băm chuỗi thành số nguyên 32-bit (FNV-1a) để làm seed mặc định. */
function hashStr(str) {
  let h = 0x811c9dc5;
  const s = String(str);
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** Vật liệu chuẩn gọn. */
function mat(color, roughness = 0.8, metalness = 0, extra = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness, metalness, ...extra });
}

/** Làm tối / sáng một màu theo hệ số. */
function shade(color, k) {
  const c = new THREE.Color(color);
  c.r = Math.min(1, c.r * k);
  c.g = Math.min(1, c.g * k);
  c.b = Math.min(1, c.b * k);
  return c;
}

/** Tạo canvas (DOM hoặc OffscreenCanvas); trả null nếu môi trường không có. */
function makeCanvas(w, h) {
  if (typeof document !== 'undefined' && document.createElement) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    return c;
  }
  if (typeof OffscreenCanvas !== 'undefined') return new OffscreenCanvas(w, h);
  return null;
}

/** Tạo CanvasTexture nhỏ (≤256px) bằng hàm vẽ; null nếu không có canvas. */
function canvasTex(w, h, draw) {
  const c = makeCanvas(w, h);
  if (!c) return null;
  const g = c.getContext('2d');
  if (!g) return null;
  draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.needsUpdate = true;
  return t;
}

/** Bật đổ bóng / nhận bóng cho mọi mesh (trừ mesh đánh dấu noShadow). */
function finalize(group) {
  group.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = !o.userData.noShadow;
      o.receiveShadow = true;
    }
  });
}

function addMesh(parent, geo, material, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z);
  parent.add(m);
  return m;
}

// ---------------------------------------------------------------------------
// 1. Nón lá
// ---------------------------------------------------------------------------
function buildNonLa({ group, color }) {
  const R = 0.2, H = 0.17;
  const base = color || '#d9c99a';
  const leaf = mat(base, 0.85, 0, { side: THREE.DoubleSide });
  const nanMat = mat(shade(base, 0.8), 0.9);

  // Thân nón: hình nón hở đáy, đỉnh nhọn ở trên, vành đáy tại y=0
  const cone = new THREE.ConeGeometry(R, H, 32, 1, true);
  cone.translate(0, H / 2, 0);
  addMesh(group, cone, leaf);

  // 16 vòng nan mảnh (gờ tối hơn nhẹ), số đoạn giảm dần về phía đỉnh
  for (let i = 0; i < 16; i++) {
    const h = (H * (i + 0.6)) / 17;
    const r = R * (1 - h / H) + 0.0008;
    const seg = Math.max(8, Math.round((24 * r) / R));
    const tor = new THREE.TorusGeometry(r, 0.0013, 3, seg);
    tor.rotateX(Math.PI / 2);
    addMesh(group, tor, nanMat, 0, h, 0);
  }

  // Vành nón dày hơn
  const rim = new THREE.TorusGeometry(R, 0.003, 4, 32);
  rim.rotateX(Math.PI / 2);
  addMesh(group, rim, nanMat, 0, 0.003, 0);

  // Quai vải trắng mỏng: đường cong võng từ hai bên vành vào trong lòng nón
  const quaiMat = mat('#f4f2ec', 0.95, 0, { side: THREE.DoubleSide });
  const curve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-0.15, 0.035, 0),
    new THREE.Vector3(-0.09, 0.006, 0.05),
    new THREE.Vector3(0, 0.004, 0.075),
    new THREE.Vector3(0.09, 0.006, 0.05),
    new THREE.Vector3(0.15, 0.035, 0),
  ]);
  const quai = new THREE.TubeGeometry(curve, 24, 0.003, 3, false);
  const qm = addMesh(group, quai, quaiMat);
  qm.scale.set(1, 1, 1);

  return { grip: new THREE.Vector3(0.19, 0.0, 0) };
}

// ---------------------------------------------------------------------------
// 2. Quạt nan
// ---------------------------------------------------------------------------
function paperTexture(r) {
  return canvasTex(256, 128, (g, w, h) => {
    g.fillStyle = '#e6d6a4';
    g.fillRect(0, 0, w, h);
    // Thớ giấy dó
    for (let i = 0; i < 420; i++) {
      const x = r() * w, y = r() * h, l = 3 + r() * 10, a = r() * Math.PI;
      g.strokeStyle = r() < 0.5 ? 'rgba(120,95,50,0.10)' : 'rgba(255,250,230,0.12)';
      g.lineWidth = 0.6;
      g.beginPath();
      g.moveTo(x, y);
      g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l);
      g.stroke();
    }
    // Ố vàng loang
    for (let i = 0; i < 10; i++) {
      g.fillStyle = `rgba(170,130,60,${0.05 + r() * 0.08})`;
      g.beginPath();
      g.arc(r() * w, r() * h, 8 + r() * 30, 0, Math.PI * 2);
      g.fill();
    }
    // Vệt mực đậm mờ
    g.lineCap = 'round';
    for (let i = 0; i < 7; i++) {
      g.strokeStyle = `rgba(35,25,18,${0.25 + r() * 0.3})`;
      g.lineWidth = 2 + r() * 8;
      g.beginPath();
      const x0 = r() * w, y0 = r() * h;
      g.moveTo(x0, y0);
      g.bezierCurveTo(x0 + (r() - 0.5) * 80, y0 + (r() - 0.5) * 60,
        x0 + (r() - 0.5) * 80, y0 + (r() - 0.5) * 60,
        x0 + (r() - 0.5) * 120, y0 + (r() - 0.5) * 50);
      g.stroke();
    }
    for (let i = 0; i < 6; i++) {
      g.fillStyle = `rgba(30,22,15,${0.12 + r() * 0.2})`;
      g.beginPath();
      g.arc(r() * w, r() * h, 1.5 + r() * 5, 0, Math.PI * 2);
      g.fill();
    }
  });
}

function buildQuatNan({ group, r, color }) {
  const N = 14, R = 0.26, R0 = 0.09, MAX = (150 * Math.PI) / 180;
  const ribMat = mat(color || '#b08850', 0.7);
  const ribGeo = new THREE.BoxGeometry(0.008, 0.27, 0.002);
  ribGeo.translate(0, 0.125, 0); // nan từ -0.01 đến 0.26 quanh chốt

  const ribs = [];
  for (let i = 0; i < N; i++) {
    const m = addMesh(group, ribGeo, ribMat, 0, 0, i % 2 ? -0.0012 : 0);
    ribs.push(m);
  }

  // Mặt giấy: hình quạt (sector) tự dựng, UV u theo góc, v theo bán kính
  const SEG = 28;
  const pos = new Float32Array((SEG + 1) * 2 * 3);
  const nor = new Float32Array((SEG + 1) * 2 * 3);
  const uv = new Float32Array((SEG + 1) * 2 * 2);
  const idx = [];
  for (let i = 0; i <= SEG; i++) {
    nor[i * 6 + 2] = 1;
    nor[i * 6 + 5] = 1;
    uv[i * 4] = i / SEG; uv[i * 4 + 1] = 0;
    uv[i * 4 + 2] = i / SEG; uv[i * 4 + 3] = 1;
    if (i < SEG) {
      const a = i * 2, b = a + 1, c = a + 2, d = a + 3;
      idx.push(a, c, b, b, c, d);
    }
  }
  const paperGeo = new THREE.BufferGeometry();
  paperGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  paperGeo.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  paperGeo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  paperGeo.setIndex(idx);
  const tex = paperTexture(r);
  const paperMat = mat(tex ? '#ffffff' : '#e6d6a4', 0.92, 0, { side: THREE.DoubleSide, map: tex });
  addMesh(group, paperGeo, paperMat);

  // Chốt quạt
  const rivet = new THREE.CylinderGeometry(0.006, 0.006, 0.007, 10);
  rivet.rotateX(Math.PI / 2);
  addMesh(group, rivet, mat('#5a4630', 0.5, 0.3));

  function setOpen(open) {
    const o = THREE.MathUtils.clamp(open, 0, 1);
    const spread = o * MAX;
    // Góc đo từ trục +Y, quay quanh Z
    for (let i = 0; i < N; i++) ribs[i].rotation.z = -spread / 2 + (spread * i) / (N - 1);
    for (let i = 0; i <= SEG; i++) {
      const a = -spread / 2 + (spread * i) / SEG;
      const sx = -Math.sin(a), cy = Math.cos(a);
      pos[i * 6] = sx * R0; pos[i * 6 + 1] = cy * R0; pos[i * 6 + 2] = 0.0012;
      pos[i * 6 + 3] = sx * R; pos[i * 6 + 4] = cy * R; pos[i * 6 + 5] = 0.0012;
    }
    paperGeo.attributes.position.needsUpdate = true;
    paperGeo.computeBoundingSphere();
    paperGeo.computeBoundingBox();
  }
  setOpen(1);

  return {
    grip: new THREE.Vector3(0, 0.02, 0),
    setState(st) {
      if (typeof st.open === 'number') setOpen(st.open);
    },
  };
}

// ---------------------------------------------------------------------------
// 3. Gạch rỗng (4 lỗ)
// ---------------------------------------------------------------------------
function buildGachRong({ group, r, color }) {
  const L = 0.22, W = 0.105, H = 0.06, b = 0.003;
  // Lỗ: rộng 0.035 theo Z; chiều cao 0.06 không đủ chứa 2 lỗ 0.035 nên
  // lỗ được co theo Y còn 0.018 (lưới 2×2, thành giữa ≈ 0.008).
  const hw = 0.035, hh = 0.018;
  const wallZ = (W - 2 * hw) / 3, wallY = (H - 2 * hh) / 3;

  const shape = new THREE.Shape();
  shape.moveTo(-W / 2 + b, b);
  shape.lineTo(W / 2 - b, b);
  shape.lineTo(W / 2 - b, H - b);
  shape.lineTo(-W / 2 + b, H - b);
  shape.closePath();

  const zc = [-W / 2 + wallZ + hw / 2, W / 2 - wallZ - hw / 2];
  const yc = [wallY + hh / 2, H - wallY - hh / 2];
  for (const cz of zc) {
    for (const cy of yc) {
      // Vát làm lỗ hẹp lại b nên nới lỗ ra b mỗi cạnh
      const x0 = cz - hw / 2 - b, x1 = cz + hw / 2 + b;
      const y0 = cy - hh / 2 - b, y1 = cy + hh / 2 + b;
      const hole = new THREE.Path();
      hole.moveTo(x0, y0);
      hole.lineTo(x0, y1);
      hole.lineTo(x1, y1);
      hole.lineTo(x1, y0);
      hole.closePath();
      shape.holes.push(hole);
    }
  }

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: L - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b,
    bevelOffset: 0, bevelSegments: 1, curveSegments: 1,
  });
  geo.rotateY(Math.PI / 2); // trục đùn Z → X: lỗ xuyên theo X
  geo.computeBoundingBox();
  const bb = geo.boundingBox;
  geo.translate(-(bb.min.x + bb.max.x) / 2, -bb.min.y, -(bb.min.z + bb.max.z) / 2);
  geo.computeVertexNormals();

  // Màu đỏ gạch biến thiên theo seed + loang theo vị trí (liền mạch)
  const baseC = new THREE.Color();
  if (color) baseC.set(color);
  else baseC.setHSL(0.025 + r() * 0.025, 0.55 + r() * 0.12, 0.32 + r() * 0.08);
  const p1 = r() * 10, p2 = r() * 10, p3 = r() * 10;
  const P = geo.attributes.position;
  const cols = new Float32Array(P.count * 3);
  for (let i = 0; i < P.count; i++) {
    const x = P.getX(i), y = P.getY(i), z = P.getZ(i);
    const n = 0.5 * Math.sin(x * 61 + p1) * Math.sin(z * 83 + p2)
      + 0.5 * Math.sin(y * 97 + x * 37 + p3);
    const k = 1 + 0.12 * n;
    cols[i * 3] = Math.min(1, baseC.r * k);
    cols[i * 3 + 1] = Math.min(1, baseC.g * k);
    cols[i * 3 + 2] = Math.min(1, baseC.b * k);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
  addMesh(group, geo, mat('#ffffff', 0.95, 0, { vertexColors: true }));

  return { grip: new THREE.Vector3(0, 0.03, 0) };
}

// ---------------------------------------------------------------------------
// 4. Nến trên đĩa sứ
// ---------------------------------------------------------------------------
function buildNen({ group, color }) {
  const dishPts = [
    [0, 0], [0.03, 0], [0.032, 0.002], [0.028, 0.004], [0.036, 0.006],
    [0.04, 0.011], [0.039, 0.012], [0.034, 0.009], [0, 0.007],
  ].map(([x, y]) => new THREE.Vector2(x, y));
  addMesh(group, new THREE.LatheGeometry(dishPts, 24), mat('#f1efe8', 0.3));

  const H = 0.12, base = 0.007;
  const candle = new THREE.CylinderGeometry(0.012, 0.012, H, 16);
  candle.translate(0, base + H / 2, 0);
  addMesh(group, candle, mat(color || '#efe6cf', 0.55));

  const top = base + H;
  const wick = new THREE.CylinderGeometry(0.0008, 0.0008, 0.01, 5);
  wick.translate(0, top + 0.005, 0);
  addMesh(group, wick, mat('#1a1410', 0.9));

  // Ngọn lửa hình giọt (không đổ bóng để không che đèn bên trong)
  const fh = 0.03, fpts = [];
  for (let i = 0; i <= 8; i++) {
    const s = i / 8;
    fpts.push(new THREE.Vector2(0.0065 * Math.sin(Math.PI * s) * Math.pow(1 - s, 0.6) + (i === 0 || i === 8 ? 0 : 0.0005), s * fh));
  }
  const flameGeo = new THREE.LatheGeometry(fpts, 10);
  flameGeo.translate(0, top + 0.004, 0);
  const flame = addMesh(group, flameGeo, new THREE.MeshBasicMaterial({ color: '#ffb347' }));
  flame.userData.noShadow = true;

  const light = new THREE.PointLight(0xffb060, 0.6, 3, 2);
  light.castShadow = false;
  light.position.set(0, top + 0.015, 0);
  group.add(light);

  function setLit(on) {
    flame.visible = !!on;
    light.visible = !!on;
  }
  setLit(true);

  return {
    grip: new THREE.Vector3(0, 0.01, 0),
    setState(st) {
      if (typeof st.lit === 'boolean') setLit(st.lit);
    },
  };
}

// ---------------------------------------------------------------------------
// 5. Khăn tang gấp
// ---------------------------------------------------------------------------
function buildKhanTang({ group, r, color }) {
  const geo = new THREE.BoxGeometry(0.3, 0.01, 0.2, 24, 1, 16);
  geo.translate(0, 0.005, 0);
  const k1 = 30 + r() * 25, k2 = 25 + r() * 25, p1 = r() * 6.28, p2 = r() * 6.28;
  const c1 = 0.045 + r() * 0.01, c2 = -0.045 - r() * 0.01;
  // Độ nâng d(x,z) ≥ 0, là hàm của vị trí nên các đỉnh trùng vẫn liền nhau
  const d = (x, z) =>
    0.0015 * (1 + Math.sin(k1 * x + p1) * Math.cos(k2 * z + p2))
    + 0.004 * Math.exp(-(((x - c1) / 0.012) ** 2))
    + 0.004 * Math.exp(-(((x - c2) / 0.012) ** 2))
    + 0.0025 * Math.exp(-((z / 0.015) ** 2)) * (0.5 + 0.5 * Math.cos(x * 20 + p1));
  const P = geo.attributes.position;
  for (let i = 0; i < P.count; i++) {
    const x = P.getX(i), z = P.getZ(i);
    P.setY(i, P.getY(i) + d(x, z));
  }
  geo.computeVertexNormals();
  addMesh(group, geo, mat(color || '#f2f0ea', 0.95));
  return { grip: new THREE.Vector3(0.1, 0.005, 0) };
}

// ---------------------------------------------------------------------------
// 6. Bát hương sứ men rạn
// ---------------------------------------------------------------------------
function crackleTexture(r, base) {
  return canvasTex(256, 128, (g, w, h) => {
    g.fillStyle = base;
    g.fillRect(0, 0, w, h);
    g.lineWidth = 0.8;
    for (let i = 0; i < 70; i++) {
      g.strokeStyle = `rgba(70,55,35,${0.2 + r() * 0.3})`;
      let x = r() * w, y = r() * h;
      g.beginPath();
      g.moveTo(x, y);
      const n = 3 + Math.floor(r() * 5);
      for (let k = 0; k < n; k++) {
        x += (r() - 0.5) * 30;
        y += (r() - 0.5) * 30;
        g.lineTo(x, y);
      }
      g.stroke();
    }
  });
}

function buildBatHuong({ group, r, color }) {
  const base = color || '#d8d2bc';
  const pts = [
    [0, 0], [0.04, 0], [0.042, 0.008], [0.038, 0.013], [0.05, 0.022],
    [0.061, 0.048], [0.066, 0.08], [0.066, 0.1], [0.065, 0.11],
    [0.06, 0.11], [0.06, 0.09],
  ].map(([x, y]) => new THREE.Vector2(x, y));
  const tex = crackleTexture(r, base);
  const glaze = mat(tex ? '#ffffff' : base, 0.32, 0, { map: tex, side: THREE.DoubleSide });
  addMesh(group, new THREE.LatheGeometry(pts, 28), glaze);

  // Tro hương
  const ash = new THREE.CircleGeometry(0.0605, 24);
  ash.rotateX(-Math.PI / 2);
  addMesh(group, ash, mat('#8a8680', 1), 0, 0.094, 0);

  // 3 chân hương nhuộm đỏ cắm nghiêng nhẹ
  const stickGeo = new THREE.CylinderGeometry(0.0015, 0.0015, 0.08, 5);
  stickGeo.translate(0, 0.04, 0);
  const stickMat = mat('#b3201c', 0.7);
  for (let i = 0; i < 3; i++) {
    const a = (i / 3) * Math.PI * 2 + r() * 0.8, rr = 0.008 + r() * 0.018;
    const s = addMesh(group, stickGeo, stickMat, Math.cos(a) * rr, 0.09, Math.sin(a) * rr);
    s.rotation.set((r() - 0.5) * 0.25, 0, (r() - 0.5) * 0.25);
    s.scale.y = 0.8 + r() * 0.4;
  }
  return { grip: new THREE.Vector3(0.065, 0.06, 0) };
}

// ---------------------------------------------------------------------------
// 7. Gậy tre
// ---------------------------------------------------------------------------
function buildGayTre({ group, color }) {
  const L = 1.1, base = color || '#b8a062';
  const stem = new THREE.CylinderGeometry(0.013, 0.0145, L, 8, 1);
  stem.translate(0, L / 2, 0);
  addMesh(group, stem, mat(base, 0.6));
  const nodeGeo = new THREE.TorusGeometry(0.0142, 0.0028, 4, 12);
  nodeGeo.rotateX(Math.PI / 2);
  const nodeMat = mat(shade(base, 0.78), 0.7);
  for (let i = 0; i < 6; i++) addMesh(group, nodeGeo, nodeMat, 0, (L * (i + 0.5)) / 6, 0);
  return { grip: new THREE.Vector3(0, 0.95, 0) };
}

// ---------------------------------------------------------------------------
// 8. Gương đồng
// ---------------------------------------------------------------------------
function buildGuongDong({ group, color }) {
  const R = 0.08, rimT = 0.006, cy = R + rimT;
  const face = mat(color || '#a8824a', 0.35, 0.9);
  const back = mat(shade(color || '#a8824a', 0.6), 0.6, 0.7);
  // Đĩa gương: mặt trên (+Y) sau khi xoay thành +Z
  const disc = new THREE.CylinderGeometry(R, R, 0.006, 40);
  disc.rotateX(Math.PI / 2);
  addMesh(group, disc, [back, face, back], 0, cy, 0);
  // Viền
  addMesh(group, new THREE.TorusGeometry(R, rimT, 6, 40), back, 0, cy, 0);
  // Vòng trang trí mặt sau
  addMesh(group, new THREE.TorusGeometry(0.05, 0.0025, 4, 28), back, 0, cy, -0.003);
  // Núm sau
  const knob = new THREE.SphereGeometry(0.012, 12, 8);
  knob.scale(1, 1, 0.6);
  addMesh(group, knob, back, 0, cy, -0.004);
  return { grip: new THREE.Vector3(0, 0.02, -0.01) };
}

// ---------------------------------------------------------------------------
// API
// ---------------------------------------------------------------------------
const BUILDERS = {
  non_la: buildNonLa,
  quat_nan: buildQuatNan,
  gach_rong: buildGachRong,
  nen: buildNen,
  khan_tang: buildKhanTang,
  bat_huong: buildBatHuong,
  gay_tre: buildGayTre,
  guong_dong: buildGuongDong,
};

export function buildFilmProp(def) {
  if (!def || !Object.prototype.hasOwnProperty.call(BUILDERS, def.kind)) {
    throw new Error(
      `Không biết loại đạo cụ "${def && def.kind}". Các loại hợp lệ: ${PROP_KINDS.join(', ')}`,
    );
  }
  const id = def.id ?? def.kind;
  const seed = typeof def.seed === 'number' ? def.seed : hashStr(id);
  const r = rng(seed);
  const scale = typeof def.scale === 'number' && def.scale > 0 ? def.scale : 1;

  const group = new THREE.Group();
  group.name = `prop_${id}`;
  group.userData.id = def.id;
  group.userData.kind = def.kind;

  // Nhóm con mang tỉ lệ, gốc vẫn ở điểm tựa đáy
  const inner = new THREE.Group();
  inner.scale.setScalar(scale);
  group.add(inner);

  const res = BUILDERS[def.kind]({ def, r, group: inner, color: def.color });
  finalize(group);

  const grip = res.grip.clone().multiplyScalar(scale);
  const holdRot = res.holdRot ? res.holdRot.clone() : new THREE.Euler(0, 0, 0);

  const setState = (state) => {
    if (state && typeof state === 'object' && res.setState) res.setState(state);
  };
  if (def.state) setState(def.state);

  function dispose() {
    const geos = new Set(), mats = new Set();
    group.traverse((o) => {
      if (o.isMesh) {
        geos.add(o.geometry);
        (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => mats.add(m));
      }
      if (o.isLight && typeof o.dispose === 'function') o.dispose();
    });
    geos.forEach((g) => g.dispose());
    mats.forEach((m) => {
      if (m.map) m.map.dispose();
      m.dispose();
    });
    if (group.parent) group.parent.remove(group);
  }

  return { id: def.id, kind: def.kind, group, grip, holdRot, setState, dispose };
}

/** Thống kê số tam giác và số mesh của một nhóm. */
export function propStats(group) {
  let triangles = 0, meshes = 0;
  group.traverse((o) => {
    if (!o.isMesh || !o.geometry) return;
    meshes++;
    const g = o.geometry;
    const n = g.index ? g.index.count : (g.attributes.position ? g.attributes.position.count : 0);
    triangles += Math.floor(n / 3);
  });
  return { triangles, meshes };
}
