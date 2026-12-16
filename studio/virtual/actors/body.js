import * as THREE from 'three';

// body.js — người 3D thủ tục: các đoạn cứng gắn trên cây khớp, IK giải tích cho tay/chân.
// Quy ước three trong khung cục bộ nhân vật: trước mặt = −Z, phải = +X, lên = +Y.
// Dữ liệu Z-up: [x,y,z] ↔ three (x, z, −y).

const PI = Math.PI;
const DEG = PI / 180;
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const num = (v, d = 0) => (typeof v === 'number' && isFinite(v) ? v : d);

// ---- biến tạm cấp sẵn (không cấp phát trong setPose) ----
const _S = new THREE.Vector3(), _T = new THREE.Vector3(), _G = new THREE.Vector3(), _W = new THREE.Vector3();
const _P = new THREE.Vector3(), _N = new THREE.Vector3(), _u = new THREE.Vector3(), _n = new THREE.Vector3();
const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _d = new THREE.Vector3(), _f = new THREE.Vector3();
const _X = new THREE.Vector3(), _Y = new THREE.Vector3(), _Z = new THREE.Vector3(), _v1 = new THREE.Vector3();
const _fwd = new THREE.Vector3(), _rgt = new THREE.Vector3();
const _q1 = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _qp = new THREE.Quaternion();
const _qh = new THREE.Quaternion(), _qc = new THREE.Quaternion();
const _m = new THREE.Matrix4();
const _e = new THREE.Euler();
const AX_X = new THREE.Vector3(1, 0, 0);
const UP = new THREE.Vector3(0, 1, 0);
const DOWN = new THREE.Vector3(0, -1, 0);

// three → dữ liệu
const fromThree = (v) => [v.x, -v.z, v.y];

// đặt quaternion THẾ GIỚI cho obj (đổi sang không gian cha)
function setWorldQuat(obj, qWorld) {
  obj.parent.getWorldQuaternion(_qp);
  obj.quaternion.copy(_qp.invert().multiply(qWorld));
}

// quaternion từ trục Y, Z trực chuẩn (X = Y × Z)
function quatFromYZ(y, z, out) {
  _X.crossVectors(y, z).normalize();
  _m.makeBasis(_X, y, z);
  return out.setFromRotationMatrix(_m);
}

// IK hai đoạn (luật cosin). Kết quả: _u = hướng đoạn 1, _n = pháp tuyến trong mặt phẳng gập (phía pole).
// Trả về góc gập tại khớp giữa (0 = thẳng).
function solve2(S, T, L1, L2, pole) {
  _a.subVectors(T, S);
  let D = _a.length();
  if (D < 1e-6) { _a.set(0, -1, 0); D = 1e-6; } else _a.multiplyScalar(1 / D);
  _b.copy(pole).addScaledVector(_a, -pole.dot(_a));
  if (_b.lengthSq() < 1e-8) {
    if (Math.abs(_a.y) < 0.9) _b.set(0, 1, 0); else _b.set(0, 0, -1);
    _b.addScaledVector(_a, -_b.dot(_a));
  }
  _b.normalize();
  const d = clamp(D, Math.abs(L1 - L2) + 1e-4, L1 + L2 - 1e-6); // xa quá thì duỗi thẳng
  const cA = clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1);
  const sA = Math.sqrt(1 - cA * cA);
  _u.copy(_a).multiplyScalar(cA).addScaledVector(_b, sA);
  _n.copy(_a).multiplyScalar(-sA).addScaledVector(_b, cA);
  const cK = clamp((L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2), -1, 1);
  return PI - Math.acos(cK);
}

// hướng bàn tay thế giới: ngón theo cẳng tay (chiếu ⊥ pháp tuyến lòng bàn tay n)
// bàn tay cục bộ: ngón −Y, lòng bàn tay −s·X, ngón cái −Z
function handQuat(f, n, s, fwd, out) {
  _d.copy(f).addScaledVector(n, -f.dot(n));
  if (_d.lengthSq() < 0.04) {
    _d.copy(fwd).addScaledVector(n, -fwd.dot(n));
    if (_d.lengthSq() < 1e-4) _d.set(0, -1, 0).addScaledVector(n, n.y);
  }
  _d.normalize();
  _Y.copy(_d).negate();
  _X.copy(n).multiplyScalar(-s);
  _Z.crossVectors(_X, _Y);
  _m.makeBasis(_X, _Y, _Z);
  return out.setFromRotationMatrix(_m);
}

export function buildBody(profile, { quality = 'high' } = {}) {
  const P = profile || {};
  const id = String(P.id || 'ACTOR');
  const H = num(P.height_m, 1.6) > 0 ? num(P.height_m, 1.6) : 1.6;
  const hi = quality !== 'low';
  const W = { slim: 0.93, average: 1, medium: 1, normal: 1, heavy: 1.12, stocky: 1.1 }[P.build] || 1;
  const female = P.sex !== 'male';
  const stoop = num(P.posture && P.posture.stoop_deg, 0);
  const outfit = P.outfit || {};
  const hairP = P.hair || {};
  const scarf = outfit.scarf && outfit.scarf.style !== 'none' ? outfit.scarf : null;
  const hasPole = Array.isArray(P.accessories) && P.accessories.includes('carrying_pole');

  const dims = {
    height: H,
    eyeHeight: 0.936 * H,
    shoulderHeight: 0.818 * H,
    hipHeight: 0.53 * H,
    thigh: 0.245 * H,
    shin: 0.246 * H,
    ankleHeight: 0.039 * H,
    footLen: 0.15 * H,
    upperArm: 0.186 * H,
    forearm: 0.146 * H,
    handLen: 0.108 * H,
    hipHalfWidth: 0.055 * H,
    shoulderHalfWidth: 0.115 * H,
  };

  // số phân đoạn theo chất lượng
  const SB = hi ? [24, 18] : [12, 9];
  const SM = hi ? [16, 12] : [8, 6];
  const SS = hi ? [10, 8] : [6, 4];
  const ST = hi ? [6, 4] : [4, 3];
  const RAD = hi ? 16 : 8;
  const LAT = hi ? 24 : 10;

  // ---- vật liệu ----
  const mats = {};
  const M = (key, color, rough, extra) =>
    mats[key] || (mats[key] = new THREE.MeshStandardMaterial(Object.assign(
      { color: new THREE.Color(color), roughness: rough, metalness: 0 }, extra || {})));
  const skinC = P.skin || '#c9936c';
  // tuổi: tóc pha bạc theo nhóm tuổi (hair.grey 0..1 ghi đè)
  const AGE_GREY = { middle_aged: 0.15, older_adult: 0.35, elder: 0.7 };
  const greyK = clamp(num(hairP.grey, AGE_GREY[P.age_group] || 0), 0, 1);
  const hairC = '#' + new THREE.Color(hairP.color || '#1b1410').lerp(new THREE.Color('#9a968f'), greyK).getHexString();
  const headwear = P.headwear && P.headwear.style && P.headwear.style !== 'none' ? P.headwear : null;
  const facialHair = P.facial_hair && P.facial_hair !== 'none' ? String(P.facial_hair) : null;
  const longRobe = ['ao_tang', 'ao_dai_nam'].includes((outfit.shirt && outfit.shirt.style) || '');
  const shirtC = (outfit.shirt && outfit.shirt.color) || '#5a3a26';
  const shirtStyle = (outfit.shirt && outfit.shirt.style) || 'ao_ba_ba';
  const trouC = (outfit.trousers && outfit.trousers.color) || '#1d1a1a';
  const fw = outfit.footwear || {};
  const fstyle = fw.style || 'barefoot';
  const mSkin = M('skin', skinC, 0.65);
  const mLip = M('lip', P.lips || '#9a5a4a', 0.6);
  const mHair = M('hair', hairC, 0.6);
  const mScalp = M('scalp', '#' + new THREE.Color(skinC).lerp(new THREE.Color(hairC), 0.55).getHexString(), 0.7);
  const mShirt = M('shirt', shirtC, 0.85);
  const mShirtD = M('shirtD', shirtC, 0.85, { side: THREE.DoubleSide });
  const mBtn = M('btn', '#' + new THREE.Color(shirtC).lerp(new THREE.Color('#d8cbb0'), 0.35).getHexString(), 0.6);
  const mTrou = M('trou', trouC, 0.9);
  const mFW = M('fw', fw.color || '#3b2a1e', 0.8);
  const mDark = M('mouthIn', '#2a1210', 0.9);
  const mTeeth = M('teeth', '#e6dccb', 0.6);
  const mWhite = M('eyeW', '#e9e1d6', 0.35);
  const mIris = M('iris', '#3b2417', 0.3);
  const mPupil = M('pupil', '#0b0706', 0.3);
  const mHi = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const mLash = M('lash', '#120c0a', 0.8);

  // ---- tiện ích dựng hình ----
  const sphCache = {};
  const uSphere = (seg) => sphCache[seg[0] + '_' + seg[1]] || (sphCache[seg[0] + '_' + seg[1]] = new THREE.SphereGeometry(1, seg[0], seg[1]));
  const add = (parent, geo, mat, pos, shadow = true) => {
    const m = new THREE.Mesh(geo, mat);
    if (pos) m.position.set(pos[0], pos[1], pos[2]);
    m.castShadow = shadow; m.receiveShadow = shadow;
    parent.add(m);
    return m;
  };
  const ell = (parent, rx, ry, rz, mat, pos, seg = SM, shadow = true) => {
    const m = add(parent, uSphere(seg), mat, pos, shadow);
    m.scale.set(rx, ry, rz);
    return m;
  };
  const grp = (name, parent, x = 0, y = 0, z = 0) => {
    const g = new THREE.Group(); g.name = name; g.position.set(x, y, z); parent.add(g); return g;
  };
  // ống côn chạy từ y=0 xuống y=−len
  const tube = (r0, r1, len, seg = RAD, closed = false) => {
    const g = new THREE.CylinderGeometry(r0, r1, len, seg, 1, !closed); g.translate(0, -len / 2, 0); return g;
  };
  // capsule: cầu đầu ở gốc, cầu cuối ở y=−len
  const cap = (r, len, seg = hi ? 8 : 5, cs = 2) => {
    const g = new THREE.CapsuleGeometry(r, len, cs, seg); g.translate(0, -len / 2, 0); return g;
  };
  const segMesh = (parent, a, b, r, mat, seg) => {
    const dir = new THREE.Vector3().subVectors(b, a);
    const m = add(parent, cap(r, dir.length(), seg, 2), mat, [a.x, a.y, a.z]);
    m.quaternion.setFromUnitVectors(DOWN, dir.normalize());
    return m;
  };
  const profR = (prof, y) => {
    for (let i = 1; i < prof.length; i++) {
      if (y <= prof[i][1]) {
        const [r0, y0] = prof[i - 1], [r1, y1] = prof[i];
        return r0 + (r1 - r0) * (y - y0) / (y1 - y0);
      }
    }
    return prof[prof.length - 1][0];
  };
  // nút áo trên mặt trước vỏ elip (lệch phải)
  const XB = 0.022 * H;
  const button = (parent, r, y, depth) => {
    const sinp = clamp(XB / (W * r), 0, 0.95);
    const z = -depth * r * Math.sqrt(1 - sinp * sinp) - 0.0015 * H;
    ell(parent, 0.0042 * H, 0.0042 * H, 0.0028 * H, mBtn, [XB, y, z], ST);
  };

  // ---- cây khớp chính ----
  const root = new THREE.Group();
  root.name = 'ACTOR_' + id;
  const pelvis = grp('pelvis', root, 0, dims.hipHeight, 0);
  const spine = grp('spine', pelvis, 0, 0.03 * H, 0);
  const chest = grp('chest', spine, 0, 0.13 * H, 0);
  const neck = grp('neck', chest, 0, 0.142 * H, 0);
  const head = grp('head', neck, 0, 0.036 * H, 0);

  // ---- hông + quần ----
  ell(pelvis, 0.094 * H * W, 0.07 * H, 0.06 * H * W, mTrou, [0, -0.012 * H, 0.002 * H]);

  // ---- áo: phần dưới (spine) ----
  const lowProf = [[0.09, -0.055], [0.088, -0.02], [0.087, 0.02], [0.088, 0.075]];
  const lowT = add(spine, new THREE.LatheGeometry(lowProf.map(([r, y]) => new THREE.Vector2(r * H, y * H)), LAT), mShirt);
  lowT.scale.set(W, 1, 0.68);
  button(spine, profR(lowProf, -0.007) * H, -0.007 * H, 0.68);

  // ---- áo: phần ngực (chest, nhóm torso để phồng thở) ----
  const torso = grp('torso', chest);
  const chProf = [[0.086, -0.115], [0.088, -0.06], [0.093, -0.01], [0.098, 0.04], [0.1, 0.085],
    [0.097, 0.112], [0.082, 0.133], [0.055, 0.146], [0.037, 0.151]];
  const chestMesh = add(torso, new THREE.LatheGeometry(chProf.map(([r, y]) => new THREE.Vector2(r * H, y * H)), LAT), mShirt);
  chestMesh.scale.set(W, 1, 0.64);
  // dáng ngực nữ: làm trong biên dạng (sâu hơn), không gắn khối cầu rời
  if (female) chestMesh.scale.z = 0.70;
  // vai dốc: khối nối ngực–vai để đường vai liền, không lộ khớp cầu
  for (const sd of [-1, 1]) {
    const yk = ell(torso, 0.066 * H * W, 0.017 * H, 0.045 * H, mShirt, [sd * 0.07 * H * W, 0.117 * H, 0.002 * H]);
    yk.rotation.z = -sd * 0.32;
  }
  // cổ tròn
  const collar = add(torso, new THREE.TorusGeometry(0.039 * H, 0.006 * H, hi ? 6 : 4, hi ? 20 : 10), mShirt, [0, 0.147 * H, -0.003 * H]);
  collar.rotation.x = PI / 2; collar.scale.y = 0.9;
  for (const y of [0.122, 0.085, 0.048, 0.011, -0.026, -0.063, -0.1]) button(torso, profR(chProf, y) * H, y * H, 0.64);

  // ---- tà áo: hai mảnh trước/sau, xẻ hai bên ----
  // áo dài nam / áo tang: tà dài tới gối, xẻ hai bên (mảnh trước/sau theo đùi khi bước)
  const flapLen = (longRobe ? 0.27 : 0.095) * H, fr0 = (longRobe ? 0.108 : 0.094) * H, fr1 = (longRobe ? 0.125 : 0.102) * H;
  const babaa = shirtStyle === 'ao_ba_ba' || longRobe;
  const mkFlap = (name, th0, thL) => {
    const g = grp(name, pelvis, 0, 0.012 * H, 0);
    const geo = new THREE.CylinderGeometry(fr0, fr1, flapLen, Math.max(6, LAT >> 1), 1, true, th0, thL);
    geo.translate(0, -flapLen / 2, 0);
    add(g, geo, mShirtD).scale.set(W, 1, 0.72);
    return g;
  };
  const flapW = longRobe ? 0.94 : 0.8; // áo dài: hai vạt gần kín, chỉ xẻ hẹp hai bên
  const flapF = babaa ? mkFlap('flapF', (1 - flapW / 2) * PI, flapW * PI) : mkFlap('hem', 0, 2 * PI);
  const flapB = babaa ? mkFlap('flapB', -flapW / 2 * PI, flapW * PI) : null;
  if (!longRobe) button(flapF, fr0 + (fr1 - fr0) * (0.025 / 0.095), -0.025 * H, 0.72);

  // ---- cổ ----
  const neckGeo = new THREE.CylinderGeometry(0.03 * H, 0.034 * H, 0.08 * H, RAD, 1, true);
  neckGeo.translate(0, 0.02 * H, 0);
  add(neck, neckGeo, mSkin);

  // ---- đầu: MỘT bề mặt liền (cầu biến dạng theo hàm hình dạng), không ghép cục ----
  // Khung cục bộ đầu: trước = −Z, lên = +Y. headR(n) = bán kính bề mặt theo hướng đơn vị n.
  const R = 0.06 * H;
  const skullG = grp('headCenter', head, 0, 0.05 * H, -0.006 * H);
  const g2 = (x, y, z, cx, cy, cz, sx, sy) => Math.exp(-(((x - cx) / sx) ** 2) - (((y - cy) / sy) ** 2)) * (z < cz ? 1 : 0);
  const smooth01 = (a, b, t) => { const u = clamp((t - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
  const fem = female ? 1 : 0;
  function headR(nx, ny, nz) {
    // dáng trứng: hẹp ngang, cao, sọ sau đầy
    let sx = 0.80, sy = 1.06, sz = 0.97;
    const low = smooth01(0.05, -0.85, ny);                 // nửa dưới → hàm thon
    sx *= 1 - (0.26 + 0.04 * fem) * low;
    sz *= 1 - 0.10 * low * (nz > 0 ? 1.6 : 0.6);            // gáy thu mạnh hơn mặt
    sy *= 1 - 0.06 * low;
    let r = Math.hypot(nx * sx, ny * sy, nz * sz);
    // mặt phẳng hơn ở phía trước
    if (nz < 0) r *= 1 - 0.045 * smooth01(-0.35, -0.95, nz) * (1 - Math.abs(ny));
    // hốc mắt lõm nhẹ, cung mày nhô nhẹ, gò má mềm
    r -= 0.055 * (g2(nx, ny, nz, 0.31, 0.10, -0.2, 0.15, 0.11) + g2(nx, ny, nz, -0.31, 0.10, -0.2, 0.15, 0.11));
    r += 0.02 * (g2(nx, ny, nz, 0.30, 0.26, -0.2, 0.2, 0.06) + g2(nx, ny, nz, -0.30, 0.26, -0.2, 0.2, 0.06)) * (1 - 0.5 * fem);
    r += 0.025 * (g2(nx, ny, nz, 0.42, -0.12, -0.2, 0.17, 0.15) + g2(nx, ny, nz, -0.42, -0.12, -0.2, 0.17, 0.15));
    // sống mũi + đầu mũi (hẹp), nhân trung, cằm
    const bridge = Math.exp(-((nx / 0.055) ** 2)) * smooth01(0.24, 0.06, ny) * smooth01(-0.30, -0.12, ny) * (nz < -0.6 ? 1 : 0);
    r += 0.075 * bridge + 0.06 * g2(nx, ny, nz, 0, -0.17, -0.6, 0.075, 0.07);
    r += 0.03 * g2(nx, ny, nz, 0, -0.43, -0.5, 0.2, 0.09);  // vùng miệng hơi nhô
    r += 0.035 * g2(nx, ny, nz, 0, -0.70, -0.4, 0.14, 0.1); // cằm
    return r;
  }
  const _hv = new THREE.Vector3();
  function surf(nx, ny, nz, k = 1) { _hv.set(nx, ny, nz).normalize(); const r = headR(_hv.x, _hv.y, _hv.z) * R * k; return [_hv.x * r, _hv.y * r, _hv.z * r]; }
  function deformSphere(geo, k = 1) {
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) { const v = surf(p.getX(i), p.getY(i), p.getZ(i), k); p.setXYZ(i, v[0], v[1], v[2]); }
    geo.computeVertexNormals();
    return geo;
  }
  // lọc tam giác theo hướng tâm (vd. tóc theo đường chân tóc)
  function maskGeo(geo, keep) {
    const g = geo.index ? geo : geo;
    const idx = g.index.array, p = g.attributes.position, out = [];
    for (let i = 0; i < idx.length; i += 3) {
      let x = 0, y = 0, z = 0;
      for (let j = 0; j < 3; j++) { x += p.getX(idx[i + j]); y += p.getY(idx[i + j]); z += p.getZ(idx[i + j]); }
      const L = Math.hypot(x, y, z) || 1;
      if (keep(x / L, y / L, z / L)) out.push(idx[i], idx[i + 1], idx[i + 2]);
    }
    g.setIndex(out);
    return g;
  }
  const HS = hi ? [96, 72] : [28, 20];
  add(skullG, deformSphere(new THREE.SphereGeometry(1, HS[0], HS[1])), mSkin);

  // tai (trên bề mặt hai bên)
  for (const s of [-1, 1]) {
    const ep = surf(s * 0.98, -0.04, 0.1, 0.975);
    const ear = ell(skullG, 0.0042 * H, 0.0125 * H, 0.0078 * H, mSkin, [ep[0], ep[1], ep[2]], SS);
    ear.rotation.y = -s * 0.12;
  }

  // tóc hoặc khăn: vỏ cùng hàm hình dạng, phóng 1.04, cắt theo đường chân tóc
  if (!scarf) {
    const hair = grp('hair', skullG);
    // đường chân tóc: trán cao giữa, hạ dần ở thái dương, vòng trên tai, thấp ở gáy
    const hairT = (x, z) => {
      const ax = Math.abs(x), front = smooth01(0.15, -0.8, z), back = smooth01(0.0, 0.75, z);
      const tFront = (hairP.style === 'receding' ? 0.78 : 0.50) - 0.32 * smooth01(0.25, 0.75, ax);
      const tSide = 0.10 - 0.25 * smooth01(-0.1, 0.5, z);
      return front * tFront + (1 - front) * (back * -0.52 + (1 - back) * tSide);
    };
    // vỏ tóc KHÔNG cắt: dưới chân tóc vỏ chìm vào trong da ⇒ mép tóc = giao tuyến trơn (per-pixel)
    const hairGeo = new THREE.SphereGeometry(1, HS[0], HS[1]);
    {
      const p = hairGeo.attributes.position;
      for (let i = 0; i < p.count; i++) {
        _hv.set(p.getX(i), p.getY(i), p.getZ(i)).normalize();
        const t = hairT(_hv.x, _hv.z);
        const thick = hairP.style === 'short_crop' || hairP.style === 'receding' ? 0.45 : 1;
        const k = 0.97 + (0.04 + thick * 0.035 * Math.max(0, _hv.y)) * smooth01(t - 0.015, t + 0.2, _hv.y); // mỏng ở mép, dày dần lên đỉnh (tóc ngắn: đỉnh thấp hơn)
        const v = surf(_hv.x, _hv.y, _hv.z, k);
        p.setXYZ(i, v[0], v[1], v[2]);
      }
      hairGeo.computeVertexNormals();
    }
    add(hair, hairGeo, mHair);
    if (hairP.style === 'low_bun' || (female && !hairP.style)) {
      const bp = surf(0, -0.38, 0.92, 1.0);
      const bun = grp('bun', skullG, bp[0], bp[1], bp[2] + 0.014 * H);
      ell(bun, 0.031 * H, 0.025 * H, 0.022 * H, mHair);
      const band = add(bun, new THREE.TorusGeometry(0.021 * H, 0.0022 * H, 3, hi ? 14 : 6), mHair, [0, 0, -0.01 * H]);
      band.scale.set(1.1, 0.95, 1);
      // lọn tóc kéo từ gáy về búi
      ell(skullG, 0.04 * H, 0.03 * H, 0.03 * H, mHair, [0, bp[1] + 0.012 * H, bp[2] - 0.012 * H]);
    }
  } else {
    const mScarf = M('scarf', scarf.color || '#8a7f6a', 0.9);
    const mScarfD = M('scarfD', scarf.color || '#8a7f6a', 0.9, { side: THREE.DoubleSide });
    const sc = grp('scarf', skullG);
    // khăn: cùng kỹ thuật vỏ chìm dưới mép ⇒ mép khăn trơn
    const wrapT = (x, z) => 0.40 * smooth01(0.1, -0.85, z) - 0.55 * smooth01(-0.1, 0.8, z) - 0.25 * smooth01(0.6, 0.9, Math.abs(x)) * (1 - smooth01(0.1, -0.85, z));
    const scGeo = new THREE.SphereGeometry(1, HS[0], HS[1]);
    {
      const p = scGeo.attributes.position;
      for (let i = 0; i < p.count; i++) {
        _hv.set(p.getX(i), p.getY(i), p.getZ(i)).normalize();
        const t = wrapT(_hv.x, _hv.z), k = 0.965 + 0.115 * smooth01(t - 0.04, t + 0.02, _hv.y);
        const v = surf(_hv.x, _hv.y, _hv.z, k); p.setXYZ(i, v[0], v[1], v[2]);
      }
      scGeo.computeVertexNormals();
    }
    add(sc, scGeo, mScarf);
    // mép khăn quấn trước trán (dải nổi)
    const t = add(sc, new THREE.TorusGeometry(R * 0.93, R * 0.075, hi ? 6 : 4, hi ? 32 : 14), mScarf, [0, 0.36 * R, 0.02 * R]);
    t.rotation.x = PI / 2 + 0.32; t.scale.set(0.84, 1, 1);
    const knot = grp('scarfKnot', head);
    ell(knot, 0.03 * H, 0.024 * H, 0.024 * H, mScarf, [0, 0.03 * H, 0.068 * H]);
    const tail = add(knot, new THREE.PlaneGeometry(0.02 * H, 0.07 * H), mScarfD, [0.02 * H, -0.02 * H, 0.072 * H]);
    tail.rotation.set(0.15, 0.3, 0.15);
  }

  // mắt nằm trong hốc: tâm cầu mắt = điểm bề mặt hốc lùi vào trong
  const re = 0.0072 * H;
  const eyes = {}, lids = {};
  const brows = grp('brows', head);
  const browRest = {};
  const sk = skullG.position;
  for (const [side, s] of [['L', -1], ['R', 1]]) {
    const sp = surf(s * 0.31, 0.10, -0.95);
    const ep = [sk.x + sp[0] * 0.995, sk.y + sp[1], sk.z + sp[2] + re * 0.62];
    const eye = grp('eye' + side, head, ep[0], ep[1], ep[2]);
    add(eye, new THREE.SphereGeometry(re, hi ? 16 : 8, hi ? 12 : 6), mWhite, null, false);
    add(eye, new THREE.SphereGeometry(re * 0.56, hi ? 14 : 8, hi ? 10 : 5), mIris, [0, 0, -re * 0.86], false).scale.z = 0.32;
    add(eye, new THREE.SphereGeometry(re * 0.26, hi ? 10 : 6, hi ? 8 : 4), mPupil, [0, 0, -re * 0.99], false).scale.z = 0.3;
    add(eye, new THREE.SphereGeometry(re * 0.09, 6, 4), mHi, [re * 0.18, re * 0.2, -re * 1.04], false);
    eyes[side] = eye;
    // mí trên: vỏ da nửa cầu, xoay quanh trục X để nhắm; mép mi đậm
    const lu = grp('lid' + side, head, ep[0], ep[1], ep[2]);
    add(lu, new THREE.SphereGeometry(re * 1.12, hi ? 16 : 8, hi ? 6 : 3, 0, 2 * PI, 0, PI / 2), mSkin, null, false);
    add(lu, new THREE.TorusGeometry(re * 1.12, re * 0.06, 3, hi ? 14 : 6, PI), mLash, null, false).rotation.x = -PI / 2;
    lids[side] = lu;
    const ld = grp('lidLow' + side, head, ep[0], ep[1], ep[2]);
    add(ld, new THREE.SphereGeometry(re * 1.08, hi ? 16 : 8, hi ? 5 : 3, 0, 2 * PI, PI / 2, PI / 2), mSkin, null, false);
    ld.rotation.x = -0.75;
    // lông mày: cung mảnh bám theo bề mặt cung mày
    const bp = surf(s * 0.30, 0.25, -0.93, 1.004);
    const br = add(brows, cap(0.0017 * H, 0.019 * H, hi ? 6 : 4, 2), mHair, [sk.x + bp[0] - s * 0.0095 * H, sk.y + bp[1], sk.z + bp[2]], false);
    br.rotation.set(0, -s * 0.28, s * (PI / 2 + 0.07)); // đầu trong hơi cao → nét hiền
    browRest[side] = { mesh: br, y: br.position.y, x: br.position.x, rz: br.rotation.z };
  }
  // lỗ mũi: hai chấm tối nhỏ dưới đầu mũi
  for (const s of [-1, 1]) {
    const np = surf(s * 0.05, -0.21, -0.97, 0.985);
    ell(head, 0.0028 * H, 0.0016 * H, 0.0022 * H, mDark, [sk.x + np[0], sk.y + np[1], sk.z + np[2]], ST, false);
  }

  // miệng: đặt trên bề mặt vùng miệng
  const mp = surf(0, -0.43, -0.9, 1.0);
  const mouth = grp('mouth', head, sk.x + mp[0], sk.y + mp[1], sk.z + mp[2] + 0.0015 * H);
  const cavity = ell(mouth, 0.011 * H, 0.002 * H, 0.005 * H, mDark, [0, 0, 0.0025 * H], SS, false);
  const teeth = hi ? ell(mouth, 0.009 * H, 0.002 * H, 0.0035 * H, mTeeth, [0, 0.002 * H, 0.0012 * H], SS, false) : null;
  const lipU = grp('lipU', mouth, 0, 0.0021 * H, 0);
  add(lipU, cap(0.002 * H, 0.0135 * H, hi ? 8 : 5, 2), mLip, [-0.00675 * H, 0, 0], false).rotation.z = PI / 2;
  const lipD = grp('lipD', mouth, 0, -0.0023 * H, 0.0004 * H);
  add(lipD, cap(0.0024 * H, 0.011 * H, hi ? 8 : 5, 2), mLip, [-0.0055 * H, 0, 0], false).rotation.z = PI / 2;

  // ---- râu (màu tóc đã pha bạc); râu cằm gắn vào môi dưới nên đi theo hàm khi nói ----
  if (facialHair) {
    const mBeard = M('beard', hairC, 0.85);
    if (['mustache', 'goatee', 'beard_short', 'beard_long_grey'].includes(facialHair)) {
      const mu = grp('mustache', mouth, 0, 0.0062 * H, 0.0002 * H);
      for (const s2 of [-1, 1]) {
        const c = add(mu, cap(0.0016 * H, 0.009 * H, hi ? 6 : 4, 2), mBeard, [s2 * 0.0052 * H, -0.0006 * H, 0], false);
        c.rotation.z = s2 * (PI / 2 - 0.32);
      }
    }
    if (facialHair !== 'mustache') {
      const long = facialHair === 'beard_long_grey', short = facialHair === 'beard_short';
      const ch = grp('beardChin', lipD, 0, -0.012 * H, 0.0008 * H);
      const bw = (short ? 0.026 : long ? 0.019 : 0.011) * H, bh = (long ? 0.04 : short ? 0.016 : 0.014) * H;
      ell(ch, bw, bh, (long ? 0.013 : 0.009) * H, mBeard, [0, -(long ? 0.022 : 0.004) * H, 0.004 * H], SS, false);
      if (long) ell(ch, 0.011 * H, 0.03 * H, 0.009 * H, mBeard, [0, -0.052 * H, 0.008 * H], SS, false); // chòm dưới thon
      if (short) for (const s2 of [-1, 1]) ell(ch, 0.007 * H, 0.02 * H, 0.011 * H, mBeard, [s2 * 0.028 * H, 0.012 * H, 0.012 * H], SS, false);
    }
  }

  // ---- khăn / nón đội đầu ----
  if (headwear) {
    const st = headwear.style;
    if (st === 'khan_tang') {
      // dải vải xô trắng quấn trán, hai đuôi buông sau gáy
      const mT = M('khanTang', headwear.color || '#ece6d6', 0.95), mTD = M('khanTangD', headwear.color || '#ece6d6', 0.95, { side: THREE.DoubleSide });
      const band = add(skullG, new THREE.TorusGeometry(R * 0.93, R * 0.075, hi ? 6 : 4, hi ? 36 : 16), mT, [0, 0.3 * R, 0.03 * R]);
      band.rotation.x = PI / 2 + 0.28; band.scale.set(0.86, 1.0, 1.0);
      for (const s2 of [-1, 1]) {
        const tl = add(skullG, new THREE.PlaneGeometry(0.022 * H, 0.15 * H), mTD, [s2 * 0.012 * H, -0.05 * R, 0.99 * R]);
        tl.geometry.translate(0, -0.075 * H, 0); tl.rotation.set(0.12, s2 * 0.12, s2 * 0.06); // mép trên ngang dải khăn sau gáy
      }
    } else if (st === 'khan_xep') {
      // khăn xếp: các vòng cuộn chồng lên nhau quanh đầu
      const mX = M('khanXep', headwear.color || '#1c1a18', 0.8);
      for (let i = 0; i < 4; i++) {
        const ring = add(skullG, new THREE.TorusGeometry(R * (1.0 + 0.012 * i), R * 0.1, hi ? 6 : 4, hi ? 32 : 14), mX, [0, (0.32 + 0.14 * i) * R, 0.02 * R]);
        ring.rotation.x = PI / 2 + 0.22; ring.scale.set(0.92, 1.1, 1);
      }
      ell(skullG, R * 0.86, R * 0.36, R * 0.95, mX, [0, 0.82 * R, 0.03 * R]);
    } else if (st === 'non_la') {
      // nón lá: nón chóp đường kính 0.40 m, quai dưới cằm
      const mN = M('nonLa', headwear.color || '#d8c48e', 0.85, { side: THREE.DoubleSide });
      const cone = add(skullG, new THREE.ConeGeometry(0.2, 0.15, hi ? 32 : 14, 1, true), mN, [0, R * 0.95 + 0.04, 0]);
      cone.rotation.x = -0.06;
      const strap = add(skullG, new THREE.TorusGeometry(R * 1.05, 0.0015 * H, 3, hi ? 20 : 10, PI), M('nonQuai', '#efe9e0', 0.7), [0, -0.2 * R, -0.1 * R]);
      strap.rotation.set(0, PI / 2, PI);
    }
  }

  // ---- tay ----
  const arms = [];
  for (const [side, s] of [['L', -1], ['R', 1]]) {
    const sh = grp('shoulder' + side, chest, s * dims.shoulderHalfWidth, 0.128 * H, 0);
    const up = grp('upperArm' + side, sh);
    const el = grp('elbow' + side, up, 0, -dims.upperArm, 0);
    const hd = grp('hand' + side, el, 0, -dims.forearm, 0);
    ell(up, 0.031 * H * W, 0.03 * H * W, 0.031 * H * W, mShirt, [0, -0.01 * H, 0]); // cơ delta nhỏ, thấp
    add(up, tube(0.03 * H * W, 0.026 * H * W, dims.upperArm), mShirt);
    ell(el, 0.026 * H * W, 0.026 * H * W, 0.026 * H * W, mShirt);
    add(el, tube(0.026 * H * W, 0.023 * H * W, dims.forearm - 0.012 * H, RAD, true), mShirt);
    add(el, tube(0.019 * H, 0.017 * H, 0.03 * H), mSkin, [0, -dims.forearm + 0.03 * H, 0]);
    ell(hd, 0.016 * H, 0.02 * H, 0.02 * H, mSkin, [0, -0.006 * H, 0], SS);
    // bàn tay: lòng + gò ngón cái
    ell(hd, 0.0095 * H, 0.029 * H, 0.024 * H, mSkin, [s * 0.0005 * H, -0.033 * H, -0.001 * H]);
    ell(hd, 0.0105 * H, 0.016 * H, 0.011 * H, mSkin, [-s * 0.003 * H, -0.024 * H, -0.015 * H], SS);
    if (hi) {
      // bốn ngón, hai đốt, cong nhẹ về phía lòng bàn tay
      const zs = [-0.0165, -0.0055, 0.0055, 0.0162], pl = [0.023, 0.025, 0.024, 0.019];
      const dl = [0.019, 0.021, 0.019, 0.016], rr = [0.0052, 0.0054, 0.0051, 0.0045], ky = [-0.058, -0.06, -0.059, -0.056];
      for (let i = 0; i < 4; i++) {
        const k = grp('finger' + i, hd, 0, ky[i] * H, zs[i] * H);
        k.rotation.set((1.5 - i) * 0.04, 0, -s * 0.32);
        add(k, cap(rr[i] * H, pl[i] * H, 6), mSkin);
        const d2 = grp('', k, 0, -pl[i] * H, 0);
        d2.rotation.z = -s * 0.55;
        add(d2, cap(rr[i] * 0.9 * H, dl[i] * H, 6), mSkin);
      }
    } else {
      ell(hd, 0.0085 * H, 0.03 * H, 0.021 * H, mSkin, [-s * 0.004 * H, -0.078 * H, 0], SS).rotation.z = -s * 0.3;
    }
    // ngón cái tách
    const th = grp('thumb' + side, hd, -s * 0.004 * H, -0.016 * H, -0.021 * H);
    th.rotation.set(0.6, 0, -s * 0.35);
    add(th, cap(0.0062 * H, 0.017 * H, hi ? 6 : 4), mSkin);
    const th2 = grp('', th, 0, -0.017 * H, 0);
    th2.rotation.z = -s * 0.35;
    add(th2, cap(0.0056 * H, 0.014 * H, hi ? 6 : 4), mSkin);
    const gripLocal = new THREE.Vector3(-s * 0.016 * H, -0.042 * H, -0.003 * H);
    const grip = grp('grip' + side, hd, gripLocal.x, gripLocal.y, gripLocal.z);
    arms.push({ side, s, sh, upper: up, elbow: el, hand: hd, grip, gripLocal });
  }

  // ---- chân ----
  const sandal = fstyle === 'sandal' || fstyle === 'flip_flop' || fstyle === 'dep';
  const shoe = !sandal && fstyle !== 'barefoot' && fstyle !== 'none';
  const soleT = sandal ? 0.006 * H : 0;
  const mFoot = shoe ? mFW : mSkin;
  let soleGeo = null;
  if (sandal) {
    const shp = new THREE.Shape();
    const N = hi ? 24 : 12;
    for (let k = 0; k < N; k++) {
      const a = 2 * PI * k / N, ca = Math.cos(a);
      const zz = (-0.047 + 0.082 * ca) * H;
      const ww = (0.024 + 0.007 * (1 - ca) / 2) * H;
      const xx = ww * Math.sin(a);
      if (k === 0) shp.moveTo(xx, -zz); else shp.lineTo(xx, -zz);
    }
    soleGeo = new THREE.ExtrudeGeometry(shp, { depth: soleT, bevelEnabled: false, curveSegments: 1 });
    soleGeo.rotateX(-PI / 2);
  }
  const legs = [];
  for (const [side, s] of [['L', -1], ['R', 1]]) {
    const hip = grp('hip' + side, pelvis, s * dims.hipHalfWidth, 0, 0);
    const th = grp('thigh' + side, hip);
    const kn = grp('knee' + side, th, 0, -dims.thigh, 0);
    const an = grp('ankle' + side, kn, 0, -dims.shin, 0);
    const ft = grp('foot' + side, an);
    ell(th, 0.062 * H * W, 0.062 * H * W, 0.062 * H * W, mTrou);
    add(th, tube(0.064 * H * W, 0.053 * H * W, dims.thigh), mTrou);
    ell(kn, 0.053 * H * W, 0.053 * H * W, 0.053 * H * W, mTrou);
    add(kn, tube(0.053 * H * W, 0.049 * H * W, dims.shin - 0.008 * H, RAD, true), mTrou); // quần ống rộng
    add(an, tube(0.019 * H, 0.018 * H, 0.04 * H), mSkin, [0, 0.03 * H, 0]);
    ell(an, 0.021 * H, 0.021 * H, 0.021 * H, mSkin, null, SS);
    // bàn chân: gót + mu + ngón (mũi chân −Z)
    const b = -dims.ankleHeight + soleT;
    ell(ft, 0.022 * H, 0.021 * H, 0.024 * H, mFoot, [0, b + 0.021 * H, 0.008 * H], SS);
    ell(ft, 0.027 * H, 0.017 * H, 0.066 * H, mFoot, [0, b + 0.017 * H, -0.045 * H]);
    ell(ft, 0.022 * H, 0.024 * H, 0.034 * H, mFoot, [0, b + 0.03 * H, -0.018 * H], SS);
    ell(ft, 0.026 * H, 0.0105 * H, 0.024 * H, mFoot, [s * 0.001 * H, b + 0.011 * H, -0.098 * H], SS);
    if (hi) ell(ft, 0.0095 * H, 0.009 * H, 0.013 * H, mFoot, [-s * 0.011 * H, b + 0.0095 * H, -0.108 * H], ST);
    if (sandal) {
      add(ft, soleGeo, mFW, [0, -dims.ankleHeight, 0]);
      const st1 = add(ft, new THREE.TorusGeometry(0.03 * H, 0.0045 * H, hi ? 6 : 4, hi ? 14 : 8, PI), mFW, [0, b + 0.012 * H, -0.074 * H]);
      st1.scale.set(1, 0.9, 1.4);
      const st2 = add(ft, new THREE.TorusGeometry(0.026 * H, 0.004 * H, hi ? 6 : 4, hi ? 14 : 8, PI), mFW, [0, b + 0.02 * H, -0.02 * H]);
      st2.rotation.x = PI / 2;
    }
    legs.push({ side, s, hip, thigh: th, knee: kn, ankle: an, foot: ft });
  }

  // ---- đòn gánh (vai phải) ----
  let pole = null;
  if (hasPole) {
    const g = grp('carryingPole', chest, dims.shoulderHalfWidth * 0.78, 0.128 * H + 0.034 * H * W + 0.021, 0);
    g.rotation.x = -0.05; // đầu trước hơi thấp
    const mB = M('bamboo', '#a68b52', 0.65);
    const mRope = M('rope', '#6e5a3c', 0.9);
    const mBas = M('basket', '#8c6a3a', 0.9, { side: THREE.DoubleSide });
    const pg = new THREE.CylinderGeometry(0.019, 0.02, 1.6, hi ? 10 : 6);
    pg.rotateX(PI / 2);
    add(g, pg, mB);
    for (let z = -0.7; z <= 0.71; z += 0.35) add(g, new THREE.TorusGeometry(0.0205, 0.0028, hi ? 4 : 3, hi ? 10 : 6), mB, [0, 0, z]);
    const tipF = grp('poleTipF', g, 0, 0, -0.8);
    const tipB = grp('poleTipB', g, 0, 0, 0.8);
    const gripF = grp('poleGripF', g, 0, 0, -0.32);
    const ropeLen = 0.62 * H / 1.52;
    const piv = [];
    const lathePts = [[0.12, -0.19], [0.16, -0.175], [0.19, -0.13], [0.205, -0.06], [0.21, 0]].map(([r, y]) => new THREE.Vector2(r, y));
    for (const [nm, z, prod] of [['F', -0.74, '#5f7a34'], ['B', 0.74, '#7a4a2e']]) {
      const p = grp('quang' + nm, g, 0, -0.012, z);
      add(p, new THREE.TorusGeometry(0.024, 0.003, 3, hi ? 10 : 6), mRope, [0, 0.012, 0]);
      for (let k = 0; k < 4; k++) {
        const a = PI / 4 + k * PI / 2;
        const end = new THREE.Vector3(Math.cos(a) * 0.19, -ropeLen, Math.sin(a) * 0.19);
        const len = end.length();
        const rg = new THREE.CylinderGeometry(0.004, 0.004, len, hi ? 4 : 3, 1, true);
        const rm = add(p, rg, mRope, [end.x / 2, end.y / 2, end.z / 2]);
        rm.quaternion.setFromUnitVectors(UP, end.clone().normalize().negate());
      }
      const bk = grp('basket' + nm, p, 0, -ropeLen, 0);
      add(bk, new THREE.LatheGeometry(lathePts, hi ? 18 : 10), mBas);
      const bot = add(bk, new THREE.CircleGeometry(0.12, hi ? 18 : 10), mBas, [0, -0.19, 0]);
      bot.rotation.x = -PI / 2;
      add(bk, new THREE.TorusGeometry(0.21, 0.011, hi ? 5 : 3, hi ? 24 : 12), mBas, [0, 0, 0]).rotation.x = PI / 2;
      add(bk, new THREE.TorusGeometry(0.2075, 0.004, 3, hi ? 20 : 10), mBas, [0, -0.06, 0]).rotation.x = PI / 2;
      add(bk, new THREE.TorusGeometry(0.192, 0.004, 3, hi ? 20 : 10), mBas, [0, -0.13, 0]).rotation.x = PI / 2;
      const mound = add(bk, new THREE.SphereGeometry(1, hi ? 14 : 8, hi ? 5 : 3, 0, 2 * PI, 0, PI / 2), M('prod' + nm, prod, 0.85), [0, -0.02, 0]);
      mound.scale.set(0.19, 0.06, 0.19);
      piv.push(p);
    }
    pole = { g, tipF, tipB, gripF, pivF: piv[0], pivB: piv[1] };
  }

  // ---- đếm tam giác ----
  let triangles = 0;
  root.traverse((o) => {
    if (o.isMesh) {
      const g = o.geometry;
      triangles += (g.index ? g.index.count : g.attributes.position.count) / 3;
    }
  });
  triangles = Math.round(triangles);

  const ua = dims.upperArm, fa = dims.forearm;

  // ---- áp tư thế (hàm thuần của pose) ----
  function setPose(pose = {}) {
    const pv = pose.pelvis || {};
    const pos = pv.pos || [0, 0, dims.hipHeight];
    const hdg = num(pv.heading) * DEG;
    const pPitch = num(pv.pitch), pRoll = num(pv.roll);
    root.position.set(pos[0], pos[2] - dims.hipHeight, -pos[1]);
    root.rotation.set(0, hdg, 0);
    pelvis.rotation.set(-pPitch * DEG, 0, -pRoll * DEG);

    // cột sống 40% / ngực 60% (+ gù cố định)
    const sp = pose.spine || {};
    const lean = num(sp.lean), tw = num(sp.twist), sd = num(sp.side);
    spine.rotation.set(-lean * 0.4 * DEG, tw * 0.4 * DEG, -sd * 0.4 * DEG);
    chest.rotation.set(-(lean * 0.6 + stoop) * DEG, tw * 0.6 * DEG, -sd * 0.6 * DEG);

    // đầu: cổ 30%, đầu 70%; bù gù để mặt nhìn thẳng
    const hp = pose.head || {};
    const yaw = clamp(num(hp.yaw), -75, 75), pit = clamp(num(hp.pitch), -40, 40);
    const comp = stoop * 0.8;
    neck.rotation.set((pit * 0.3 + comp * 0.5) * DEG, yaw * 0.3 * DEG, 0, 'YXZ');
    head.rotation.set((pit * 0.7 + comp * 0.5) * DEG, yaw * 0.7 * DEG, 0, 'YXZ');

    // mắt + mí
    const ey = pose.eyes || {};
    const eYaw = clamp(num(ey.yaw), -35, 35) * DEG, ePit = clamp(num(ey.pitch), -25, 25) * DEG;
    const blink = clamp(num(ey.blink), 0, 1);
    // biểu cảm: trộn các nét (lông mày, mí, khóe miệng); thiếu pose.face = trung tính như cũ
    const fc = pose.face || {};
    const FX = { neutral: [0, 0, 0, 0, 0, 0], fear: [0.9, 0.5, 0.35, 0, 0.15, 0.1], sad: [0.6, -0.5, -0.12, 0, -0.35, 0],
      angry: [-0.8, 0.6, -0.22, 0.4, -0.2, 0], surprise: [0.7, 0.9, 0.4, 0, 0, 0.3], suspicious: [-0.3, 0.1, -0.28, 0, -0.1, 0],
      calm: [0.0, -0.1, -0.1, 0, 0.12, 0] }; // [nâng đầu trong mày, nâng đuôi mày, mở mí, chau, khóe miệng, hàm]
    const fv = [0, 0, 0, 0, 0, 0];
    const mixIn = (ex, a) => { const r = FX[ex]; if (!r) return; for (let i = 0; i < 6; i++) fv[i] += r[i] * clamp(num(a), 0, 1); };
    if (fc.expr) mixIn(fc.expr, fc.amount ?? 1);
    if (fc.blend) for (const ex in fc.blend) mixIn(ex, fc.blend[ex]);
    for (const [sd2, s2] of [['L', -1], ['R', 1]]) {
      const b = browRest[sd2]; if (!b) continue;
      b.mesh.position.y = b.y + (0.5 * (fv[0] + fv[1]) * 0.0055 - fv[3] * 0.0025) * H;
      b.mesh.position.x = b.x + s2 * fv[3] * 0.0026 * H;
      b.mesh.rotation.z = b.rz + s2 * (fv[0] - fv[1]) * 0.34;
    }
    const lidOpen = 0.5 + ePit * 0.5 + fv[2] * 0.7, lidClosed = -0.62;
    for (const sd2 of ['L', 'R']) {
      eyes[sd2].rotation.set(ePit, eYaw, 0, 'YXZ');
      lids[sd2].rotation.set(lidOpen + (lidClosed - lidOpen) * blink, 0, 0);
    }

    // miệng
    const mo = pose.mouth || {};
    const op = clamp(num(mo.open) + fv[5] * 0.35, 0, 1), wd = clamp(num(mo.wide) + Math.max(0, fv[4]) * 0.5, 0, 1);
    const sx = 1 + 0.25 * wd;
    lipU.scale.x = sx; lipD.scale.x = sx;
    lipU.position.y = (0.0021 + op * 0.0016) * H;
    lipD.position.y = -(0.0023 + op * 0.009) * H;
    lipD.rotation.z = 0; lipU.rotation.x = 0; lipD.position.z = 0.0004 * H - Math.min(0, fv[4]) * 0.0012 * H; // khóe miệng hạ (buồn/giận): môi dưới chìm
    cavity.scale.set(0.011 * H * sx, (0.0004 + op * 0.0085) * H, 0.005 * H); if (teeth) teeth.visible = op > 0.12;
    cavity.position.y = -op * 0.0045 * H;

    // thở
    const br = 0.012 * (2 * clamp(num(pose.breath, 0.5), 0, 1) - 1);
    torso.scale.set(1 + br, 1, 1 + br);

    root.updateMatrixWorld(true);

    // ---- chân: IK hai đoạn, gối gập theo hướng trước của bàn chân ----
    const feet = pose.feet || {};
    for (const Lg of legs) {
      const ft = feet[Lg.side];
      Lg.thigh.getWorldPosition(_S);
      let fh = hdg, fp = 0;
      if (ft && ft.pos) {
        _T.set(ft.pos[0], ft.pos[2], -ft.pos[1]);
        fh = num(ft.heading, num(pv.heading)) * DEG;
        fp = num(ft.pitch) * DEG;
      } else {
        _T.copy(_S); _T.y -= dims.thigh + dims.shin;
      }
      _P.set(-Math.sin(fh), 0, -Math.cos(fh));
      const bend = solve2(_S, _T, dims.thigh, dims.shin, _P);
      _Y.copy(_u).negate(); _Z.copy(_n).negate();
      quatFromYZ(_Y, _Z, _q1);
      setWorldQuat(Lg.thigh, _q1);
      Lg.knee.rotation.set(-bend, 0, 0);
      _e.set(fp, fh, 0, 'YXZ');
      _q1.setFromEuler(_e);
      setWorldQuat(Lg.ankle, _q1);
    }

    // tà áo theo đùi để không xuyên
    let fmax = 0, fmin = 0;
    for (const Lg of legs) {
      Lg.knee.getWorldPosition(_v1);
      pelvis.worldToLocal(_v1);
      const ang = Math.atan2(-_v1.z, -_v1.y);
      if (ang > fmax) fmax = ang;
      if (ang < fmin) fmin = ang;
    }
    flapF.rotation.x = (flapB ? 0.05 : 0) + fmax * 0.85;
    if (flapB) flapB.rotation.x = -0.05 + fmin * 0.85;

    // ---- tay ----
    chest.getWorldQuaternion(_qc);
    _fwd.set(0, 0, -1).applyQuaternion(_qc);
    _rgt.set(1, 0, 0).applyQuaternion(_qc);
    const hands = pose.hands || {};
    const swing = pose.armSwing || {};
    for (const A of arms) {
      const h = hands[A.side];
      let palm = 'in', hasT = false;
      if (h && h.pos) {
        _G.set(h.pos[0], h.pos[2], -h.pos[1]);
        palm = h.palm || 'in';
        hasT = true;
      } else if (A.side === 'R' && pole) {
        pole.gripF.getWorldPosition(_G);
        palm = 'down';
        hasT = true;
      }
      if (hasT) {
        A.upper.getWorldPosition(_S);
        if (palm === 'down') _N.set(0, -1, 0);
        else if (palm === 'forward') _N.copy(_fwd);
        else _N.copy(_rgt).multiplyScalar(-A.s);
        // pole khuỷu: sau–xuống–ra ngoài
        _P.set(A.s * 0.6, -0.5, 1).normalize().applyQuaternion(_qc);
        _f.subVectors(_G, _S);
        if (_f.lengthSq() > 1e-10) _f.normalize(); else _f.set(0, -1, 0);
        let bend = 0;
        for (let it = 0; it < 2; it++) {
          handQuat(_f, _N, A.s, _fwd, _qh);
          _W.copy(A.gripLocal).applyQuaternion(_qh);
          _W.subVectors(_G, _W);
          bend = solve2(_S, _W, ua, fa, _P);
          _f.copy(_u).multiplyScalar(Math.cos(bend)).addScaledVector(_n, -Math.sin(bend));
        }
        _Y.copy(_u).negate(); _Z.copy(_n);
        quatFromYZ(_Y, _Z, _q1);
        setWorldQuat(A.upper, _q1);
        A.elbow.rotation.set(bend, 0, 0);
        setWorldQuat(A.hand, _qh);
      } else {
        // thả tự nhiên, bù độ cúi để tay rủ gần thẳng đứng
        const sw = num(swing[A.side]);
        A.upper.rotation.set((sw + (lean + stoop + pPitch) * 0.85) * DEG, 0, A.s * 0.07);
        A.elbow.rotation.set((10 + Math.max(0, sw) * 0.4) * DEG, 0, 0);
        A.hand.rotation.set(0, A.s * 0.35, 0);
      }
    }

    // ---- quang thúng: treo thẳng đứng + đung đưa ----
    if (pole) {
      const psw = num(pose.pole && pose.pole.swing) * DEG;
      root.getWorldQuaternion(_q2);
      _q1.setFromAxisAngle(AX_X, psw);
      _q2.multiply(_q1);
      setWorldQuat(pole.pivF, _q2);
      setWorldQuat(pole.pivB, _q2);
    }

    root.updateMatrixWorld(true);
    return body;
  }

  const wp = (o) => { o.getWorldPosition(_v1); return fromThree(_v1); };

  function measure() {
    root.updateMatrixWorld(true);
    return {
      handL: wp(arms[0].hand), handR: wp(arms[1].hand),
      gripL: wp(arms[0].grip), gripR: wp(arms[1].grip),
      footL: wp(legs[0].ankle), footR: wp(legs[1].ankle),
      head: wp(skullG),
      eyeL: wp(eyes.L), eyeR: wp(eyes.R),
    };
  }

  function poleTips() {
    if (!pole) return null;
    root.updateMatrixWorld(true);
    return { front: wp(pole.tipF), back: wp(pole.tipB) };
  }

  const body = { id, root, dims, setPose, measure, poleTips, triangles };
  setPose({});
  return body;
}
