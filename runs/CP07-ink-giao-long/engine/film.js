// CP07 · "Giao long sông Hồng" — cảnh thủy mặc Việt Nam, vẽ bằng code theo manifest (film.json).
// Bút mực: ink.js, giấy dó + loang mực: comp.js, núi/lau/vòng gợn: land.js, con dấu: seal.js
// (Lemo-Opuscar 439b98af, MIT, LemoLab). Cảnh, bố cục, đê, tre, giao long, nước ngược dòng: viết mới cho CP07.
// Giao diện cho harness: window.setup(), window.renderFrame(t) với t = giây tính từ đầu phim.
import { mk, draw, drawSeq, mass, blot, TONE } from './ink.js';
import { makeComp, layerSet } from './comp.js';
import { ridgeFn, mountainLayer, reed, ripple } from './land.js';
import { seal } from './seal.js';
import { clamp, lerp, mulberry, vnoise, ss, eio } from '/core/lib.js';

const W = 1920, H = 1080, OX = -120, OY = -80, CW = 2700, CH = 1260;  // vùng thế giới được cache
const PAPER = [0.949, 0.925, 0.871];                                 // #F2ECDE
let FILM, comp, A, B;
const twos = t => Math.floor(t * 12) / 12;                            // dáng hình bước 12 fps (STYLE.md §5)

function cacheSet() {
  const mkc = () => { const c = document.createElement('canvas'); c.width = CW; c.height = CH; const x = c.getContext('2d'); x.setTransform(1, 0, 0, 1, -OX, -OY); return [c, x]; };
  const [wet, cw] = mkc(), [dry, cd] = mkc(), [col, cc] = mkc();
  return { wet, dry, col, ink: { wet: cw, dry: cd, col: cc }, cw, cd, cc };
}
function blit(L, C) { L.cw.drawImage(C.wet, OX, OY); L.cd.drawImage(C.dry, OX, OY); L.cc.drawImage(C.col, OX, OY); }

// ——— Camera ———
function camera(sh, tl) {
  const u = clamp(tl / sh.dur_s), a = sh.camera.amount, mv = sh.camera.move;
  let s = 1, tx = 0, ty = 0;
  if (mv === 'pan_rl') tx = lerp(-a * 420, 0, eio(u));
  else if (mv === 'push_in') { s = 1 + a * 0.12 * ss(u); }
  else if (mv === 'pull_back') { s = 1 + a * 0.12 * (1 - ss(u)); }
  else if (mv === 'tilt_down') ty = lerp(0, -a * 160, eio(u));
  else tx = -a * 30 * u;
  if (mv === 'push_in' || mv === 'pull_back') { tx = (1 - s) * W * 0.5; ty = (1 - s) * H * 0.55; }
  return { s, tx, ty };
}

// ——— Shared motifs ———
function mistVeil(c, sh, tl, seed, yBand = [380, 760]) {   // sương: lớp màu giấy phủ lên mực, trôi chậm
  const R = mulberry(seed), n = 7;
  for (let i = 0; i < n; i++) {
    const y = lerp(yBand[0], yBand[1], R()), x0 = R() * CW + OX, rx = 500 + R() * 700, ry = 40 + R() * 70;
    const x = x0 + tl * (8 + R() * 14) * (R() < .5 ? -1 : 1);
    const a = sh.mist * (0.35 + 0.35 * R()) * (0.8 + 0.2 * Math.sin(tl * 0.4 + i));
    c.save(); c.translate(x, y); c.scale(1, ry / rx);
    const g = c.createRadialGradient(0, 0, 0, 0, 0, rx);
    const p = PAPER.map(v => Math.round(v * 255)).join(',');
    g.addColorStop(0, `rgba(${p},${clamp(a)})`); g.addColorStop(1, `rgba(${p},0)`);
    c.fillStyle = g; c.beginPath(); c.arc(0, 0, rx, 0, 7); c.fill(); c.restore();
  }
}

function bambooClump(L, x, y, h, seed, k = 1) {           // lũy tre: thân đốt + nhánh lá chữ 个/介
  const R = mulberry(seed), S = [];
  const nC = 7;
  for (let c = 0; c < nC; c++) {
    const bx = x + (c - nC / 2) * 26 + (R() - .5) * 18, lean = (R() - .45) * 0.22, hh = h * (0.7 + R() * 0.35);
    const segs = 7, w = (9 + R() * 4) * k;
    for (let i = 0; i < segs; i++) {
      const u0 = i / segs + 0.012, u1 = (i + 1) / segs - 0.012;
      const P = u => [bx + Math.sin(u * 1.4) * lean * hh * 0.5 + lean * hh * u * u, y - hh * u];
      S.push(mk([P(u0), P((u0 + u1) / 2), P(u1)], { w: w * (1 - i * 0.06), tone: .62 + R() * .2, dry: .3, wet: .45, prof: 'even', darkDir: [1, 0], side: .7, seed: seed * 1000 + c * 20 + i }));
      if (i > 0) { const p = P(u0 - 0.012); S.push(mk([[p[0] - w * .7, p[1] + 1], [p[0] + w * .7, p[1] - 1]], { w: 3.2, tone: .9, dry: .4, prof: 'lens', seed: seed * 3000 + c * 20 + i })); }
    }
    const nl = 3 + Math.floor(R() * 3);                     // cụm lá ở nửa trên
    for (let j = 0; j < nl; j++) {
      const u = 0.55 + R() * 0.45, p = [bx + lean * hh * u * u, y - hh * u], dir = R() < .5 ? -1 : 1;
      for (let l = 0; l < 3 + Math.floor(R() * 2); l++) {
        const ang = (dir > 0 ? 0.25 : Math.PI - 0.25) + (l - 1.5) * 0.32 * dir + (R() - .5) * .2, len = (55 + R() * 40) * k;
        const e = [p[0] + Math.cos(ang) * len, p[1] + Math.sin(ang) * len * .55 + len * .25];
        S.push(mk([p, [lerp(p[0], e[0], .5), lerp(p[1], e[1], .45) - 4], e], { w: (13 + R() * 6) * k, tone: .7 + R() * .25, dry: .22, wet: .5, prof: 'nail', seed: seed * 5000 + c * 50 + j * 7 + l }));
      }
    }
  }
  return S;
}

// Đê đất chéo từ giữa xuống góc phải: thân mực đạm + nét đậm mép đỉnh + cỏ
function dykeDiag(L, R, seed, ink) {
  const top = x => lerp(820, 690, clamp((x - 900) / 1700)) + Math.sin(x * .004 + seed) * 10;
  const poly = []; for (let x = 860; x <= 2600; x += 40) poly.push([x, top(x)]);
  poly.push([2600, 1200], [700, 1200], [760, 940]);
  mass(L.wet, poly, .30 * ink, 6, seed, [0, 690, 0, 1180, 1, .15]);
  const crest = []; for (let x = 880; x <= 2580; x += 110) crest.push([x, top(x) + 4, 0.8 + 0.4 * vnoise(x * .01)]);
  const S = [mk(crest, { w: 22, tone: .62 * ink + .15, darkDir: [0, -1], side: .8, dry: .45, wet: .6, prof: 'robe', seed: seed * 7 })];
  S.push(mk([[860, 830], [800, 900], [770, 980], [760, 1100]], { w: 16, tone: .55, darkDir: [-1, 0], side: .7, dry: .5, wet: .5, prof: 'brush', seed: seed * 9 }));
  for (let i = 0; i < 46; i++) {                           // cỏ trên mặt đê
    const x = 900 + R() * 1650, y = top(x) + 2;
    S.push(mk([[x, y], [x + (R() - .3) * 8, y - 10 - R() * 16]], { w: 2.4, tone: .85, dry: .5, prof: 'tip', seed: seed * 100 + i }));
  }
  return { S, top };
}

// ——— Scene builders ———
function sceneBank(sh, opts = {}) {
  const sd = opts.seed || 11, ink = sh.ink * (opts.inkK || 1), C = cacheSet(), R = mulberry(sd), E = new Set(sh.elements);
  const L = C.ink;
  const reveal = [];   // nét được vẽ dần lúc mở phim
  if (E.has('far_hills')) {
    const far = ridgeFn([[300, 210, 230], [700, 150, 300], [1500, 250, 260], [2050, 190, 330]], 520, sd, 22);
    const cv = mountainLayer({ W: CW, H: CH, x0: OX, ridge: x => far(x) - OY, depth: 300, tone: TONE.qing * (0.6 + ink * .6), rim: .55, rimW: 12, mist: .9 + sh.mist * .3, seed: sd });
    L.wet.save(); L.wet.setTransform(1, 0, 0, 1, 0, 0); L.wet.drawImage(cv, 0, 0); L.wet.restore();
    const mid = ridgeFn([[-40, 140, 160], [260, 90, 200]], 600, sd + 3, 14);
    const cv2 = mountainLayer({ W: CW, H: CH, x0: OX, ridge: x => mid(x) - OY, depth: 170, tone: TONE.dan * (0.5 + ink * .5), rim: .8, rimW: 10, mist: 1.1, seed: sd + 3, xmask: x => clamp((620 - x) / 300) });
    L.wet.save(); L.wet.setTransform(1, 0, 0, 1, 0, 0); L.wet.drawImage(cv2, 0, 0); L.wet.restore();
  }
  // bờ xa: vài nét khô nằm ngang
  for (let i = 0; i < 5; i++) { const x = -100 + i * 520 + R() * 120, y = 632 + R() * 18; draw(L, mk([[x, y], [x + 260 + R() * 220, y + (R() - .5) * 6]], { w: 5, tone: .28, dry: .85, wet: .2, prof: 'even', seed: sd * 50 + i })); }
  let dyk = null;
  if (E.has('dyke')) { dyk = dykeDiag(L, R, sd, ink); reveal.push(...dyk.S); }
  if (E.has('bamboo') && dyk) { reveal.push(...bambooClump(L, 1680, dyk.top(1680) + 6, 430, sd + 5), ...bambooClump(L, 2120, dyk.top(2120) + 6, 360, sd + 9, .85)); }
  if (E.has('boat')) {
    mass(L.wet, [[520, 700], [700, 700], [680, 714], [540, 714]], .55, 1.5, sd);
    reveal.push(mk([[560, 698], [600, 690], [640, 698]], { w: 6, tone: .8, dry: .3, prof: 'lens', seed: sd * 77 }));
  }
  const reeds = [];
  if (E.has('reeds')) for (let i = 0; i < 11; i++) reeds.push({ x: -60 + i * 52 + R() * 30, h: 260 + R() * 220, seed: sd * 30 + i, bend: .15 + R() * .25, ph: R() * 6 });
  // phần tĩnh vào cache khi phim không cần vẽ dần
  const painted = !opts.paintIn;
  if (painted) for (const s of reveal) draw(L, s);
  return {
    sh, C,
    draw(LL, tl) {
      const t2 = twos(tl);
      if (painted) blit(LL, C);
      else {
        // núi/bờ xa đã có trong cache; đê, tre được vẽ ra theo thứ tự nét trong 4,5 s đầu
        blit(LL, C);
        const p = clamp((tl - 0.6) / 4.5);
        if (p >= 1 && !this.baked) { for (const s of reveal) draw(L, s); this.baked = true; }
        if (!this.baked) drawSeq(LL.ink, reveal, ss(p));
      }
      // vệt nước khô trôi theo dòng
      for (let i = 0; i < 7; i++) {
        const R2 = mulberry(sd * 900 + i), y = 690 + R2() * 300, x = -200 + R2() * 2400 + tl * sh.flow * 40, len = 180 + R2() * 260;
        draw(LL.ink, mk([[x, y], [x + len * .5, y + (R2() - .5) * 4], [x + len, y]], { w: 3.2, tone: .3, dry: .9, wet: .1, prof: 'lens', seed: sd * 700 + i }), 1, .6);
      }
      for (const r of reeds) reed(LL.ink, r.x, 1150, r.h, 1.15, r.seed, r.bend + Math.sin(t2 * 1.1 + r.ph) * .06, .82);
      if (opts.ring) { const age = tl - opts.ring; if (age > 0) ripple(LL.ink, 980 + 4 * age, 900, 14 + 120 * Math.sqrt(age), clamp(1 - age / 4.5), 5, .2, 3.2); }
      mistVeil(LL.cc, sh, tl, sd, [470, 760]);
      if (opts.title) inscription(LL, opts.title, tl);
    },
  };
}

function sceneRipples(sh) {
  const sd = 23, R = mulberry(sd), C = cacheSet(), L = C.ink, ink = sh.ink;
  for (let i = 0; i < 4; i++) { const x = -100 + i * 700 + R() * 200, y = 150 + R() * 20; draw(L, mk([[x, y], [x + 400 + R() * 300, y + 3]], { w: 6, tone: .22, dry: .85, wet: .3, prof: 'even', seed: sd * 40 + i })); }
  const v = -sh.flow * 70;                                   // px/s, dương = trôi sang trái (ngược dòng)
  const N = 17, rows = [];
  for (let r = 0; r < N; r++) {
    const f = r / (N - 1), y = 300 + 760 * Math.pow(f, 1.25), A = 4 + 12 * f, lam = 300 - 120 * f, segs = [];
    let x = -250 + R() * 200;
    while (x < 2300 + 900) { const len = 260 + R() * 520; segs.push([x, x + len]); x += len + 40 + R() * 160 * (1 - f); }
    rows.push({ y, A, lam, f, segs, ph: R() * 6 });
  }
  const strokes = rows.map((rw, i) => rw.segs.map(([a, b], j) => {
    const P = []; for (let x = a; x <= b; x += 24) P.push([x, rw.y + rw.A * Math.sin((x / rw.lam) * 6.283 + rw.ph), 0.8 + 0.4 * vnoise(x * .01 + i)]);
    return mk(P, { w: 2.6 + rw.f * 4.2, tone: (.32 + .5 * rw.f) * (0.6 + ink * .6), dry: .5, wet: .35, prof: 'lens', seed: sd * 1000 + i * 50 + j });
  }));
  const rings = []; for (let k = 0; k < 14; k++) rings.push({ t0: 0.3 + k * 0.72 + R() * .4, x: 200 + R() * 1600, y: 420 + R() * 560, seed: k + 3 });
  return {
    sh, C,
    draw(LL, tl) {
      blit(LL, C);
      const dx = -v * tl;
      LL.cw.save(); LL.cd.save();
      for (const c of [LL.cw, LL.cd]) c.translate(dx, 0);
      strokes.forEach((row, i) => { const a = clamp(0.25 + rows[i].f * 1.2); for (const s of row) draw(LL.ink, s, 1, a); });
      LL.cw.restore(); LL.cd.restore();
      for (const r of rings) {
        const age = tl - r.t0; if (age < 0 || age > 3) continue;
        ripple(LL.ink, r.x - v * age * .9, r.y, 10 + 95 * Math.sqrt(age), clamp(1 - age / 3) * .8, r.seed, .18 + .1 * (r.y - 420) / 560, 2.8);
      }
      if (sh.elements.includes('drifting_leaf')) {              // lá bèo trôi ngược dòng
        const t2 = twos(tl), x = 1750 - v * 1.1 * tl, y = 700 + 8 * Math.sin(t2 * 1.4);
        for (let k = 0; k < 3; k++) blot(LL.cw, x + [0, 26, 12][k], y + [0, 4, -14][k], 17 - k * 2, .42, k * 1.3 + t2 * .1, .55, 40 + k);
        draw(LL.ink, mk([[x - 8, y + 6], [x - 30, y + 18], [x - 60, y + 22]], { w: 2.2, tone: .7, dry: .6, prof: 'tip', seed: 911 }), 1, .8);
        draw(LL.ink, mk([[x + 4, y + 8], [x - 10, y + 26], [x - 34, y + 34]], { w: 2, tone: .6, dry: .6, prof: 'tip', seed: 913 }), 1, .7);
        ripple(LL.ink, x + 14, y + 6, 46 + 6 * Math.sin(t2 * 2), .35, 77, .22, 2.4);
      }
      mistVeil(LL.cc, sh, tl, sd, [80, 340]);
    },
  };
}

function sceneDragon(sh) {
  const sd = 37, R = mulberry(sd), C = cacheSet(), L = C.ink, ink = sh.ink, dr = sh.dragon;
  const foot = x => 320 + 26 * Math.sin(x * .0023 + 1.3) + 10 * vnoise(x * .02);
  const crest = x => 70 + 18 * Math.sin(x * .0017) + 6 * vnoise(x * .03 + 5);
  const poly = []; for (let x = -150; x <= 2600; x += 40) poly.push([x, crest(x)]); for (let x = 2600; x >= -150; x -= 40) poly.push([x, foot(x)]);
  mass(L.wet, poly, .26 * (0.6 + ink * .6), 4, sd, [0, 60, 0, 340, .5, 1]);
  mass(L.wet, [[-150, -90], [2600, -90], [2600, crest(2600)], [-150, crest(-150)]], .1, 0, sd);
  const cr = []; for (let x = -120; x <= 2560; x += 140) cr.push([x, crest(x) + 3, .8 + .4 * vnoise(x * .02)]);
  draw(L, mk(cr, { w: 16, tone: .7, darkDir: [0, -1], side: .7, dry: .5, wet: .5, prof: 'robe', seed: sd * 3 }));
  const ft = []; for (let x = -120; x <= 2560; x += 120) ft.push([x, foot(x), .9 + .3 * vnoise(x * .03)]);
  draw(L, mk(ft, { w: 26, tone: .78, darkDir: [0, -1], side: .85, dry: .4, wet: .7, prof: 'robe', seed: sd * 5 }));
  for (let i = 0; i < 70; i++) { const x = -100 + R() * 2600, y = crest(x); draw(L, mk([[x, y], [x + (R() - .4) * 9, y - 9 - R() * 14]], { w: 2.2, tone: .8, dry: .5, prof: 'tip', seed: sd * 100 + i })); }
  for (let i = 0; i < 26; i++) { const x = -100 + R() * 2600, y = lerp(crest(x), foot(x), .3 + R() * .6); draw(L, mk([[x, y], [x - 10 - R() * 14, y + 14 + R() * 18]], { w: 5, tone: .45, dry: .7, wet: .4, prof: 'nail', seed: sd * 200 + i }), 1, .7); }
  const reeds = []; for (let i = 0; i < 9; i++) { const x = 1300 + i * 70 + R() * 40; reeds.push({ x, y: foot(x) + 30, h: 170 + R() * 120, seed: sd * 60 + i, bend: -.1 - R() * .2, ph: R() * 6 }); }
  // giao long: thông số theo manifest
  const len = lerp(900, 1500, dr.length), Wb = lerp(70, 120, dr.length), aBody = lerp(.42, .22, dr.depth), yC = lerp(560, 720, dr.depth);
  const tIn = 1.2, tOut = sh.dur_s - 1.6, x0 = 2050 + 120, x1 = -len - 250, vx = (x0 - x1) / (tOut - tIn) * lerp(.85, 1.15, dr.speed);
  function spine(tl, tp) {
    const hx = x0 - vx * (tl - tIn), P = [];
    for (let i = 0; i <= 40; i++) { const s = i / 40; P.push([hx + s * len, yC + Math.sin(s * 10.5 - tp * 3.2) * (34 + 62 * s) * Math.min(1, s * 6 + .25) + 14 * Math.sin(tp * .7)]); }
    return P;
  }
  return {
    sh, C,
    draw(LL, tl) {
      blit(LL, C);
      const t2 = twos(tl);
      // nước: vài hàng sóng song song dưới chân đê, trôi ngược dòng chậm
      for (let r = 0; r < 6; r++) {
        const y = 380 + r * r * 16 + r * 20, dx = sh.flow * 25 * tl; const P = [];
        for (let x = -200; x <= 2200; x += 40) P.push([x + dx, y + 5 * Math.sin(x / 210 + r)]);
        draw(LL.ink, mk(P, { w: 2.8, tone: .4, dry: .7, wet: .2, prof: 'lens', seed: sd * 500 + r }), 1, .5 - r * .05);
      }
      for (const r of reeds) reed(LL.ink, r.x, r.y, r.h, 1, r.seed, r.bend + Math.sin(t2 * 1.3 + r.ph) * .05, .78);
      if (tl > tIn - .2 && tl < tOut + 1.5) {
        const P = spine(tl, t2), n = P.length;
        const vis = clamp((tl - tIn) / 1.2) * clamp((tOut + 1.5 - tl) / 1.4);
        const wd = s => Wb * (s < .1 ? .55 + 4.5 * s : (1 - s) * 1.05 + .05) ;
        const up = [], dn = [];
        for (let i = 0; i < n; i++) {
          const s = i / (n - 1), a = P[Math.max(0, i - 1)], b = P[Math.min(n - 1, i + 1)], L2 = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
          const nx = -(b[1] - a[1]) / L2, ny = (b[0] - a[0]) / L2, w = wd(s) / 2;
          up.push([P[i][0] - nx * w, P[i][1] - ny * w]); dn.push([P[i][0] + nx * w, P[i][1] + ny * w]);
        }
        mass(LL.cw, [...up, ...dn.reverse()], aBody * vis, 6, 3, [P[0][0], 0, P[n - 1][0], 0, .55, 1]);   // đầu chìm sâu hơn: nhạt
        const back = up.slice(4, n - 3).map((p, i) => [p[0], p[1] + 6, .9]);
        draw(LL.ink, mk(back, { w: 18, tone: .55, darkDir: [0, -1], side: .8, dry: .55, wet: .6, prof: 'tip', seed: 4242, gapLen: len }), 1, vis * (1 - dr.depth * .5));
        for (let k = 0; k < 9; k++) {                              // vây lưng: vài nét khô ngắn
          const i = 6 + k * 3; if (i >= n - 2) break; const p = up[i];
          draw(LL.ink, mk([[p[0], p[1] + 4], [p[0] + 12, p[1] - 16 - 6 * Math.sin(t2 * 3 + k)]], { w: 6, tone: .7, dry: .7, prof: 'nail', seed: 5000 + k }), 1, vis * .7);
        }
        const hx = P[0][0], hy = P[0][1];                       // đầu: khối mực nồng + hai râu dài
        blot(LL.cw, hx + 18, hy, Wb * .42, aBody * vis * 1.4, -.15, .62, 21);
        for (const sg of [-1, 1]) draw(LL.ink, mk([[hx + 4, hy + sg * 6], [hx - 70, hy + sg * 30 + 12 * Math.sin(t2 * 2)], [hx - 150, hy + sg * 18 + 20 * Math.sin(t2 * 2 + 1)]], { w: 3, tone: .7, dry: .6, wet: .2, prof: 'tip', seed: sg > 0 ? 71 : 73 }), 1, vis * (1 - dr.depth * .4));
        for (const sg of [-1, 1]) {
          const L3 = 200 + 260 * clamp((tl - tIn) / 2);
          draw(LL.ink, mk([[hx - 30, hy + sg * 10], [hx + L3 * .5, hy + sg * L3 * .14], [hx + L3, hy + sg * L3 * .3]], { w: 4.5, tone: .6, dry: .8, wet: .2, prof: 'nail', seed: sg > 0 ? 61 : 67 }), 1, vis * .8);
        }
        for (let k = 0; k < 6; k++) { const age = (tl * 1.6 + k / 6) % 1, ax = hx + 120 + age * len * .9; ripple(LL.ink, ax, hy - 40 - k * 8, 20 + 110 * age, vis * (1 - age) * .6, 90 + k, .2, 2.6); }
      }
      mistVeil(LL.cc, sh, tl, sd, [880, 1080]);
    },
  };
}

// ——— Chữ đề (题跋) và tên phim ———
function splitLines(text) {
  const words = text.split(/\s+/); if (words.length < 10) return [text];
  const half = text.length / 2; let best = null;
  for (let i = 3; i < words.length - 3; i++) { const a = words.slice(0, i).join(' '); const sc = Math.abs(a.length - half) - (/[,:;]$/.test(words[i - 1]) ? 30 : 0); if (!best || sc < best.sc) best = { sc, i }; }
  return [words.slice(0, best.i).join(' '), words.slice(best.i).join(' ')];
}
function subtitle(LL, t) {
  const n = FILM.narration, t0 = n.start_s, t1 = t0 + Math.max(1.8, (n.dur_s || n.text.split(/\s+/).length / 2.4) + 0.6);
  if (t < t0 - .1 || t > t1 + .4) return;
  const a = clamp((t - t0) / .35) * clamp((t1 + .4 - t) / .4);
  const sh = shotAt(t).sh, pos = { mist_bank: [150, 150], upstream_ripples: [150, 120], dragon_dyke: [150, 920], coda: [150, 860] }[sh.kind];
  const lines = splitLines(n.text);
  for (const c of [LL.cd, LL.cc]) c.setTransform(1, 0, 0, 1, 0, 0);
  LL.cd.font = 'italic 500 54px "Cormorant Garamond"'; LL.cd.textBaseline = 'alphabetic';
  lines.forEach((ln, i) => {
    const y = pos[1] + i * 66;
    LL.cc.fillStyle = `rgba(176,46,34,${a * .9})`; LL.cc.fillRect(pos[0] - 30, y - 26, 13, 13);
    LL.cd.globalAlpha = a * .9; LL.cd.fillStyle = '#000'; LL.cd.fillText(ln, pos[0], y);
  });
  LL.cd.globalAlpha = 1;
}
function inscription(LL, text, tl) {                          // tên phim viết dần lên giấy, rồi đóng dấu
  const p = clamp((tl - .9) / 1.8);
  if (p <= 0) return;
  const c = LL.cd; c.save(); c.font = 'italic 500 92px "Cormorant Garamond"';
  const w = c.measureText(text).width, x = 170, y = 250;
  c.beginPath(); c.rect(x - 10, y - 110, (w + 20) * ss(p), 160); c.clip();
  c.globalAlpha = .92; c.fillStyle = '#000'; c.fillText(text, x, y); c.restore();
  const ps = clamp((tl - 3.1) / .25);
  if (ps > 0) seal(LL.cc, x + w + 40, y - 70, 74, ps, 7);
}

// ——— Timeline ———
let SC = [];
function shotAt(t) { let i = SC.length - 1; for (let k = 0; k < SC.length; k++) if (t < SC[k].sh.start_s + SC[k].sh.dur_s) { i = k; break; } return SC[i]; }
function paint(L, sc, tl) {
  L.clear();
  const cam = camera(sc.sh, tl);
  L.xf(cam.s, cam.tx, cam.ty);
  sc.draw(L, tl);
  for (const c of [L.cw, L.cd, L.cc]) c.setTransform(1, 0, 0, 1, 0, 0);
  return [-cam.tx, -cam.ty, cam.s];
}

window.setup = async () => {
  FILM = await (await fetch('film.json')).json();
  await document.fonts.load('italic 500 46px "Cormorant Garamond"', 'Giao long sông Hồng ằ');
  const cv = document.getElementById('c'); cv.width = W; cv.height = H;
  comp = makeComp(cv); A = layerSet(W, H); B = layerSet(W, H);
  SC = FILM.shots.map((sh, i) => {
    if (sh.kind === 'mist_bank') return sceneBank(sh, { seed: 11, paintIn: i === 0 });
    if (sh.kind === 'upstream_ripples') return sceneRipples(sh);
    if (sh.kind === 'dragon_dyke') return sceneDragon(sh);
    return sceneBank(sh, { seed: 11, inkK: .8, ring: .5, title: FILM.title });
  });
  return { shots: SC.length, duration: FILM.duration_s };
};

window.renderFrame = (t) => {
  const sc = shotAt(t), i = SC.indexOf(sc), tl = t - sc.sh.start_s, tr = sc.sh.transition_in;
  const TR = tr === 'ink_bloom' ? 1.7 : tr === 'mist' ? 1.4 : 0;
  let o = { bleed: 4.5, rim: .85, vig: .24, warm: .45, paperCol: PAPER };
  if (TR && i > 0 && tl < TR) {
    const prev = SC[i - 1], tp = prev.sh.dur_s + tl;
    if (tr === 'ink_bloom') {
      o.paper = paint(A, prev, tp); o.paperB = paint(B, sc, tl);
      subtitle(A, t); subtitle(B, t);
      o.trans = [1150, 640, Math.pow(ss(tl / TR), 1.3) * 2500, 1];
      comp(A, B, o);
      return;
    }
    const u = tl / TR;                                      // vào sương rồi ra sương
    if (u < .5) { o.paper = paint(A, prev, tp); o.flash = ss(u / .5) * .92; }
    else { o.paper = paint(A, sc, tl); o.flash = ss((1 - u) / .5) * .92; }
  } else o.paper = paint(A, sc, tl);
  if (sc.sh.kind === 'dragon_dyke' && tl > 1.15 && tl < 1.7) { const k = (1.7 - tl) / .55; o.shake = [Math.sin(tl * 90) * 3 * k, Math.cos(tl * 70) * 2 * k]; }
  const end = FILM.duration_s - t; if (end < 1.2) o.flash = Math.max(o.flash || 0, (1 - end / 1.2) * .55);
  if (t < .6) o.flash = Math.max(o.flash || 0, 1 - t / .6);
  subtitle(A, t);
  comp(A, null, o);
};
