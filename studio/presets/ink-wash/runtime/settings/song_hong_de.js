// Bối cảnh "song_hong_de": bãi sông Hồng phía chân đê — mã viết mới cho studio.
// Dựng trên engine + thư viện Shanshui (MIT, b5357c0a): bầu trời, sương lớp (makeMist/makeWaterFog),
// mặt nước phối cảnh (makeLake), tre (makeBamboo), nét bút (stroke/dryStroke/blob) và inkify.
// Bố cục (rest-space, 1920×1080): bờ bên kia thấp với lũy tre làng xa ở y≈500; lòng sông rộng;
// thân đê đất chạy chéo bên phải, chân đê chạm nước; lũy tre trên mặt đê; lau sậy tiền cảnh trái.
// Mọi tham số đổi được qua manifest.setting.
import { makeSky, makeMist, makeWaterFog } from '../../vendor/shanshui/src/lib/atmos.js';
import { makeLake } from '../../vendor/shanshui/src/lib/water.js';
import { makeBamboo } from '../../vendor/shanshui/src/lib/flora.js';
import { inkify } from '../../vendor/shanshui/src/lib/inkfx.js';
import { stroke, dryStroke, blob, rgba, tone } from '../../vendor/shanshui/src/lib/brush.js';
import { clamp, mix } from '../../vendor/shanshui/src/engine/rng.js';

export const PAPER = [238, 231, 219];
const HORIZON = 506;

// chân đê và mặt đê (đường chéo, rest px)
// đê lùi xa về bên trái (phối cảnh): chân đê từ (-200, 598) tới (2900, 998), cao dần về phía người xem
export const footY = (x) => 598 + (x + 200) * 0.129;
export const dykeH = (x) => 14 + Math.max(0, x + 200) * 0.09;
const crestY = (x) => footY(x) - dykeH(x) - 6 * Math.sin(x / 260) * dykeH(x) / 240;

export const WAKE_FS = /* glsl */ `
uniform vec4 uA;   // apex x, y, strength, half-angle tan
uniform vec4 uW;   // length px, wavelength px, lateral squash, unused
vec4 shade(vec2 p, vec2 uv) {
  if (uA.z <= 0.001) return vec4(0.0);
  float dx = p.x - uA.x;                       // phía sau mũi sóng (đi ngược dòng sang trái)
  if (dx < -24.0) return vec4(0.0);
  float lat = (p.y - uA.y) * uW.z;
  float arm = abs(abs(lat) - max(dx, 0.0) * uA.w);
  float wdt = 2.2 + max(dx, 0.0) * 0.012;
  float line = exp(-arm * arm / (2.0 * wdt * wdt));
  float inside = smoothstep(0.0, 26.0, max(dx, 0.0) * uA.w - abs(lat));
  float cross = inside * pow(0.5 + 0.5 * sin(dx / uW.y * 6.2832 - uTime * 5.0), 6.0) * exp(-dx / (uW.x * 0.45));
  float fade = exp(-max(dx, 0.0) / uW.x) * smoothstep(-24.0, 30.0, dx);
  float brk = 0.55 + 0.45 * snoise(vec2(p.x / 70.0 + uTime * 0.25, p.y / 9.0));
  float a = clamp((line * 0.95 + cross * 0.40) * fade * brk * uA.z, 0.0, 1.0);
  return vec4(vec3(0.06, 0.055, 0.05) * a, a);
}`;

function paintFarVillage(ctx, r, x0, x1, y, o = {}) {
  // lũy tre làng xa: những khối mực nhạt tròn mềm + vài ngọn tre cong, ngắt quãng
  const v = o.v ?? 0.62;
  for (let x = x0; x < x1;) {
    const w = 120 + r() * 260, gap = 40 + r() * 220;
    if (r() < 0.8) {
      for (let k = 0; k < Math.round(w / 14); k++) {
        const bx = x + r() * w, by = y - 4 - r() * 16, rr = 7 + r() * 13;
        blob(ctx, bx, by, rr, { color: tone(v + r() * 0.08, PAPER), alpha: 0.55, rng: r, irregular: 0.4, squash: 0.75 });
      }
      for (let k = 0; k < Math.round(w / 45); k++) {
        const bx = x + r() * w, h = 26 + r() * 30, lean = (r() - 0.4) * 18;
        stroke(ctx, [[bx, y - 6], [bx + lean * 0.4, y - h * 0.6], [bx + lean, y - h]], { width: [2.4, 0.5], color: tone(v - 0.05, PAPER), alpha: 0.7, rng: r, profile: 'tip' });
      }
    }
    x += w + gap;
  }
  // mép bờ: một nét ngang khô rất nhạt
  dryStroke(ctx, [[x0, y + 2], [x1, y + 4]], { width: 5, bristles: 6, color: tone(v + 0.1, PAPER), alpha: 0.45, dry: 0.7, rng: r });
}

function paintDyke(ctx, r, o = {}) {
  const x0 = -260, x1 = 3000;
  const poly = []; for (let x = x0; x <= x1; x += 20) poly.push([x, crestY(x)]);
  for (let x = x1; x >= x0; x -= 20) poly.push([x, footY(x)]);
  // thân đê: wash nhạt trên, đậm dần xuống chân ướt
  const g = ctx.createLinearGradient(x0, 0, x1, 0);
  g.addColorStop(0, rgba(tone(0.86, PAPER), 0.0)); g.addColorStop(0.18, rgba(tone(0.74, PAPER), 0.7)); g.addColorStop(0.55, rgba(tone(0.6, PAPER), 0.88)); g.addColorStop(1, rgba(tone(0.5, PAPER), 0.95));
  ctx.fillStyle = g; ctx.beginPath(); poly.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); ctx.closePath(); ctx.fill();
  // mặt đê phía sau (đất bằng nhạt) cho đê có độ dày
  ctx.fillStyle = rgba(tone(0.82, PAPER), 0.7);
  ctx.beginPath(); for (let x = x0 + 60; x <= x1; x += 20) ctx.lineTo(x, crestY(x) - 26 - 0.02 * (x - x0)); for (let x = x1; x >= x0 + 60; x -= 20) ctx.lineTo(x, crestY(x)); ctx.closePath(); ctx.fill();
  // nét mép mặt đê + cỏ
  const crest = []; for (let x = x0 + 30; x <= x1; x += 40) crest.push([x, crestY(x) + 2]);
  dryStroke(ctx, crest, { width: 12, bristles: 9, color: tone(0.16, PAPER), alpha: 0.85, dry: 0.45, rng: r });
  for (let i = 0; i < 260; i++) {
    const x = x0 + 120 + Math.pow(r(), 0.7) * (x1 - x0 - 120), k = dykeH(x) / 200, y = crestY(x) + 2 + r() * 6, h = (8 + r() * 18) * (0.3 + k);
    stroke(ctx, [[x, y], [x + (r() - 0.3) * 8, y - h]], { width: [2.2, 0.3], color: tone(0.12 + r() * 0.2, PAPER), alpha: 0.9, rng: r, profile: 'tip' });
  }
  // nếp đất chảy xuống mặt mái đê
  for (let i = 0; i < 90; i++) {   // vệt cỏ/đất nằm ngang theo thân đê, thưa dần về xa
    const x = x0 + 200 + Math.pow(r(), 0.6) * (x1 - x0 - 220), h = dykeH(x), ya = crestY(x) + h * (0.2 + r() * 0.65), len = 40 + h * (0.5 + r());
    dryStroke(ctx, [[x, ya], [x + len, ya + len * 0.129]], { width: 3 + h * 0.03, bristles: 4, color: tone(0.42, PAPER), alpha: 0.3, dry: 0.8, rng: r });
  }
  // chân đê ướt: dải đậm + đá kè rải rác + vệt phản chiếu nhòe xuống nước
  const foot = []; for (let x = x0; x <= x1; x += 40) foot.push([x, footY(x) - 4]);
  dryStroke(ctx, foot, { width: 16, bristles: 10, color: tone(0.1, PAPER), alpha: 0.8, dry: 0.35, rng: r });
  for (let i = 0; i < 60; i++) { const x = x0 + 300 + Math.pow(r(), 0.6) * (x1 - x0 - 300), k = dykeH(x) / 200, y = footY(x) - 8 - r() * 22 * k; blob(ctx, x, y, (4 + r() * 9) * (0.3 + k), { color: tone(0.18 + r() * 0.2, PAPER), alpha: 0.7, rng: r, squash: 0.6 }); }
  ctx.save(); ctx.filter = 'blur(6px)'; ctx.globalAlpha = 0.12;
  ctx.fillStyle = rgba(tone(0.3, PAPER), 1);
  ctx.beginPath(); for (let x = x0; x <= x1; x += 40) ctx.lineTo(x, footY(x)); for (let x = x1; x >= x0; x -= 40) ctx.lineTo(x, footY(x) + 60); ctx.closePath(); ctx.fill();
  ctx.restore();
}

function paintReeds(ctx, r, x0, x1, yBase, o = {}) {
  for (let i = 0; i < (o.count ?? 46); i++) {
    const x = x0 + r() * (x1 - x0), h = 180 + r() * 300, bend = (r() - 0.35) * 0.35, y = yBase + r() * 40;
    const top = [x + bend * h * 0.4, y - h];
    stroke(ctx, [[x, y], [x + bend * h * 0.12, y - h * 0.5], top], { width: [4.5, 0.6], color: tone(0.05 + r() * 0.15, PAPER), alpha: 0.95, rng: r, profile: 'tip' });
    for (let k = 0; k < 3; k++) {
      const u = 0.25 + k * 0.2 + r() * 0.08, px = x + bend * h * 0.12 * u * 2, py = y - h * u, d = r() < 0.5 ? -1 : 1, L = h * (0.25 + r() * 0.25);
      stroke(ctx, [[px, py], [px + d * L * 0.45, py - L * 0.35], [px + d * L * 0.9, py - L * 0.05]], { width: [7, 0.4], color: tone(0.08 + r() * 0.2, PAPER), alpha: 0.9, rng: r, profile: 'brush' });
    }
    if (r() < 0.5) stroke(ctx, [top, [top[0] + 10, top[1] - 4], [top[0] + 22, top[1] + 10]], { width: [8, 0.5], color: tone(0.35, PAPER), alpha: 0.6, rng: r });
  }
}

export function buildSongHongDe(api, film) {
  const S = film.setting || {};
  const mist = clamp(S.mist ?? 0.7);
  const L = [];
  L.push(makeSky(api, { variant: S.night ? 'night' : 'rice', top: [234, 227, 216], bottom: PAPER }));

  // bờ bên kia + làng xa
  const farRect = [-1000, 380, 4200, 160];
  const far = api.bakeCanvas(farRect[2], farRect[3], (ctx) => { ctx.translate(-farRect[0], -farRect[1]); paintFarVillage(ctx, api.rng(3), -980, 3180, HORIZON, { v: 0.5 }); });
  L.push(api.tex(inkify(api, far, { edge: 0.2, granulation: 0.12, bleed: 1.4 }), { rect: farRect, z: 9, name: 'far-bank' }));
  L.push(makeMist(api, { top: 420, bottom: 600, z: 8.5, lobe: 90, seed: 1, drift: 7, density: 0.45 + 0.55 * mist, holes: 0.3, softness: 16, shade: 0.08, color: PAPER }));

  // lòng sông
  L.push(makeLake(api, { y: HORIZON + 4, x0: -1400, x1: 3400, yBottom: 1400, z: 2.2, cx: 900, variant: S.night ? 'night' : 'plain', paper: PAPER, drift: (S.flow ?? 1) * 9, seed: 2.3, rect: [-1400, HORIZON, 4800, 960] }));
  const wake = film.wake || null;
  L.push(api.shader(WAKE_FS, {
    name: 'upstream-wake', z: 2.1, rect: [-1400, HORIZON + 20, 4800, 900],
    uniforms: {
      uA: (t) => { if (!wake) return [0, 0, 0, 0.36]; const u = clamp((t - wake.t0) / (wake.t1 - wake.t0), 0, 1); const on = clamp((t - wake.t0) / 1.2) * clamp((wake.t1 + 1.5 - t) / 1.5); return [mix(wake.from[0], wake.to[0], u), mix(wake.from[1], wake.to[1], u), on * (wake.strength ?? 0.9), 0.36]; },
      uW: [wake?.length_px ?? 900, 46, 2.8, 0],
    },
  }));
  L.push(makeWaterFog(api, { top: 560, z: 2.0, seed: 4, density: 0.35 + 0.5 * mist, color: PAPER }));
  return { layers: L, HORIZON };
}

export function buildSongHongDeFront(api, film) {
  const S = film.setting || {};
  const mist = clamp(S.mist ?? 0.7);
  const L = [];
  // đê
  const dRect = [-300, 440, 3340, 640];
  const dyke = api.bakeCanvas(dRect[2], dRect[3], (ctx) => { ctx.translate(-dRect[0], -dRect[1]); paintDyke(ctx, api.rng(11)); });
  L.push(api.tex(inkify(api, dyke, { edge: 0.4, granulation: 0.2, bleed: 1.0 }), { rect: dRect, z: 1.45, name: 'dyke' }));
  // lũy tre trên mặt đê
  const culms = [];
  const r = api.rng(21);
  for (const [cx, n, hgt] of [[1650, 7, 430], [2250, 6, 520]]) {
    for (let i = 0; i < n; i++) {
      const bx = cx + (i - n / 2) * 24 + r.range(-8, 8), by = crestY(bx) - 6, h = hgt * r.range(0.75, 1.05), lean = r.range(-40, 70);
      culms.push({ base: [bx, by], top: [bx + lean, by - h], width: [r.range(8, 11), 4], bow: r.range(-0.05, 0.12), layer: i % 3 === 0 ? 1 : 2, branches: 4, branchFrom: 0.45, branchScale: 0.8, tone: 0.06 + (i % 3 === 0 ? 0.2 : 0) });
    }
  }
  const grove = makeBamboo(api, { seed: 7, rect: [1380, 0, 1500, 900], paper: PAPER, culms, twigs: [], leafWidth: 0.12, leafScale: 0.75 });
  L.push(...grove.layers({ z: 1.45, amp: 3 }));
  return { layers: L };
}

export function buildForeground(api, film) {
  const S = film.setting || {};
  const L = [];
  const rRect = [-520, 560, 1180, 640];
  const reeds = api.bakeCanvas(rRect[2], rRect[3], (ctx) => { ctx.translate(-rRect[0], -rRect[1]); paintReeds(ctx, api.rng(31), -500, 560, 1150, { count: S.reeds ?? 44 }); });
  L.push(api.tex(inkify(api, reeds, { edge: 0.3, granulation: 0.12, bleed: 0.7 }), { rect: rRect, z: 1.12, name: 'reeds', sway: { amp: 5, freq: 0.22, scale: 300, power: 1.8, anchor: [0, 1180], radius: 520 } }));
  return { layers: L };
}

export const SETTING = { id: 'song_hong_de', PAPER, footY, HORIZON };
