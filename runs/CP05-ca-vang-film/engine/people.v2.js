// people.js — nhân vật stylized + cá vàng cho engine CP05 (three.js r170)
import * as THREE from 'three';

const TAU = Math.PI * 2;
function rand(seed) {
  let s = (seed >>> 0) || 1;
  return () => {
    s = (s + 0x6D2B79F5) >>> 0; let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const clamp = THREE.MathUtils.clamp;
function canvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
function tex(c, srgb = true) {
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; return t;
}
const SPH = new THREE.SphereGeometry(1, 20, 14);
const SPH_S = new THREE.SphereGeometry(1, 10, 8);
const std = (o) => new THREE.MeshStandardMaterial(o);
const phys = (o) => new THREE.MeshPhysicalMaterial(o);

function mesh(geo, mat, parent, p, r, s) {
  const m = new THREE.Mesh(geo, mat);
  if (p) m.position.set(p[0], p[1], p[2]);
  if (r) m.rotation.set(r[0], r[1], r[2]);
  if (s !== undefined && s !== null) { if (typeof s === 'number') m.scale.setScalar(s); else m.scale.set(s[0], s[1], s[2]); }
  parent.add(m); return m;
}
const cap = (r, l, cs = 4, rs = 12) => new THREE.CapsuleGeometry(r, l, cs, rs);
const V2 = (a) => a.map(p => new THREE.Vector2(p[0], p[1]));

// chi thon dần: đỉnh tại 0 (bán kính r1), đáy tại -len (bán kính r2)
function limb(r1, r2, len, seg = 14) {
  const pts = [];
  for (let i = 0; i <= 5; i++) { const a = -Math.PI / 2 + i / 5 * Math.PI / 2; pts.push([r2 * Math.cos(a), -len + r2 * Math.sin(a)]); }
  for (let i = 1; i <= 5; i++) { const a = i / 5 * Math.PI / 2; pts.push([r1 * Math.cos(a), r1 * Math.sin(a)]); }
  pts[0][0] = 0; pts[pts.length - 1][0] = 0;
  const g = new THREE.LatheGeometry(V2(pts), seg); g.computeVertexNormals(); return g;
}

// ---------- Texture vải ----------
function clothTex(base, o = {}, seed = 1) {
  const c = canvas(256, 256), g = c.getContext('2d'), r = rand(seed * 13 + 5);
  g.fillStyle = base; g.fillRect(0, 0, 256, 256);
  if (o.check) for (let y = 0; y < 256; y += 16) for (let x = 0; x < 256; x += 16)
    if (((x + y) / 16) % 2) { g.fillStyle = o.check; g.fillRect(x, y, 16, 16); }
  if (o.phoenix) {
    g.strokeStyle = o.phoenix; g.lineWidth = 3; g.globalAlpha = 0.85;
    for (let k = 0; k < 6; k++) {
      const cx = 20 + r() * 216, cy = 20 + r() * 216, sc = 0.7 + r() * 0.6;
      for (let f = 0; f < 7; f++) {
        const a = -1.2 + f * 0.4;
        g.beginPath(); g.moveTo(cx, cy);
        g.quadraticCurveTo(cx + Math.cos(a) * 30 * sc, cy + Math.sin(a) * 18 * sc, cx + Math.cos(a + 0.5) * 48 * sc, cy + Math.sin(a + 0.5) * 34 * sc);
        g.stroke();
      }
      g.beginPath(); g.arc(cx, cy, 6 * sc, 0, TAU); g.stroke();
    }
    g.globalAlpha = 1;
  }
  if (o.brocade) {
    g.strokeStyle = o.brocade; g.fillStyle = o.brocade; g.lineWidth = 1.6; g.globalAlpha = 0.7;
    for (let y = 0; y < 272; y += 32) for (let x = ((y / 32) % 2) * 16; x < 272; x += 32) {
      g.beginPath(); g.arc(x, y, 8, 0, TAU); g.stroke();
      g.beginPath(); g.arc(x, y, 2.5, 0, TAU); g.fill();
      g.beginPath(); g.moveTo(x - 13, y + 13); g.quadraticCurveTo(x, y + 3, x + 13, y + 13); g.stroke();
    }
    g.globalAlpha = 1;
  }
  for (let i = 0; i < 256; i += 2) { g.fillStyle = `rgba(0,0,0,${0.04 + 0.04 * r()})`; g.fillRect(0, i, 256, 1); }
  for (let i = 0; i < 256; i += 3) { g.fillStyle = `rgba(255,255,255,${0.035 * r()})`; g.fillRect(i, 0, 1, 256); }
  for (let i = 0; i < (o.wear || 0) * 60; i++) {
    g.fillStyle = `rgba(${r() < 0.6 ? '255,238,215' : '35,22,10'},${0.05 + 0.07 * r()})`;
    g.beginPath(); g.ellipse(r() * 256, r() * 256, 4 + r() * 22, 3 + r() * 14, r() * 3, 0, TAU); g.fill();
  }
  if (o.patches) for (const [px, py, w, h, col] of o.patches) {
    g.fillStyle = col; g.fillRect(px, py, w, h);
    g.strokeStyle = 'rgba(30,20,10,.85)'; g.setLineDash([3, 3]); g.lineWidth = 1.4;
    g.strokeRect(px + 2, py + 2, w - 4, h - 4); g.setLineDash([]);
  }
  return tex(c);
}
function cloth(col, o = {}, seed = 1) {
  return phys({
    map: clothTex(col, o, seed), roughness: o.rough ?? 0.88, metalness: o.metal ?? 0,
    sheen: 1, sheenRoughness: o.silk ? 0.35 : 0.75,
    sheenColor: new THREE.Color(o.sheen || '#ffffff').multiplyScalar(o.silk ? 0.55 : 0.2),
    side: THREE.DoubleSide,
  });
}
function fold(geo, amp, freq, seed, y0, y1) {
  const a = geo.attributes.position, ph = seed * 1.7;
  for (let i = 0; i < a.count; i++) {
    const x = a.getX(i), y = a.getY(i), z = a.getZ(i), r = Math.hypot(x, z);
    if (r < 1e-5) continue;
    const an = Math.atan2(x, z), f = clamp((y1 - y) / (y1 - y0), 0, 1);
    const d = amp * (0.25 + 0.75 * f) * (0.65 * Math.sin(an * freq + ph + y * 4) + 0.35 * Math.sin(an * (freq * 2 + 1) - ph + y * 9));
    const k = (r + d) / r; a.setX(i, x * k); a.setZ(i, z * k);
  }
  geo.computeVertexNormals(); return geo;
}
function lathe(pts, seg, amp, freq, seed, zs) {
  const g = new THREE.LatheGeometry(V2(pts), seg); g.rotateY(Math.PI);
  const ys = pts.map(p => p[1]);
  if (amp) fold(g, amp, freq, seed, Math.min(...ys), Math.max(...ys));
  if (zs) g.scale(1, 1, zs);
  g.computeVertexNormals(); return g;
}

// ---------- Da, tóc ----------
function skinTex(base, old, seed) {
  const r = rand(seed * 31 + 7);
  const c = canvas(256, 256), g = c.getContext('2d');
  g.fillStyle = base; g.fillRect(0, 0, 256, 256);
  const spot = (x, y, rad, col) => {
    const gr = g.createRadialGradient(x, y, 0, x, y, rad);
    gr.addColorStop(0, col); gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  };
  spot(42, 140, 24, 'rgba(200,70,60,.28)'); spot(86, 140, 24, 'rgba(200,70,60,.28)');
  spot(50, 118, 11, 'rgba(50,25,15,.22)'); spot(78, 118, 11, 'rgba(50,25,15,.22)');
  spot(64, 150, 9, 'rgba(160,70,60,.15)');
  if (old) for (let i = 0; i < 14; i++) spot(30 + r() * 70, 50 + r() * 70, 2 + r() * 3, 'rgba(70,40,20,.35)');
  const b = canvas(256, 256), h = b.getContext('2d');
  h.fillStyle = '#808080'; h.fillRect(0, 0, 256, 256);
  h.strokeStyle = 'rgba(30,30,30,.7)'; h.lineCap = 'round';
  const n = old ? 4 : 1;
  for (let i = 0; i < n; i++) {
    h.lineWidth = 2; h.beginPath();
    for (let x = 38; x <= 90; x += 2) { const y = 80 + i * 6 + Math.sin(x * 0.18 + i) * 1.5; x === 38 ? h.moveTo(x, y) : h.lineTo(x, y); }
    h.stroke();
  }
  h.lineWidth = 1.4;
  for (const s of [-1, 1]) {
    const ex = 64 + s * 22;
    for (let k = -1; k <= (old ? 1 : 0); k++) { h.beginPath(); h.moveTo(ex, 118 + k * 4); h.lineTo(ex + s * 10, 116 + k * 7); h.stroke(); }
    h.lineWidth = 2; h.beginPath(); h.moveTo(64 + s * 7, 128); h.quadraticCurveTo(64 + s * 12, 140, 64 + s * 13, 152); h.stroke();
  }
  return { map: tex(c), bump: tex(b, false) };
}
function hairTex(base, seed, grey = 0) {
  const r = rand(seed * 17 + 3), c = canvas(128, 128), g = c.getContext('2d');
  g.fillStyle = base; g.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 260; i++) {
    g.strokeStyle = r() < 0.5 ? 'rgba(255,255,255,.18)' : 'rgba(0,0,0,.18)';
    g.lineWidth = 0.6 + r(); const x = r() * 128;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x + (r() - 0.5) * 6, 128); g.stroke();
  }
  for (let i = 0; i < grey * 120; i++) {
    g.strokeStyle = `rgba(215,210,200,${0.35 + 0.4 * r()})`; g.lineWidth = 0.7 + r() * 0.8; const x = r() * 128;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x + (r() - 0.5) * 8, 128); g.stroke();
  }
  return tex(c);
}
function headGeo(R, p) {
  const g = new THREE.SphereGeometry(1, 48, 36), a = g.attributes.position;
  for (let i = 0; i < a.count; i++) {
    let x = a.getX(i), y = a.getY(i), z = a.getZ(i); const ax = Math.abs(x), fr = Math.max(0, z);
    if (y < 0) { const t = -y; x *= 1 - p.jaw * t * t; z += p.chin * t * t * fr; y *= 1 + 0.08 * t * fr; }
    if (z < 0) z *= 1.08;
    if (y > 0.3 && z < 0.2) y *= 1.03;
    const fz = clamp((z - 0.4) * 5, 0, 1);
    const ch = Math.exp(-((ax - 0.55) ** 2 + (y + 0.12) ** 2 + (z - 0.72) ** 2) / 0.025) * p.cheek;
    const sock = Math.exp(-((ax - 0.34) ** 2 + (y - 0.12) ** 2) / 0.014) * fz;
    const brow = Math.exp(-((y - 0.3) ** 2) / 0.008) * Math.exp(-x * x / 0.25) * fz;
    const hol = Math.exp(-((ax - 0.5) ** 2 + (y + 0.4) ** 2) / 0.02) * clamp((z - 0.3) * 5, 0, 1) * p.hollow;
    const k = 1 + ch * 0.07 - hol * 0.05; x *= k; z *= k;
    z -= sock * 0.07; z += brow * 0.035;
    a.setXYZ(i, x * 0.76 * R, y * R, z * 0.92 * R);
  }
  g.computeVertexNormals(); return g;
}

// =====================================================================
export function makePerson(kind = 'fisherman', opts = {}) {
  const state = opts.state || 'poor', seed = opts.seed ?? 1, rnd = rand(seed * 7 + 3);
  const isF = kind === 'fisherman', isW = kind === 'wife', isG = kind === 'guard';
  const H = isW ? 1.52 : isF ? 1.62 : 1.66, S = H / 1.62;
  const wF = isW ? 1.0 : isF ? 0.95 : 1.05;
  const shW = isW ? 0.86 : wF;
  const skinHex = isF ? '#9a6444' : isW ? '#d6a487' : isG ? '#a06a48' : '#b27b58';
  const hairHex = isF ? '#dcd8d0' : isW ? '#211c19' : '#1d1915';
  const sk = skinTex(skinHex, isF || isW, seed);
  const headMat = std({ map: sk.map, bumpMap: sk.bump, bumpScale: isF ? 2.5 : isW ? 1.2 : 0.4, roughness: 0.55 });
  const skin = std({ color: skinHex, roughness: 0.58 });
  const hairMat = std({ map: hairTex(hairHex, seed, isW ? 0.6 : 0), roughness: 0.78 });
  const browMat = std({ color: isF ? '#cfcac0' : '#1c1612', roughness: 0.85 });
  const gold = phys({ color: '#d9a634', metalness: 1, roughness: 0.28, clearcoat: 0.5 });
  const silver = std({ color: '#cfd3d8', metalness: 1, roughness: 0.3 });

  let C;
  if (isF) C = { shirt: cloth('#7d5f43', { wear: 1, patches: [[52, 8, 26, 30, '#5e4632'], [178, 12, 24, 26, '#8d7050']] }, seed), pants: cloth('#4e3e2e', { wear: 0.8 }, seed + 1), roll: true, feet: 'bare', buttons: true };
  else if (isW) {
    if (state === 'rich') C = { shirt: cloth('#2c3b6a', { silk: true, rough: 0.45, sheen: '#9fb0ff', wear: 0.1 }, seed), pants: cloth('#141414', { silk: true, rough: 0.5 }, seed + 1), feet: 'clog', turban: '#151515', bracelet: silver, buttons: true };
    else if (state === 'noble') C = { shirt: cloth('#6e0d1a', { brocade: '#c99a3a', silk: true, rough: 0.5, sheen: '#ff8090' }, seed), pants: cloth('#e9e2d2', { silk: true, rough: 0.5 }, seed + 1), long: true, feet: 'shoe', shoe: '#5a0c16', turban: '#3d0710', velvet: true, pin: true, fan: true, bracelet: gold };
    else if (state === 'queen') C = { shirt: cloth('#c8921e', { phoenix: '#9c1a12', brocade: '#ffe08a', silk: true, rough: 0.42, metal: 0.3, sheen: '#ffd890' }, seed), pants: cloth('#8c1410', { silk: true }, seed + 1), long: true, wide: true, feet: 'shoe', shoe: '#a0161a', crown: true, nails: true, bracelet: gold, trim: cloth('#9a1414', { brocade: '#e7b84a', silk: true }, seed + 2) };
    else C = { shirt: cloth('#6e4c35', { wear: 1, patches: [[56, 8, 22, 26, '#584030'], [182, 10, 20, 22, '#7a5a42']] }, seed), pants: cloth('#29231f', { wear: 0.5 }, seed + 1), feet: 'bare', scarf: true, buttons: true };
  } else if (isG) C = { shirt: cloth('#8a1c18', { brocade: '#b0582a', wear: 0.2 }, seed), pants: cloth('#18181a', {}, seed + 1), feet: 'shoe', shoe: '#1a1a1a', helmet: true, spear: true, belt: true };
  else C = { shirt: cloth('#38465e', { wear: 0.3 }, seed), pants: cloth('#1b1b1d', {}, seed + 1), feet: 'bare', turban: '#1d1d22', buttons: true };

  const G = () => new THREE.Group();
  const root = G(), body = G(); body.scale.setScalar(S); root.add(body);
  const hips = G(); hips.position.y = 0.86; body.add(hips);
  const spine = G(); spine.position.y = 0.06; hips.add(spine);
  const chest = G(); chest.position.y = 0.22; spine.add(chest);
  const neck = G(); neck.position.y = 0.20; chest.add(neck);
  const head = G(); head.position.y = 0.155; head.scale.setScalar(1.14); neck.add(head);

  // ---- thân áo: phủ qua vai và hông ----
  const hem = C.long ? -0.12 : isG ? -0.34 : isW ? -0.28 : -0.24;
  const prof = isW
    ? [[0.2, hem], [0.19, hem * 0.5], [0.15, 0.06], [0.148, 0.12], [0.168, 0.22], [0.162, 0.31], [0.15, 0.37], [0.12, 0.415], [0.065, 0.45], [0.045, 0.462]]
    : [[0.19, hem], [0.18, hem * 0.5], [0.165, 0.02], [0.17, 0.13], [0.185, 0.25], [0.19, 0.33], [0.178, 0.385], [0.135, 0.43], [0.07, 0.457], [0.05, 0.466]].map(p => [p[0] * wF, p[1]]);
  mesh(lathe(prof, 36, 0.007, 7, seed, 0.72), C.shirt, spine);
  if (C.buttons) [[0.03, 0.118], [0.12, 0.118], [0.21, 0.126], [0.3, 0.122]].forEach(([y, z]) =>
    mesh(SPH_S, std({ color: '#2a2018', roughness: 0.6 }), spine, [0, y, z * wF], null, 0.006));
  if (C.belt) mesh(new THREE.TorusGeometry(0.17, 0.022, 8, 28), std({ color: '#141210', roughness: 0.7 }), spine, [0, 0.0, 0], [Math.PI / 2, 0, 0], [wF, 0.74, 1]);
  if (C.long && C.trim) mesh(new THREE.TorusGeometry(0.055, 0.016, 8, 24), C.trim, spine, [0, 0.455, 0], [Math.PI / 2, 0, 0], [1, 0.85, 1]);
  // phần hông quần nằm hẳn trong áo (không lộ khối tối)
  mesh(SPH, C.pants, hips, [0, -0.06, 0], null, [0.14 * wF, 0.09, 0.085]);
  let skirt = null;
  if (C.long) {
    skirt = G(); hips.add(skirt);
    mesh(lathe([[0.17, 0.06], [0.19, -0.1], [0.22, -0.35], [0.25, -0.6], [0.28, -0.82]].map(p => [p[0] * wF, p[1]]), 36, 0.02, 9, seed + 3, 0.82), C.shirt, skirt);
    if (C.trim) mesh(new THREE.TorusGeometry(0.28 * wF, 0.014, 6, 36), C.trim, skirt, [0, -0.81, 0], [Math.PI / 2, 0, 0], [1, 0.82, 1]);
  }

  // ---- tay ----
  const hs = isF ? 1.12 : isW ? 0.9 : 1;
  function hand(wr, side) {
    const h = G(); h.scale.setScalar(hs); wr.add(h);
    mesh(SPH, skin, h, [0, -0.045, 0.004], null, [0.022, 0.05, 0.042]);
    mesh(cap(0.02, 0.045, 3, 8), skin, h, [0, -0.1, 0.008], [0.15, 0, 0], [0.7, 1, 1.15]);
    mesh(cap(0.0105, 0.03, 3, 6), skin, h, [-side * 0.006, -0.05, 0.04], [-0.5, 0, side * 0.2]);
    if (C.nails) for (let k = -1; k <= 1; k++) mesh(new THREE.ConeGeometry(0.006, 0.05, 6), gold, h, [0, -0.15, 0.008 + k * 0.013], [Math.PI, 0, 0]);
    if (C.bracelet) mesh(new THREE.TorusGeometry(0.034, 0.006, 6, 18), C.bracelet, wr, [0, 0.005, 0], [Math.PI / 2, 0, 0], [0.8, 1, 1]);
    return h;
  }
  const am = isW ? 0.85 : wF;
  function arm(side) {
    const sh = G(); sh.position.set(side * 0.152 * shW, 0.165, -0.01); chest.add(sh);
    mesh(limb(0.05 * am, 0.037 * am, 0.25), C.shirt, sh, null, null, [1, 1, 0.92]);
    const el = G(); el.position.y = -0.28; sh.add(el);
    if (C.roll) {
      mesh(new THREE.TorusGeometry(0.04, 0.016, 8, 18), C.shirt, el, [0, -0.03, 0], [Math.PI / 2, 0, 0]);
      mesh(limb(0.034, 0.024, 0.22), skin, el, [0, -0.01, 0]);
    } else if (C.wide) {
      const sl = mesh(lathe([[0.045, 0.03], [0.06, -0.06], [0.09, -0.16], [0.13, -0.27], [0.155, -0.36], [0.15, -0.38]], 28, 0.016, 7, seed + side), C.shirt, el);
      sl.rotation.x = 0.12; sl.scale.set(1, 1, 0.75);
      if (C.trim) mesh(new THREE.TorusGeometry(0.152, 0.011, 6, 28), C.trim, sl, [0, -0.37, 0], [Math.PI / 2, 0, 0]);
      mesh(limb(0.03, 0.022, 0.21), skin, el, [0, -0.01, 0]);
    } else mesh(limb(0.038 * am, 0.03 * am, 0.22), C.shirt, el, [0, -0.01, 0]);
    const wr = G(); wr.position.y = -0.25; el.add(wr);
    hand(wr, side);
    return [sh, el, wr];
  }
  const [sL, eL, wL] = arm(1), [sR, eR, wR] = arm(-1);

  // ---- chân ----
  function leg(side) {
    const th = G(); th.position.set(side * 0.085 * wF, -0.02, 0); hips.add(th);
    mesh(limb(0.07 * wF, 0.055 * wF, 0.38), C.pants, th, [0, 0.0, 0]);
    const kn = G(); kn.position.y = -0.40; th.add(kn);
    if (C.roll) {
      mesh(new THREE.TorusGeometry(0.052, 0.022, 8, 18), C.pants, kn, [0, 0.01, 0], [Math.PI / 2, 0, 0]);
      mesh(limb(0.042, 0.03, 0.34), skin, kn, [0, 0.0, 0]);
    } else if (isW) {
      mesh(new THREE.CylinderGeometry(0.06, 0.088, 0.38, 16, 1, true), C.pants, kn, [0, -0.18, 0]);
      mesh(limb(0.035, 0.028, 0.32), skin, kn, [0, 0, 0]);
    } else mesh(limb(0.054 * wF, 0.045 * wF, 0.34), C.pants, kn, [0, 0, 0]);
    const an = G(); an.position.y = -0.38; kn.add(an);
    const fm = C.feet === 'shoe' ? phys({ color: C.shoe, roughness: 0.6, sheen: 0.6 }) : skin;
    mesh(SPH, fm, an, [0, -0.03, 0.05], null, [0.046, 0.033, 0.118]);
    if (C.feet !== 'shoe') mesh(cap(0.016, 0.05, 2, 6), skin, an, [0, -0.045, 0.15], [0, 0, Math.PI / 2], [1, 1, 0.8]);
    if (C.feet === 'clog') mesh(new THREE.BoxGeometry(0.09, 0.022, 0.25), std({ color: '#8a6a45', roughness: 0.8 }), an, [0, -0.064, 0.05]);
    return [th, kn, an];
  }
  const [tL, kL, aL] = leg(1), [tR, kR, aR] = leg(-1);

  // ---- cổ, đầu ----
  mesh(new THREE.CylinderGeometry(0.036, 0.046, 0.17, 14), skin, neck, [0, 0.05, -0.005]);
  const R = 0.105;
  const hp = isF ? { jaw: 0.3, chin: 0.22, cheek: 1, hollow: 1 } : isW ? { jaw: 0.42, chin: 0.3, cheek: 1.3, hollow: 0.6 } : { jaw: 0.3, chin: 0.2, cheek: 0.6, hollow: 0 };
  mesh(headGeo(R, hp), headMat, head);
  for (const s of [-1, 1]) {
    mesh(SPH, skin, head, [s * 0.079, 0.0, -0.008], [0, s * 0.3, 0], [0.009, 0.027, 0.018]);
    mesh(SPH_S, std({ color: '#7a4b38', roughness: 0.7 }), head, [s * 0.084, -0.002, -0.006], null, [0.004, 0.015, 0.009]);
  }
  // mắt hạnh nhân
  const eyeWhite = std({ color: '#ece4d8', roughness: 0.3 });
  const irisMat = phys({ color: '#2a170c', roughness: 0.15, clearcoat: 1 });
  const pupMat = std({ color: '#050302', roughness: 0.2 });
  const hlMat = new THREE.MeshBasicMaterial({ color: '#ffffff' });
  const lidMat = std({ color: isF ? '#4a2a1a' : '#3a2018', roughness: 0.7 });
  const eyes = [];
  const lidOpen = isF ? 0.8 : isW ? 0.85 : 1;
  for (const s of [-1, 1]) {
    const e = G(); e.position.set(s * 0.028, 0.012, 0.079); e.rotation.z = s * (isW ? 0.12 : 0.05); head.add(e);
    mesh(SPH, eyeWhite, e, null, null, [0.0145, 0.0078, 0.009]);
    mesh(SPH, irisMat, e, [0, 0, 0.0055], null, [0.0066, 0.0066, 0.0042]);
    mesh(SPH_S, pupMat, e, [0, 0, 0.0088], null, [0.003, 0.003, 0.0015]);
    mesh(SPH_S, hlMat, e, [0.0025, 0.0028, 0.0098], null, 0.0015);
    mesh(cap(0.0032, 0.024, 2, 8), lidMat, e, [0, 0.0062, 0.003], [0, 0, Math.PI / 2], [1, 1, 1.4]);
    mesh(cap(0.0018, 0.02, 2, 6), skin, e, [0, -0.0072, 0.003], [0, 0, Math.PI / 2]);
    eyes.push(e);
    const d = isW ? s * 0.22 : isF ? -s * 0.12 : 0;
    mesh(cap(isF ? 0.006 : 0.0045, 0.026, 2, 6), browMat, head, [s * 0.029, 0.036, 0.088], [0, s * 0.25, Math.PI / 2 + d], [1, 1, 0.7]);
  }
  // mũi nhô
  const ns = isF ? 1.15 : isW ? 0.95 : 1;
  const nose = G(); nose.scale.setScalar(ns); head.add(nose);
  mesh(new THREE.ConeGeometry(0.013, 0.042, 12), skin, nose, [0, -0.012, 0.098 / ns], [Math.PI / 2 + 0.45, 0, 0], [0.8, 1, 1]);
  mesh(SPH, skin, nose, [0, -0.03, 0.109 / ns], null, 0.0095);
  for (const s of [-1, 1]) mesh(SPH, skin, nose, [s * 0.011, -0.032, 0.099 / ns], null, [0.008, 0.007, 0.008]);
  // miệng
  const mY = -0.056, mZ = 0.087;
  const lipMat = std({ color: isW ? '#b0645e' : '#9a5a4c', roughness: 0.45 });
  const mouthIn = mesh(SPH, std({ color: '#2a0e0c', roughness: 0.8 }), head, [0, mY - 0.004, mZ - 0.006], null, [0.016, 0.003, 0.008]);
  const rr = isW ? 0.035 : 0.05, arc = isW ? 0.9 : 0.6;
  const lipGeo = (tube) => { const g = new THREE.TorusGeometry(rr, tube, 6, 14, arc); g.rotateZ(Math.PI / 2 - arc / 2); g.scale(1, 1, 0.7); return g; };
  mesh(lipGeo(0.0045), lipMat, head, [0, mY - rr + 0.002, mZ]);
  const lowLip = mesh(lipGeo(0.0055), lipMat, head, [0, mY - rr - 0.006, mZ - 0.001]);
  const lowLipY = lowLip.position.y;

  // ---- tóc nhiều lớp ----
  const shell = (th, rx, sx = 0.8, sy = 1.05, sz = 1.03) => {
    const g = new THREE.SphereGeometry(1, 32, 14, 0, TAU, 0, Math.PI * th); g.scale(sx * R, sy * R, sz * R);
    return mesh(g, hairMat, head, [0, 0.004, -0.004], [rx, 0, 0]);
  };
  const layers = (n, y0) => {
    for (let i = 0; i < n; i++) {
      const u = i / (n - 1) - 0.5;
      mesh(SPH, hairMat, head, [u * 0.07, y0 + 0.01 * (1 - Math.abs(u) * 2), -0.025 - Math.abs(u) * 0.01], [0.3, u * 0.6, u * 0.4], [0.05, 0.022, 0.075]);
    }
  };
  if (isF) {
    shell(0.56, -0.6); layers(3, 0.075);
    // râu chữ V dài + ria mép
    const bd = mesh(new THREE.ConeGeometry(0.032, 0.15, 12), hairMat, head, [0, -0.135, 0.07], [Math.PI - 0.25, 0, 0], [1, 1, 0.55]);
    bd.castShadow = true;
    for (let i = 0; i < 7; i++) {
      const u = i / 6 - 0.5, len = 0.07 + 0.07 * (1 - Math.abs(u) * 2) + rnd() * 0.02;
      mesh(new THREE.ConeGeometry(0.006, len, 5), hairMat, head, [u * 0.055, -0.07 - len / 2, 0.074 - Math.abs(u) * 0.025], [Math.PI + 0.22, 0, u * 0.5]);
    }
    for (const s of [-1, 1]) mesh(cap(0.005, 0.04, 2, 6), hairMat, head, [s * 0.02, -0.05, 0.093], [0, 0, s * 1.15]);
    const hc = canvas(128, 128), hg = hc.getContext('2d');
    hg.fillStyle = '#c4ad82'; hg.fillRect(0, 0, 128, 128);
    for (let y = 0; y < 128; y += 8) { hg.fillStyle = 'rgba(80,60,30,.35)'; hg.fillRect(0, y, 128, 1.5); }
    for (let x = 0; x < 128; x += 4) { hg.fillStyle = `rgba(255,240,200,${0.08 + 0.1 * rnd()})`; hg.fillRect(x, 0, 1, 128); }
    for (let i = 0; i < 25; i++) { hg.fillStyle = 'rgba(60,45,25,.15)'; hg.beginPath(); hg.arc(rnd() * 128, rnd() * 128, 3 + rnd() * 10, 0, TAU); hg.fill(); }
    const cg = new THREE.ConeGeometry(0.24, 0.17, 40, 3, true), ca = cg.attributes.position;
    for (let i = 0; i < ca.count; i++) if (ca.getY(i) < -0.08) {
      const an = Math.atan2(ca.getX(i), ca.getZ(i)), tear = Math.max(0, Math.sin(an * 3 + 1.3)) ** 6;
      ca.setY(i, ca.getY(i) + tear * 0.025 + (rnd() - 0.5) * 0.006);
      const k = 1 - tear * 0.12; ca.setX(i, ca.getX(i) * k); ca.setZ(i, ca.getZ(i) * k);
    }
    cg.computeVertexNormals();
    const hat = mesh(cg, std({ map: tex(hc), roughness: 0.9, side: THREE.DoubleSide }), head, [0, 0.085, -0.005], [-0.12, 0, 0.04]);
    mesh(new THREE.TorusGeometry(0.235, 0.004, 4, 40), std({ color: '#8b7550', roughness: 0.9 }), hat, [0, -0.083, 0], [Math.PI / 2, 0, 0]);
  } else if (isW) {
    shell(0.55, -0.3); layers(3, 0.07);
    for (const s of [-1, 1]) mesh(SPH, hairMat, head, [s * 0.05, 0.045, 0.02], [0, 0, s * 0.5], [0.04, 0.02, 0.06]);
    mesh(SPH, hairMat, head, [0, -0.02, -0.12], null, [0.046, 0.044, 0.04]);
    mesh(new THREE.TorusGeometry(0.036, 0.011, 6, 18), hairMat, head, [0, -0.02, -0.128]);
  } else { shell(0.5, -0.35); layers(3, 0.068); }

  if (C.turban) {
    const tm = C.velvet ? phys({ color: C.turban, roughness: 0.95, sheen: 1, sheenColor: new THREE.Color('#c04060'), sheenRoughness: 0.5 })
      : phys({ color: C.turban, roughness: 0.7, sheen: 0.6, sheenColor: new THREE.Color('#555555') });
    const tg = new THREE.TorusGeometry(0.095, 0.026, 10, 30);
    const ta = tg.attributes.position;
    for (let i = 0; i < ta.count; i++) { const an = Math.atan2(ta.getY(i), ta.getX(i)); const k = 1 + 0.08 * Math.sin(an * 9); ta.setZ(i, ta.getZ(i) * k); }
    tg.computeVertexNormals();
    mesh(tg, tm, head, [0, 0.055, -0.006], [Math.PI / 2 - 0.25, 0, 0], [0.84, 0.99, 1]);
  }
  if (C.pin) {
    mesh(new THREE.CylinderGeometry(0.0025, 0.0025, 0.13, 6), gold, head, [0, -0.015, -0.13], [0, 0, Math.PI / 2 - 0.3]);
    mesh(SPH, gold, head, [0.062, 0.004, -0.13], null, 0.009);
    mesh(SPH, phys({ color: '#b01020', roughness: 0.1, clearcoat: 1 }), head, [0.062, 0.014, -0.13], null, 0.005);
  }
  if (C.crown) {
    const cr = G(); cr.position.set(0, 0.065, -0.01); cr.rotation.x = -0.15; head.add(cr);
    mesh(new THREE.LatheGeometry(V2([[0.088, 0], [0.098, 0.04], [0.112, 0.08], [0.12, 0.095]]), 32), phys({ color: '#d9a634', metalness: 1, roughness: 0.3, side: THREE.DoubleSide }), cr, null, null, [0.85, 1, 1]);
    for (let i = 0; i < 9; i++) {
      const a = i / 9 * TAU, x = Math.sin(a) * 0.112 * 0.85, z = Math.cos(a) * 0.112;
      mesh(new THREE.ConeGeometry(0.01, 0.05 + (i % 2) * 0.03, 6), gold, cr, [x, 0.115 + (i % 2) * 0.015, z]);
      mesh(SPH_S, phys({ color: i % 3 ? '#b4101c' : '#178a5a', roughness: 0.1, clearcoat: 1 }), cr, [x * 1.04, 0.05, z * 1.04], null, 0.008);
    }
    const ws = new THREE.Shape(); ws.moveTo(0, 0); ws.quadraticCurveTo(0.06, 0.07, 0.11, 0.09); ws.quadraticCurveTo(0.07, 0.03, 0.1, 0.0); ws.quadraticCurveTo(0.05, 0.0, 0, 0);
    for (const s of [-1, 1]) mesh(new THREE.ShapeGeometry(ws, 6), phys({ color: '#e0b040', metalness: 1, roughness: 0.3, side: THREE.DoubleSide }), cr, [s * 0.09, 0.06, -0.02], [0, s > 0 ? -0.3 : Math.PI + 0.3, 0]);
  }
  if (C.scarf) {
    const sm = cloth('#3a3330', { check: '#cfc8b8', wear: 0.6 }, seed + 9);
    mesh(new THREE.TorusGeometry(0.058, 0.02, 8, 22), sm, neck, [0, 0.0, 0.004], [Math.PI / 2 + 0.2, 0, 0], [1.05, 0.95, 1]);
    mesh(cap(0.018, 0.1, 3, 8), sm, chest, [0.035, 0.12, 0.112], [0.15, 0, 0.15], [1.3, 1, 0.5]);
  }
  if (C.fan) {
    mesh(new THREE.CircleGeometry(0.16, 18, 0, Math.PI), phys({ color: '#f3ede2', roughness: 0.8, sheen: 1, side: THREE.DoubleSide }), wL, [0, -0.11, 0.02], [0, Math.PI / 2, -Math.PI / 2]);
  }
  if (C.helmet) {
    const hm = phys({ color: '#141210', roughness: 0.35, clearcoat: 0.8 });
    mesh(new THREE.ConeGeometry(0.13, 0.1, 24, 1, true), hm, head, [0, 0.1, -0.005], [-0.08, 0, 0]);
    mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.05, 20, 1, true), hm, head, [0, 0.06, -0.005]);
    mesh(SPH, std({ color: '#b0181a', roughness: 0.8 }), head, [0, 0.16, -0.01], null, 0.018);
  }
  if (C.spear) {
    const sp = G(); sp.position.set(0, -0.08, 0.02); wR.add(sp);
    mesh(new THREE.CylinderGeometry(0.011, 0.013, 2.0, 8), std({ color: '#5a3a20', roughness: 0.7 }), sp, [0, 0.29, 0]);
    mesh(new THREE.ConeGeometry(0.025, 0.2, 4), std({ color: '#b8bcc0', metalness: 1, roughness: 0.3 }), sp, [0, 1.39, 0]);
    mesh(new THREE.ConeGeometry(0.035, 0.08, 8), std({ color: '#a01418', roughness: 0.9 }), sp, [0, 1.27, 0], [Math.PI, 0, 0]);
  }

  root.traverse(o => { if (o.isMesh && o.material !== hlMat) o.castShadow = true; });

  // ---- tư thế ----
  const st = { yaw: 0, pitch: 0, mouth: 0, auto: 0, hx: 0, hy: 0 };
  const groups = [hips, spine, chest, neck, head, sL, eL, wL, sR, eR, wR, tL, kL, aL, tR, kR, aR];
  function applyMouth() {
    const o = clamp(Math.max(st.mouth, st.auto), 0, 1);
    mouthIn.scale.y = 0.003 + 0.011 * o; mouthIn.position.y = mY - 0.004 - 0.005 * o;
    lowLip.position.y = lowLipY - 0.012 * o;
  }
  function applyLook() {
    head.rotation.x = st.hx - st.pitch; head.rotation.y = st.hy + st.yaw * 0.75;
    neck.rotation.y = st.yaw * 0.25;
  }
  function hipHand(s, e, side) { s.rotation.set(0.2, 0, side * 0.6); e.rotation.set(-0.3, 0, -side * 1.3); }

  function pose(name = 'stand', t = 0) {
    for (const g of groups) g.rotation.set(0, 0, 0);
    hips.position.set(0, 0.86, 0); spine.scale.set(1, 1, 1); st.auto = 0;
    const br = Math.sin(t * TAU / 4.2);
    const hun = isF ? 1 : isW ? 0 : 0.15;
    spine.rotation.x = 0.15 * hun; chest.rotation.x = 0.12 * hun; neck.rotation.x = 0.12 * hun;
    head.rotation.x = -0.27 * hun + (isW ? -0.04 : 0);
    if (name !== 'none') { spine.scale.set(1 + 0.012 * br, 1, 1 + 0.02 * br); chest.rotation.x += 0.015 * br; }
    sL.rotation.z = 0.1; sR.rotation.z = -0.1; eL.rotation.x = eR.rotation.x = -0.18;
    const sinW = (f) => Math.sin(t * TAU * f);
    switch (name) {
      case 'walk': {
        const ph = t * TAU * (isW ? 0.95 : 0.75), s = Math.sin(ph), amp = isF ? 0.3 : 0.38;
        tL.rotation.x = -amp * s; tR.rotation.x = amp * s;
        kL.rotation.x = 0.08 + 0.5 * Math.max(0, Math.sin(ph - 1.3));
        kR.rotation.x = 0.08 + 0.5 * Math.max(0, Math.sin(ph + Math.PI - 1.3));
        aL.rotation.x = -tL.rotation.x * 0.4 - kL.rotation.x * 0.3; aR.rotation.x = -tR.rotation.x * 0.4 - kR.rotation.x * 0.3;
        sL.rotation.x = 0.28 * s; sR.rotation.x = -0.28 * s;
        eL.rotation.x = -0.25 - 0.1 * Math.max(0, -s); eR.rotation.x = -0.25 - 0.1 * Math.max(0, s);
        hips.position.y = 0.86 - 0.02 * Math.abs(s); spine.rotation.y = 0.06 * s; hips.rotation.y = -0.05 * s;
        break;
      }
      case 'sit': {
        hips.position.y = 0.47;
        tL.rotation.set(-1.5, 0, 0.08); tR.rotation.set(-1.5, 0, -0.08);
        kL.rotation.x = kR.rotation.x = 1.45; aL.rotation.x = aR.rotation.x = 0.05;
        spine.rotation.x += 0.08;
        sL.rotation.set(-0.4, 0, 0.02); sR.rotation.set(-0.4, 0, -0.02);
        eL.rotation.x = eR.rotation.x = -0.95 - 0.04 * sinW(0.4);
        wL.rotation.z = 0.2; wR.rotation.z = -0.2;
        head.rotation.x += 0.1;
        break;
      }
      case 'kneel': {
        hips.position.y = 0.48;
        kL.rotation.x = kR.rotation.x = 1.52; aL.rotation.x = aR.rotation.x = 1.3;
        spine.rotation.x += 0.22 + 0.04 * br; neck.rotation.x += 0.2;
        sL.rotation.set(-0.7, 0, -0.18); sR.rotation.set(-0.7, 0, 0.18);
        eL.rotation.x = eR.rotation.x = -1.35;
        break;
      }
      case 'pull_net': {
        const c = 0.5 - 0.5 * Math.cos(t * TAU / 2.6);
        tL.rotation.x = -0.3; kL.rotation.x = 0.3 + 0.1 * c; aL.rotation.x = 0.0;
        tR.rotation.x = 0.28; kR.rotation.x = 0.2; aR.rotation.x = -0.4;
        hips.position.y = 0.84 - 0.02 * c; hips.position.z = -0.05 * c;
        spine.rotation.x = 0.4 - 0.5 * c; chest.rotation.x = 0.05;
        sL.rotation.set(-1.3 + 0.7 * c, 0, -0.18); sR.rotation.set(-1.3 + 0.7 * c, 0, 0.18);
        eL.rotation.x = eR.rotation.x = -0.15 - 0.9 * c;
        head.rotation.x = -0.1 + 0.1 * c;
        break;
      }
      case 'bow': {
        const d = 0.5 - 0.5 * Math.cos(t * TAU / 2.2);
        spine.rotation.x += 0.4 + 0.25 * d; chest.rotation.x += 0.12; neck.rotation.x += 0.15;
        tL.rotation.x = tR.rotation.x = 0.1 + 0.1 * d; kL.rotation.x = kR.rotation.x = 0.06;
        sL.rotation.set(-0.55 - 0.2 * d, 0, -0.2); sR.rotation.set(-0.55 - 0.2 * d, 0, 0.2);
        eL.rotation.x = eR.rotation.x = -1.1;
        break;
      }
      case 'point': {
        sR.rotation.set(-1.45 + 0.03 * sinW(0.5), 0, -0.12); eR.rotation.x = -0.1;
        hipHand(sL, eL, 1); spine.rotation.y = -0.12; head.rotation.y = -0.1;
        st.auto = 0.15 + 0.15 * Math.abs(sinW(1.8));
        break;
      }
      case 'yell': {
        spine.rotation.x += 0.15; chest.rotation.x -= 0.05; neck.rotation.x -= 0.08; head.rotation.x -= 0.12;
        sR.rotation.set(-1.75 + 0.15 * sinW(1.3), 0, -0.2); eR.rotation.x = -0.35;
        hipHand(sL, eL, 1);
        tL.rotation.x = -0.15; kL.rotation.x = 0.1; tR.rotation.x = 0.12;
        st.auto = 0.55 + 0.4 * Math.abs(sinW(1.4));
        break;
      }
      case 'throne': {
        hips.position.y = 0.47;
        tL.rotation.set(-1.45, 0, 0.14); tR.rotation.set(-1.45, 0, -0.14);
        kL.rotation.x = kR.rotation.x = 1.4; aL.rotation.x = aR.rotation.x = 0.05;
        spine.rotation.x = -0.06; chest.rotation.x = -0.02; neck.rotation.x = 0; head.rotation.x = -0.1;
        sL.rotation.set(0.05, 0, 0.26); sR.rotation.set(0.05, 0, -0.26);
        eL.rotation.x = eR.rotation.x = -1.45;
        break;
      }
      case 'none': break;
      default:
        sL.rotation.x = 0.03 * br; sR.rotation.x = 0.03 * br;
        if (isG) { sR.rotation.z = -0.12; eR.rotation.x = -0.35; }
        break;
    }
    if (skirt) {
      const avg = (tL.rotation.x + tR.rotation.x) / 2;
      skirt.rotation.x = avg * 0.85;
      skirt.scale.y = Math.min(1 - 0.45 * Math.min(1, Math.abs(avg) / 1.5), hips.position.y / 0.84);
    }
    const b = ((((t * 0.23 + seed * 0.37) % 1) + 1) % 1) < 0.035 ? 1 : 0;
    for (const e of eyes) e.scale.y = b ? 0.15 : lidOpen;
    st.hx = head.rotation.x; st.hy = head.rotation.y;
    applyLook(); applyMouth();
  }
  pose('stand', 0);

  return {
    root,
    pose,
    talk(open) { st.mouth = clamp(open || 0, 0, 1); applyMouth(); },
    look(yaw = 0, pitch = 0) { st.yaw = yaw; st.pitch = pitch; applyLook(); },
    headWorld() { root.updateWorldMatrix(true, true); return head.getWorldPosition(new THREE.Vector3()); },
  };
}

// =====================================================================
export function makeFish() {
  const root = new THREE.Group(), bodyG = new THREE.Group(); bodyG.scale.setScalar(1.4); root.add(bodyG);
  const c = canvas(256, 256), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 256, 0);
  gr.addColorStop(0, '#f6c75a'); gr.addColorStop(0.5, '#a8650e'); gr.addColorStop(1, '#f6c75a');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  for (let row = 0; row < 18; row++) for (let col = 0; col < 20; col++) {
    const x = col * 12.8 + (row % 2) * 6.4, y = row * 14.2 + 6;
    g.strokeStyle = 'rgba(90,40,5,.55)'; g.lineWidth = 1.4;
    g.beginPath(); g.arc(x, y, 7.5, 0.15, Math.PI - 0.15); g.stroke();
    g.strokeStyle = 'rgba(255,240,180,.35)'; g.lineWidth = 1;
    g.beginPath(); g.arc(x, y - 1.5, 5, 0.4, Math.PI - 0.4); g.stroke();
  }
  const sTex = tex(c);
  const bodyMat = phys({
    map: sTex, emissiveMap: sTex, emissive: new THREE.Color('#ff9a1e'), emissiveIntensity: 0.4,
    metalness: 0.6, roughness: 0.32, iridescence: 0.7, iridescenceIOR: 1.3, iridescenceThicknessRange: [200, 600],
    clearcoat: 0.6, clearcoatRoughness: 0.2,
  });
  const finMat = phys({
    color: '#ffc46a', emissive: new THREE.Color('#ff8a1a'), emissiveIntensity: 0.5, roughness: 0.4,
    transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false, iridescence: 0.5,
  });

  const pts = [[0.0, 0], [0.007, 0.004], [0.012, 0.03], [0.028, 0.07], [0.04, 0.12], [0.043, 0.16], [0.038, 0.195], [0.028, 0.222], [0.014, 0.24], [0.0, 0.25]];
  const bg = new THREE.LatheGeometry(V2(pts), 32);
  bg.rotateY(-Math.PI / 2); bg.rotateZ(-Math.PI / 2); bg.translate(-0.13, 0, 0); bg.scale(1, 1.2, 0.55);
  { const a = bg.attributes.position; for (let i = 0; i < a.count; i++) { const y = a.getY(i); if (y < 0) a.setY(i, y * 1.12); } }
  bg.computeVertexNormals();
  const bodyM = mesh(bg, bodyMat, bodyG); bodyM.castShadow = true;
  const bOrig = Float32Array.from(bg.attributes.position.array);
  const bend = (x) => 0.022 * Math.pow(clamp((0.08 - x) / 0.21, 0, 1), 2);

  // đuôi lụa dài, chẻ đôi
  const L = 0.24, tg = new THREE.PlaneGeometry(1, 2, 18, 10), tpa = tg.attributes.position;
  for (let i = 0; i < tpa.count; i++) {
    const u = tpa.getX(i) + 0.5, v = tpa.getY(i) / 2;
    const w = 0.012 + 0.1 * Math.pow(u, 0.8);
    const x = -u * L * (1 - 0.32 * u * Math.pow(1 - Math.abs(v), 2));
    tpa.setXYZ(i, x, v * w - 0.01 * u * u, 0);
  }
  const tOrig = Float32Array.from(tpa.array);
  const tail = new THREE.Group(); tail.position.x = -0.125; bodyG.add(tail);
  mesh(tg, finMat, tail);
  const ds = new THREE.Shape(); ds.moveTo(0.06, 0); ds.quadraticCurveTo(0.02, 0.06, -0.05, 0.06); ds.quadraticCurveTo(-0.08, 0.03, -0.09, 0); ds.lineTo(0.06, 0);
  mesh(new THREE.ShapeGeometry(ds, 10), finMat, bodyG, [0, 0.046, 0]);
  const as = new THREE.Shape(); as.moveTo(0.0, 0); as.quadraticCurveTo(-0.03, -0.045, -0.085, -0.04); as.lineTo(-0.06, 0); as.lineTo(0, 0);
  mesh(new THREE.ShapeGeometry(as, 8), finMat, bodyG, [-0.02, -0.045, 0]);
  const ps = new THREE.Shape(); ps.moveTo(0, 0); ps.quadraticCurveTo(-0.02, -0.025, -0.055, -0.022); ps.quadraticCurveTo(-0.03, 0.0, 0, 0.004);
  const pect = [];
  for (const s of [-1, 1]) { const p = new THREE.Group(); p.position.set(0.055, -0.018, s * 0.02); bodyG.add(p); mesh(new THREE.ShapeGeometry(ps, 6), finMat, p); pect.push([p, s]); }
  const eyeW = phys({ color: '#d8b060', metalness: 0.8, roughness: 0.3 });
  const eyeB = phys({ color: '#050404', roughness: 0.05, clearcoat: 1 });
  const hl = new THREE.MeshBasicMaterial({ color: '#ffffff' });
  for (const s of [-1, 1]) {
    const e = new THREE.Group(); e.position.set(0.086, 0.012, s * 0.0155); bodyG.add(e);
    mesh(SPH, eyeW, e, null, null, [0.0135, 0.0135, 0.008]);
    mesh(SPH, eyeB, e, [0, 0, s * 0.004], null, [0.011, 0.011, 0.006]);
    mesh(SPH_S, hl, e, [0.003, 0.004, s * 0.0098], null, 0.0022);
    mesh(SPH_S, hl, e, [-0.004, -0.003, s * 0.0095], null, 0.001);
  }
  mesh(new THREE.TorusGeometry(0.006, 0.0022, 6, 12), std({ color: '#6a2a0a', roughness: 0.5 }), bodyG, [0.12, -0.004, 0], [0, Math.PI / 2, 0], [1, 0.7, 1]);
  const hc = canvas(64, 64), hgc = hc.getContext('2d'), rg = hgc.createRadialGradient(32, 32, 0, 32, 32, 32);
  rg.addColorStop(0, 'rgba(255,210,120,0.9)'); rg.addColorStop(0.35, 'rgba(255,170,60,0.35)'); rg.addColorStop(1, 'rgba(255,140,30,0)');
  hgc.fillStyle = rg; hgc.fillRect(0, 0, 64, 64);
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex(hc), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
  halo.scale.set(1.0, 0.62, 1); halo.position.x = -0.05; root.add(halo);
  const light = new THREE.PointLight('#ffb048', 1.5, 3, 2); light.position.set(0, 0.07, 0); root.add(light);

  const A = 0.02, W = 6.5, K = 18;
  function update(t = 0) {
    const pa = bg.attributes.position, arr = pa.array;
    for (let i = 0; i < pa.count; i++) {
      const x = bOrig[i * 3], w = Math.pow(clamp((0.05 - x) / 0.18, 0, 1), 1.5);
      arr[i * 3 + 2] = bOrig[i * 3 + 2] + A * Math.sin(W * t + K * x) * w + bend(x);
    }
    pa.needsUpdate = true; bg.computeVertexNormals();
    const xt = -0.125, ph = W * t + K * xt;
    tail.position.z = A * Math.sin(ph) + bend(xt);
    tail.rotation.y = -A * K * Math.cos(ph) * 0.8 - 0.15;
    const ta = tg.attributes.position, tarr = ta.array;
    for (let i = 0; i < ta.count; i++) {
      const x = tOrig[i * 3], y = tOrig[i * 3 + 1], u = -x / L;
      tarr[i * 3 + 2] = Math.sin(W * 1.1 * t - u * 7 + y * 10) * 0.035 * Math.pow(u, 1.3);
    }
    ta.needsUpdate = true; tg.computeVertexNormals();
    for (const [p, s] of pect) p.rotation.y = s * (0.5 + 0.35 * Math.sin(t * 5 + s));
    bodyG.rotation.y = 0.05 * Math.sin(W * t * 0.5);
    bodyG.position.y = 0.008 * Math.sin(t * 1.7);
  }
  function glow(k = 1) {
    k = clamp(k, 0, 1);
    bodyMat.emissiveIntensity = 0.12 + 0.7 * k;
    finMat.emissiveIntensity = 0.15 + 0.8 * k;
    finMat.opacity = 0.42 + 0.2 * k;
    halo.material.opacity = 0.6 * k; halo.visible = k > 0.02;
    light.intensity = 2.0 * k; light.visible = k > 0.02;
  }
  glow(1); update(0);
  return { root, update, glow };
}
