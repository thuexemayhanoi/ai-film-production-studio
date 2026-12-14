// Linh thú thân dài (giao long, thuồng luồng, rắn nước...) — mã viết mới cho studio.
// Chuyển động: đầu đi theo một đường uốn (dao động ngang trên mặt nước), thân là chuỗi đốt
// giữ khoảng cách cố định và kéo theo đốt trước ("follow-the-leader"). Ý tưởng chuỗi lò xo học
// từ World Model (cclank/world-model 592be72, MIT, hàm drawDragon); phần triển khai ở đây là
// mô phỏng TẤT ĐỊNH theo t (luôn mô phỏng lại từ đầu bằng bước cố định) để render chia shard
// cho kết quả giống hệt nhau, và vẽ bằng mực: bóng thân chìm + một dải vảy nổi + vệt sóng.
import { clamp, mix } from '../../vendor/shanshui/src/engine/rng.js';

const ss = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

export function makeLongChain(spec = {}) {
  const N = spec.segments ?? 56;
  const seg = (spec.length_px ?? 1250) / (N - 1);
  const t0 = spec.t0 ?? 0, t1 = spec.t1 ?? 10;
  const from = spec.from ?? [2300, 860], to = spec.to ?? [-700, 830];
  const A = spec.sway_px ?? 46, P = spec.sway_period_s ?? 2.6;
  const DT = 1 / 96;
  function head(t) {
    const u = (t - t0) / (t1 - t0);
    const x = mix(from[0], to[0], u), yb = mix(from[1], to[1], u);
    // dao động ngang (trên mặt nước = lên/xuống màn hình) + một nhịp chậm hơn để đường đi không đều
    const y = yb + A * Math.sin((2 * Math.PI * t) / P) + A * 0.35 * Math.sin((2 * Math.PI * t) / (P * 2.7) + 1.3);
    return [x, y];
  }
  // trạng thái lúc bắt đầu: thân duỗi thẳng phía sau đầu (ngược hướng đi)
  function chainAt(t) {
    const ts = t0 - 2.5;
    const dir = Math.sign(from[0] - to[0]) || 1;
    const h0 = head(ts);
    const pts = []; for (let i = 0; i < N; i++) pts.push([h0[0] + dir * i * seg, h0[1]]);
    const steps = Math.max(0, Math.round((t - ts) / DT));
    for (let k = 1; k <= steps; k++) {
      const h = head(ts + k * DT); pts[0][0] = h[0]; pts[0][1] = h[1];
      for (let i = 1; i < N; i++) {
        const a = pts[i - 1], b = pts[i];
        const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1e-3;
        b[0] = a[0] + (dx / d) * seg; b[1] = a[1] + (dy / d) * seg;
      }
    }
    return pts;
  }
  return { chainAt, head, N, seg, t0, t1 };
}

// canvas phụ dùng lại giữa các khung (lớn dần theo nhu cầu)
const SCR = [];
function scratch(i, w, h) {
  let c = SCR[i];
  if (!c || c.canvas.width < w || c.canvas.height < h) { const cv = new OffscreenCanvas(Math.max(w, c ? c.canvas.width : 0), Math.max(h, c ? c.canvas.height : 0)); c = SCR[i] = cv.getContext('2d'); }
  return c;
}

// Vẽ giao long dưới nước lên một canvas layer (rest-space px).
// look: { depth 0..1 (sâu = nhạt, mờ), band:[s0,s1] đoạn vảy nổi, scale_px, ink 0..1, width_px }
export function paintLongChain(ctx, chain, t, look = {}) {
  const { t0, t1 } = chain;
  if (t < t0 - 1.5 || t > t1 + 1.5) return;
  const vis = ss(t0 - 1.2, t0 + 0.8, t) * (1 - ss(t1 - 0.8, t1 + 1.2, t));
  if (vis <= 0.002) return;
  const P = chain.chainAt(t), N = P.length;
  const depth = look.depth ?? 0.55, ink = look.ink ?? 0.8, Wd = look.width_px ?? 64;
  const ps = look.persp || null;   // phối cảnh: càng gần chân trời càng nhỏ
  const pk = (y) => ps ? clamp(Math.pow(Math.max(0, (y - ps.horizon) / (ps.near_y - ps.horizon)), 0.8), 0.22, 1.15) : 1;
  const width0 = (s) => Wd * (s < 0.08 ? 0.55 + 5.6 * s : Math.pow(1 - s, 0.85) * 1.02 + 0.06);
  const width = (s) => width0(s) * pk(P[Math.round(s * (N - 1))][1]);
  const norm = (i) => { const a = P[Math.max(0, i - 1)], b = P[Math.min(N - 1, i + 1)]; const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [-(b[1] - a[1]) / L, (b[0] - a[0]) / L]; };

  // 1) bóng thân chìm: dải mực loãng, mờ nhòe theo độ sâu
  const up = [], dn = [];
  for (let i = 0; i < N; i++) { const s = i / (N - 1), n = norm(i), w = width(s) / 2; up.push([P[i][0] + n[0] * w, P[i][1] + n[1] * w * 0.55]); dn.push([P[i][0] - n[0] * w, P[i][1] - n[1] * w * 0.55]); }
  // Vẽ mờ trên canvas phụ ½ độ phân giải, giới hạn theo bbox thân, chỉ 2 lần blur/khung (trước: 1 + ~51 nét, mỗi nét một blur
  // → ~10 s/khung trên runner GitHub). Bán kính blur giữ nguyên theo pixel canvas đích.
  const m = ctx.getTransform(), q = 0.5, rb = 4 + depth * 10, rs = 2 + depth * 5, pad = (rb * 3) / m.a;
  let bx0 = Infinity, by0 = Infinity, bx1 = -Infinity, by1 = -Infinity;
  for (const p of up.concat(dn)) { bx0 = Math.min(bx0, p[0]); by0 = Math.min(by0, p[1]); bx1 = Math.max(bx1, p[0]); by1 = Math.max(by1, p[1]); }
  bx0 -= pad; by0 -= pad; bx1 += pad; by1 += pad;
  const sw = Math.max(1, Math.ceil((bx1 - bx0) * m.a * q)), sh = Math.max(1, Math.ceil((by1 - by0) * m.d * q));
  const SB = scratch(0, sw, sh), SS = scratch(1, sw, sh);
  const toS = (c) => { c.setTransform(1, 0, 0, 1, 0, 0); c.filter = 'none'; c.globalAlpha = 1; c.clearRect(0, 0, c.canvas.width, c.canvas.height); c.setTransform(m.a * q, 0, 0, m.d * q, -bx0 * m.a * q, -by0 * m.d * q); };
  toS(SB); SB.filter = `blur(${(rb * q).toFixed(2)}px)`;
  SB.fillStyle = `rgba(20,18,16,${(vis * ink * mix(0.66, 0.34, depth)).toFixed(3)})`;
  SB.beginPath(); SB.moveTo(up[0][0], up[0][1]); for (const p of up) SB.lineTo(p[0], p[1]); for (let i = dn.length - 1; i >= 0; i--) SB.lineTo(dn[i][0], dn[i][1]); SB.closePath(); SB.fill();
  // lõi sống lưng đậm hơn một chút: vẽ các nét không lọc, rồi làm mờ MỘT lần khi ghép vào lớp thân
  toS(SS); SS.strokeStyle = `rgba(14,12,10,${(vis * ink * mix(0.6, 0.3, depth)).toFixed(3)})`; SS.lineCap = 'round';
  for (let i = 1; i < N - 4; i++) { const s = i / (N - 1); SS.lineWidth = width(s) * 0.28; SS.beginPath(); SS.moveTo(P[i - 1][0], P[i - 1][1]); SS.lineTo(P[i][0], P[i][1]); SS.stroke(); }
  SB.setTransform(1, 0, 0, 1, 0, 0); SB.filter = `blur(${(rs * q).toFixed(2)}px)`; SB.drawImage(SS.canvas, 0, 0); SB.filter = 'none';
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(SB.canvas, 0, 0, sw, sh, bx0 * m.a + m.e, by0 * m.d + m.f, sw / q, sh / q); ctx.restore();

  // 2) dải vảy nổi: chỉ một đoạn [s0,s1] chạm mặt nước, độ nổi lượn theo thời gian dọc thân
  const [b0, b1] = look.band ?? [0.22, 0.52];
  const sc = look.scale_px ?? 13;
  ctx.save();
  for (let i = Math.floor(b0 * (N - 1)); i <= Math.ceil(b1 * (N - 1)); i++) {
    const s = i / (N - 1);
    const rise = ss(b0, b0 + 0.06, s) * (1 - ss(b1 - 0.06, b1, s)) * (0.55 + 0.45 * Math.sin(s * 18 - t * 2.4));
    if (rise <= 0.05) continue;
    const n = norm(i), k = pk(P[i][1]), w = width(s) * 0.42, sck = sc * k;
    const ang = Math.atan2(n[1], n[0]) + Math.PI / 2;
    for (let r = -1; r <= 1; r++) {
      const cx = P[i][0] + n[0] * r * w * 0.55, cy = P[i][1] + n[1] * r * w * 0.3 - 2;
      const a = vis * rise * ink * (r === 0 ? 1 : 0.7);
      // vảy lưỡi liềm: nửa elip mực đậm, lòng vảy để giấy sáng (nước còn đọng)
      ctx.beginPath(); ctx.ellipse(cx, cy, sck * (1 - Math.abs(r) * 0.2), sck * 0.62, ang, 0, Math.PI);
      ctx.fillStyle = `rgba(16,14,12,${(a * 0.62).toFixed(3)})`; ctx.fill();
      ctx.beginPath(); ctx.ellipse(cx, cy - sck * 0.12, sck * 0.68 * (1 - Math.abs(r) * 0.2), sck * 0.36, ang, 0.1, Math.PI - 0.1);
      ctx.fillStyle = `rgba(236,230,218,${(a * 0.55).toFixed(3)})`; ctx.fill();
    }
    // vây lưng thưa: nét khô ngắn
    if (i % 4 === 0) {
      ctx.beginPath(); ctx.moveTo(P[i][0], P[i][1] - 3);
      ctx.lineTo(P[i][0] + n[0] * 4 - 6, P[i][1] - 14 - 6 * rise);
      ctx.strokeStyle = `rgba(16,14,12,${(vis * rise * ink * 0.7).toFixed(3)})`; ctx.lineWidth = 2.4; ctx.stroke();
    }
    // nước rút khỏi vảy: vệt giấy sáng hai bên
    ctx.strokeStyle = `rgba(242,236,224,${(vis * rise * 0.55).toFixed(3)})`; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(P[i][0] - 18, P[i][1] + w * 0.65); ctx.lineTo(P[i][0] + 18, P[i][1] + w * 0.65); ctx.stroke();
  }
  ctx.restore();

  // 3) vệt sóng chữ V sau đầu và vòng gợn trên lưng
  const hd = P[0], nk = P[3];
  const dir = Math.atan2(hd[1] - nk[1], hd[0] - nk[0]);
  ctx.save(); ctx.lineCap = 'round';
  for (const sgn of [-1, 1]) {
    const L = 170 + 90 * Math.sin(t * 0.7);
    const a = dir + Math.PI + sgn * 0.32;
    ctx.beginPath(); ctx.moveTo(hd[0] + Math.cos(dir) * 18, hd[1] + Math.sin(dir) * 6);
    ctx.quadraticCurveTo(hd[0] + Math.cos(a) * L * 0.5, hd[1] + Math.sin(a) * L * 0.18 + sgn * 8, hd[0] + Math.cos(a) * L, hd[1] + Math.sin(a) * L * 0.32 + sgn * 18);
    ctx.strokeStyle = `rgba(20,18,16,${(vis * 0.7).toFixed(3)})`; ctx.lineWidth = 3 * pk(hd[1]); ctx.stroke();
  }
  for (let k = 0; k < 5; k++) {
    const age = ((t * 0.9 + k / 5) % 1), i = Math.min(N - 1, Math.floor((b0 + (b1 - b0) * (k / 5)) * (N - 1)));
    const r = 14 + 70 * age;
    ctx.beginPath(); ctx.ellipse(P[i][0], P[i][1] - 4, r, r * 0.22, 0, 0, Math.PI * 1.85);
    ctx.strokeStyle = `rgba(20,18,16,${(vis * (1 - age) * 0.35).toFixed(3)})`; ctx.lineWidth = 1.4; ctx.stroke();
  }
  ctx.restore();
}
