import * as THREE from 'three';

// ===== Hệ trục: dữ liệu Z-up (x đông, y bắc, z lên) → three Y-up =====
export function toThree(p) {
  return new THREE.Vector3(p[0], p[2] ?? 0, -p[1]);
}
// heading độ, 0 = +Y dữ liệu (= -Z three), dương CCW nhìn từ trên
export function headingToRotY(heading) {
  return THREE.MathUtils.degToRad(heading || 0);
}
export function placeData(obj, p, heading = 0) {
  obj.position.copy(toThree(p));
  obj.rotation.y = headingToRotY(heading);
  return obj;
}

// ===== Ngẫu nhiên tất định =====
export function hash(str) {
  let h = 0x811c9dc5;
  const s = String(str);
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}
export function rng(seedStr) {
  let a = (hash(seedStr) ^ Math.imul(1642, 0x9e3779b1)) >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ===== Bảng màu =====
export const PALETTE = {
  brick_old: '#9a5a3c', brick_yard: '#a4664a', earth: '#7b6247', grass: '#5d6b3a',
  wood_dark: '#4a3222', wood: '#6e4a30', roof_tile: '#8e4a2e', lime_wall: '#cdbfa3',
  stone: '#8a8478', water: '#1d2a2c', bamboo: '#6f7d3c', rattan: '#a07d4c',
  earthenware: '#6b4027', laterite: '#a0582e', tile_floor: '#b0603e',
  thatch_dark: '#3d3324', moss: '#4b5a2c', leaf: '#2f4a22'
};

// ===== Tiện ích vẽ canvas =====
function makeCanvas(S) {
  if (typeof document !== 'undefined') {
    const c = document.createElement('canvas');
    c.width = c.height = S;
    return c;
  }
  return new OffscreenCanvas(S, S);
}
function rgbOf(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
// biến thiên độ sáng quanh màu gốc
function vary(hex, amt, r) {
  const [R, G, B] = rgbOf(hex);
  const k = 1 + (r() - 0.5) * 2 * amt;
  const c = (v) => Math.max(0, Math.min(255, Math.round(v * k * (1 + (r() - 0.5) * 0.06))));
  return `rgb(${c(R)},${c(G)},${c(B)})`;
}
function fill(ctx, S, color) {
  ctx.fillStyle = color;
  ctx.fillRect(0, 0, S, S);
}
function speckle(ctx, S, r, n, hex, amt, size, alpha) {
  ctx.globalAlpha = alpha;
  for (let i = 0; i < n; i++) {
    ctx.fillStyle = vary(hex, amt, r);
    const s = size * (0.5 + r());
    ctx.fillRect(r() * S, r() * S, s, s);
  }
  ctx.globalAlpha = 1;
}
// vết loang tròn mềm, vẽ lặp 9 ô để khớp biên
function blotch(ctx, S, r, n, hex, rmin, rmax, alpha) {
  const [R, G, B] = rgbOf(hex);
  for (let i = 0; i < n; i++) {
    const x = r() * S, y = r() * S, rad = rmin + r() * (rmax - rmin), a = alpha * (0.5 + r() * 0.5);
    for (let dx = -S; dx <= S; dx += S) for (let dy = -S; dy <= S; dy += S) {
      const g = ctx.createRadialGradient(x + dx, y + dy, 0, x + dx, y + dy, rad);
      g.addColorStop(0, `rgba(${R},${G},${B},${a})`);
      g.addColorStop(1, `rgba(${R},${G},${B},0)`);
      ctx.fillStyle = g;
      ctx.fillRect(x + dx - rad, y + dy - rad, rad * 2, rad * 2);
    }
  }
}
// lưới viên gạch (so le nếu stagger), cb vẽ thêm trên từng viên
function bricks(ctx, S, r, rows, cols, mortar, base, amt, stagger, m, cb) {
  fill(ctx, S, mortar);
  const bh = S / rows, bw = S / cols;
  for (let row = 0; row < rows; row++) {
    const off = stagger && row % 2 ? bw / 2 : 0;
    for (let c = -1; c <= cols; c++) {
      const x = c * bw + off + m / 2, y = row * bh + m / 2, w = bw - m, h = bh - m;
      ctx.fillStyle = vary(base, amt, r);
      ctx.fillRect(x, y, w, h);
      if (cb) cb(x, y, w, h);
    }
  }
}
function grain(ctx, S, r, n, hex, amt, alpha) {
  ctx.globalAlpha = alpha;
  for (let i = 0; i < n; i++) {
    const x0 = r() * S, A = 2 + r() * 6, f = 1 + Math.floor(r() * 3), ph = r() * 6.28;
    ctx.strokeStyle = vary(hex, amt, r);
    ctx.lineWidth = 0.6 + r() * 2.2;
    for (const dx of [-S, 0, S]) {
      ctx.beginPath();
      for (let y = 0; y <= S; y += 8) {
        const x = x0 + dx + A * Math.sin((y / S) * f * Math.PI * 2 + ph);
        y ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

// ===== Các họa tiết vật liệu (mỗi texture = 1 m × 1 m) =====
const PAINTERS = {
  brick_old(ctx, S, r) {
    bricks(ctx, S, r, 16, 4, '#8a7f6c', PALETTE.brick_old, 0.16, true, Math.max(2, S / 160), (x, y, w, h) => {
      if (r() < 0.12) { ctx.fillStyle = vary('#5e3626', 0.15, r); ctx.fillRect(x, y, w, h); }
      if (r() < 0.18) { // viên mẻ góc
        ctx.fillStyle = vary('#7d7262', 0.1, r);
        const cx = r() < 0.5 ? x : x + w, cy = r() < 0.5 ? y : y + h, s = h * (0.4 + r() * 0.5);
        ctx.beginPath(); ctx.moveTo(cx, cy);
        ctx.lineTo(cx + (cx === x ? s * 1.6 : -s * 1.6), cy); ctx.lineTo(cx, cy + (cy === y ? s : -s));
        ctx.fill();
      }
    });
    speckle(ctx, S, r, 1600, '#3a2418', 0.3, 1.5, 0.25);
    blotch(ctx, S, r, 10, '#2e2a20', 20, 70, 0.18);
  },
  brick_yard(ctx, S, r) {
    bricks(ctx, S, r, 4, 4, '#6f5c4a', PALETTE.brick_yard, 0.14, false, Math.max(3, S / 110));
    speckle(ctx, S, r, 1400, '#5a3022', 0.3, 1.6, 0.25);
    blotch(ctx, S, r, 12, '#3b3326', 20, 60, 0.15);
  },
  earth(ctx, S, r) {
    fill(ctx, S, PALETTE.earth);
    blotch(ctx, S, r, 18, '#5a4632', 25, 80, 0.3);
    speckle(ctx, S, r, 3500, '#8f7860', 0.35, 2, 0.5);
    speckle(ctx, S, r, 1500, '#3e3022', 0.3, 1.5, 0.5);
  },
  grass(ctx, S, r) {
    fill(ctx, S, PALETTE.grass);
    blotch(ctx, S, r, 14, '#3f4a26', 25, 80, 0.35);
    ctx.globalAlpha = 0.55;
    for (let i = 0; i < 2600; i++) {
      const x = r() * S, y = r() * S, l = 3 + r() * 7;
      ctx.strokeStyle = vary(r() < 0.2 ? '#8a8a4a' : '#6b7a40', 0.3, r);
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + (r() - 0.5) * 4, y - l); ctx.stroke();
    }
    ctx.globalAlpha = 1;
  },
  wood(ctx, S, r) {
    fill(ctx, S, PALETTE.wood);
    grain(ctx, S, r, 70, '#4e3220', 0.3, 0.45);
    grain(ctx, S, r, 30, '#8a6244', 0.2, 0.3);
    speckle(ctx, S, r, 600, '#3a2418', 0.3, 1.2, 0.2);
  },
  wood_dark(ctx, S, r) {
    fill(ctx, S, PALETTE.wood_dark);
    grain(ctx, S, r, 70, '#2a1a10', 0.3, 0.5);
    grain(ctx, S, r, 25, '#6a4a32', 0.2, 0.25);
  },
  roof_tile(ctx, S, r) {
    fill(ctx, S, '#4a2a1a');
    const rows = 8, cols = 6, rh = S / rows, tw = S / cols;
    for (let row = rows; row >= -1; row--) { // vẽ dưới lên để hàng trên đè hàng dưới
      const off = row % 2 ? tw / 2 : 0, y = row * rh;
      for (let c = -1; c <= cols; c++) {
        const x = c * tw + off;
        const g = ctx.createLinearGradient(0, y - rh * 0.4, 0, y + rh);
        g.addColorStop(0, vary('#6e3820', 0.1, r));
        g.addColorStop(1, vary(PALETTE.roof_tile, 0.15, r));
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.moveTo(x + 1, y - rh * 0.4);
        ctx.lineTo(x + tw - 1, y - rh * 0.4);
        ctx.lineTo(x + tw - 1, y + rh * 0.55);
        ctx.quadraticCurveTo(x + tw / 2, y + rh * 1.15, x + 1, y + rh * 0.55);
        ctx.closePath(); ctx.fill();
        ctx.strokeStyle = 'rgba(40,20,10,0.6)'; ctx.lineWidth = 1.5; ctx.stroke();
      }
    }
    blotch(ctx, S, r, 14, '#2f3a22', 15, 50, 0.2);
    speckle(ctx, S, r, 1200, '#3a1e12', 0.3, 1.5, 0.25);
  },
  lime_wall(ctx, S, r) {
    fill(ctx, S, PALETTE.lime_wall);
    blotch(ctx, S, r, 22, '#a89676', 30, 110, 0.3);
    blotch(ctx, S, r, 10, '#e0d6c0', 30, 90, 0.35);
    ctx.globalAlpha = 0.18; // vệt ố chảy từ trên xuống
    for (let i = 0; i < 26; i++) {
      ctx.fillStyle = vary('#7a6a50', 0.2, r);
      ctx.fillRect(r() * S, 0, 1 + r() * 4, S * (0.2 + r() * 0.6));
    }
    ctx.globalAlpha = 1;
    speckle(ctx, S, r, 1500, '#8a7a60', 0.3, 1.4, 0.25);
  },
  stone(ctx, S, r) {
    fill(ctx, S, PALETTE.stone);
    blotch(ctx, S, r, 20, '#6a655c', 20, 80, 0.35);
    blotch(ctx, S, r, 10, '#a8a296', 20, 60, 0.3);
    speckle(ctx, S, r, 3000, '#5a564e', 0.4, 1.5, 0.4);
    ctx.strokeStyle = 'rgba(40,38,34,0.4)';
    for (let i = 0; i < 6; i++) {
      let x = r() * S, y = r() * S;
      ctx.lineWidth = 0.8 + r(); ctx.beginPath(); ctx.moveTo(x, y);
      for (let k = 0; k < 6; k++) { x += (r() - 0.5) * 40; y += (r() - 0.5) * 40; ctx.lineTo(x, y); }
      ctx.stroke();
    }
  },
  water(ctx, S, r) {
    fill(ctx, S, PALETTE.water);
    blotch(ctx, S, r, 10, '#0e1618', 30, 90, 0.4);
    ctx.globalAlpha = 0.12;
    for (let i = 0; i < 60; i++) {
      ctx.fillStyle = vary('#4a6266', 0.2, r);
      ctx.fillRect(r() * S, r() * S, 10 + r() * 40, 1);
    }
    ctx.globalAlpha = 1;
  },
  bamboo(ctx, S, r) {
    const n = 8, w = S / n;
    for (let i = 0; i < n; i++) {
      const g = ctx.createLinearGradient(i * w, 0, (i + 1) * w, 0), base = r() < 0.3 ? '#9a9a4a' : PALETTE.bamboo;
      g.addColorStop(0, vary(base, 0.1, r)); g.addColorStop(0.4, vary('#a8b060', 0.1, r)); g.addColorStop(1, vary('#4a5426', 0.1, r));
      ctx.fillStyle = g; ctx.fillRect(i * w, 0, w, S);
      const off = r() * S / 4;
      ctx.fillStyle = 'rgba(50,45,20,0.6)';
      for (let k = 0; k < 4; k++) ctx.fillRect(i * w, (off + k * S / 4) % S, w, 3);
    }
    speckle(ctx, S, r, 500, '#3a3a1a', 0.3, 1.2, 0.2);
  },
  rattan(ctx, S, r) {
    fill(ctx, S, '#4a3520');
    const sp = S / 16;
    ctx.lineWidth = sp * 0.62;
    for (const dir of [1, -1]) {
      for (let i = -32; i <= 48; i++) {
        ctx.strokeStyle = vary(PALETTE.rattan, 0.12, r);
        const x0 = i * sp;
        ctx.beginPath(); ctx.moveTo(x0, 0); ctx.lineTo(x0 + dir * S, S); ctx.stroke();
      }
    }
    speckle(ctx, S, r, 800, '#5a4020', 0.3, 1.2, 0.25);
  },
  earthenware(ctx, S, r) {
    fill(ctx, S, PALETTE.earthenware);
    ctx.globalAlpha = 0.2;
    for (let y = 0; y < S; y += 6 + r() * 10) { ctx.fillStyle = vary('#4a2a18', 0.3, r); ctx.fillRect(0, y, S, 1 + r() * 2); }
    ctx.globalAlpha = 1;
    blotch(ctx, S, r, 14, '#8a5a38', 20, 70, 0.3);
    speckle(ctx, S, r, 900, '#3a2014', 0.3, 1.4, 0.3);
  },
  laterite(ctx, S, r) {
    fill(ctx, S, PALETTE.laterite);
    blotch(ctx, S, r, 18, '#6e3a1e', 20, 70, 0.35);
    for (let i = 0; i < 260; i++) { // lỗ rỗ
      const x = r() * S, y = r() * S, rx = 1.5 + r() * 5, ry = rx * (0.5 + r() * 0.5);
      ctx.fillStyle = 'rgba(200,130,80,0.35)';
      ctx.beginPath(); ctx.ellipse(x + 1, y + 1, rx + 1, ry + 1, 0, 0, 6.283); ctx.fill();
      ctx.fillStyle = vary('#3a1c0e', 0.3, r);
      ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, 6.283); ctx.fill();
    }
  },
  tile_floor(ctx, S, r) {
    bricks(ctx, S, r, 4, 4, '#6d5a48', PALETTE.tile_floor, 0.1, false, Math.max(2, S / 160));
    blotch(ctx, S, r, 12, '#7a3a24', 20, 50, 0.2);
    speckle(ctx, S, r, 900, '#5a2a18', 0.3, 1.3, 0.2);
  },
  thatch_dark(ctx, S, r) {
    fill(ctx, S, PALETTE.thatch_dark);
    ctx.globalAlpha = 0.6;
    for (let i = 0; i < 2200; i++) {
      const x = r() * S, y = r() * S, l = 10 + r() * 30;
      ctx.strokeStyle = vary(r() < 0.25 ? '#6a5a3a' : '#2a2216', 0.3, r);
      ctx.lineWidth = 0.8 + r();
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + (r() - 0.5) * 6, y + l); ctx.stroke();
    }
    ctx.globalAlpha = 1;
  },
  moss(ctx, S, r) {
    fill(ctx, S, PALETTE.moss);
    blotch(ctx, S, r, 20, '#6e7e38', 15, 60, 0.4);
    blotch(ctx, S, r, 14, '#2e3a1a', 15, 50, 0.4);
    speckle(ctx, S, r, 3000, '#7a8a40', 0.4, 1.4, 0.4);
  },
  leaf(ctx, S, r) {
    fill(ctx, S, PALETTE.leaf);
    for (let i = 0; i < 700; i++) {
      const x = r() * S, y = r() * S, l = 6 + r() * 10;
      ctx.fillStyle = vary(r() < 0.3 ? '#4a6a2e' : '#2a4020', 0.25, r);
      ctx.beginPath(); ctx.ellipse(x, y, l, l * 0.42, r() * Math.PI, 0, 6.283); ctx.fill();
    }
  }
};

const ROUGH = { water: 0.15, earthenware: 0.5, lime_wall: 0.95, earth: 0.95, grass: 0.95, stone: 0.85,
  wood: 0.8, wood_dark: 0.78, bamboo: 0.75, leaf: 0.8, tile_floor: 0.82, roof_tile: 0.88 };

// ===== Vật liệu dùng chung (cache theo tên) =====
const _mats = new Map();
export function mat(name) {
  if (_mats.has(name)) return _mats.get(name);
  const S = ['brick_old', 'roof_tile', 'lime_wall', 'rattan'].includes(name) ? 512 : 256;
  const canvas = makeCanvas(S), ctx = canvas.getContext('2d'), r = rng('tex:' + name);
  const painter = PAINTERS[name];
  if (painter) painter(ctx, S, r);
  else { // vật liệu lạ: xám nhiễu
    const hex = '#' + (hash(name) & 0x7f7f7f | 0x404040).toString(16).padStart(6, '0');
    fill(ctx, S, hex); speckle(ctx, S, r, 1500, hex, 0.3, 2, 0.4);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = 4;
  tex.repeat.set(1, 1);
  const m = new THREE.MeshStandardMaterial({ name, map: tex, roughness: ROUGH[name] ?? 0.88, metalness: 0 });
  _mats.set(name, m);
  return m;
}

// ===== UV theo mét (box-projection theo pháp tuyến trội từng đỉnh) =====
export function uvMeters(geometry, scale = 1) {
  if (!geometry.attributes.normal) geometry.computeVertexNormals();
  const p = geometry.attributes.position, n = geometry.attributes.normal;
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const nx = n.getX(i), ny = n.getY(i), nz = n.getZ(i);
    const ax = Math.abs(nx), ay = Math.abs(ny), az = Math.abs(nz);
    let u, v;
    if (ay >= ax && ay >= az) { u = x; v = ny > 0 ? -z : z; }      // mặt ngang
    else if (ax >= az) { u = nx > 0 ? -z : z; v = y; }             // mặt đông/tây
    else { u = nz > 0 ? x : -x; v = y; }                           // mặt bắc/nam
    uv[i * 2] = u / scale; uv[i * 2 + 1] = v / scale;
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return geometry;
}

export function shadowAll(obj, cast = true, receive = true) {
  obj.traverse((o) => { if (o.isMesh) { o.castShadow = cast; o.receiveShadow = receive; } });
  return obj;
}

// ===== Khối cơ bản, đáy tại gốc =====
// w theo x dữ liệu, d theo y dữ liệu, h theo z dữ liệu
export function box(w, d, h, matName, { uvScale = 1 } = {}) {
  const g = new THREE.BoxGeometry(w, h, d);
  g.translate(0, h / 2, 0);
  uvMeters(g, uvScale);
  const m = new THREE.Mesh(g, mat(matName));
  m.castShadow = m.receiveShadow = true;
  return m;
}
export function cyl(rTop, rBot, h, seg = 16, matName = 'stone', { uvScale = 1 } = {}) {
  const g = new THREE.CylinderGeometry(rTop, rBot, h, seg);
  g.translate(0, h / 2, 0);
  const p = g.attributes.position, n = g.attributes.normal, uv = g.attributes.uv;
  const circ = Math.PI * (rTop + rBot);
  for (let i = 0; i < p.count; i++) {
    if (Math.abs(n.getY(i)) > 0.99) uv.setXY(i, p.getX(i) / uvScale, -p.getZ(i) / uvScale); // nắp
    else uv.setXY(i, (uv.getX(i) * circ) / uvScale, (uv.getY(i) * h) / uvScale);          // thân
  }
  uv.needsUpdate = true;
  const m = new THREE.Mesh(g, mat(matName));
  m.castShadow = m.receiveShadow = true;
  return m;
}
