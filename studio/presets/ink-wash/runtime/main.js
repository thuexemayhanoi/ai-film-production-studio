// Preset "ink-wash" v1 — runtime trang render. Đọc film.json (manifest), dựng MỘT thế giới liên tục
// (bối cảnh + linh thú), camera chạy theo beat, sương che nối cảnh, lớp chữ đề/dấu son trên cùng.
// Harness gọi window.setup() rồi window.renderFrame(t) (t = giây toàn phim). Tất định theo t.
import { Engine } from '../vendor/shanshui/src/engine/engine.js';
import { makeMist } from '../vendor/shanshui/src/lib/atmos.js';
import { paintSeal } from '../vendor/shanshui/src/lib/seal.js';
import { clamp, mix } from '../vendor/shanshui/src/engine/rng.js';
import { createTarget, bindTarget, setUniforms, drawQuad } from '../vendor/shanshui/src/engine/gl.js';
import { buildSongHongDe, buildSongHongDeFront, buildForeground, SETTING } from './settings/song_hong_de.js';
import { makeLongChain, paintLongChain } from './creatures/longchain.js';
import { cacheShaderLayer } from './cache.js';

const SETTINGS = { song_hong_de: { back: buildSongHongDe, front: buildSongHongDeFront, fg: buildForeground, meta: SETTING } };
const CREATURES = { giao_long: { make: makeLongChain, paint: paintLongChain }, longchain: { make: makeLongChain, paint: paintLongChain } };

const ss = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
let FILM, ENG, SCENE, OV, OVX;

function beatAt(t) { const B = FILM.beats; for (const b of B) if (t < b.start_s + b.dur_s) return b; return B[B.length - 1]; }
function camAt(t) {
  const b = beatAt(t), u = ss((t - b.start_s) / b.dur_s), c = b.camera || {}, f = c.from || {}, to = c.to || f;
  const k = (n, d) => mix(f[n] ?? d, to[n] ?? f[n] ?? d, u);
  return { x: k('x', 0), y: k('y', 0), dolly: k('dolly', 0), zoom: k('zoom', 1), roll: 0 };
}
// sương nối cảnh: dày lên quanh mỗi ranh giới beat có transition "mist"
function veilAt(t) {
  let v = 0;
  for (const b of FILM.beats) {
    if (!b.start_s || (b.transition_in ?? 'mist') === 'cut') continue;
    const d = Math.abs(t - b.start_s), w = b.transition_s ?? 1.6;
    v = Math.max(v, 1 - ss(d / w));
  }
  const end = FILM.duration_s - t; if (end < 1.4) v = Math.max(v, 1 - ss(end / 1.4));
  if (t < 1.2) v = Math.max(v, 1 - ss(t / 1.2));
  return v;
}

function build(api) {
  const S = SETTINGS[FILM.setting?.id || 'song_hong_de'];
  const layers = [];
  layers.push(...S.back(api, FILM).layers);
  // linh thú: dưới nước, giữa lòng sông và thân đê
  const C = FILM.creature && FILM.creature.present !== false ? FILM.creature : null;
  if (C) {
    const kind = CREATURES[C.id] || CREATURES.longchain;
    const chain = kind.make({ ...C.motion, t0: C.t0, t1: C.t1 });
    layers.push(api.canvas((ctx, t) => kind.paint(ctx, chain, t, C.look || {}), { rect: [-1100, 620, 4200, 520], z: 1.7, res: 0.75, name: 'creature', blend: 'normal',
      // tách lớp chuyển động: ngoài cửa sổ xuất hiện, canvas rỗng → bỏ hẳn (không xoá/vẽ/tải texture 3150×390 mỗi khung)
      visible: (t) => t > C.t0 - 1.2 && t < C.t1 + 1.2 }));
  }
  layers.push(...S.front(api, FILM).layers);
  // sương sát mặt nước tiền cảnh + màn sương nối cảnh
  layers.push(makeMist(api, { top: 960, bottom: 1240, z: 1.2, lobe: 100, seed: 5, drift: 10, density: 0.55 + 0.4 * (FILM.setting?.mist ?? 0.7), softness: 12, color: S.meta.PAPER }));
  layers.push(...S.fg(api, FILM).layers);
  layers.push(makeMist(api, { top: 120, bottom: 1300, z: 1.04, lobe: 170, rows: 4, seed: 9, drift: 26, density: 1.15, holes: 0.08, softness: 10, shade: 0.04, color: S.meta.PAPER, opacity: (t) => veilAt(t), name: 'veil' }));
  // tuỳ chọn tăng tốc (film.render.cache_atmos): nướng sương/màn sương theo mốc, trộn chéo — xem cache.js
  const CA = FILM.render?.cache_atmos;
  const out = CA ? layers.flatMap((L) => (['mist', 'water-fog', 'veil'].includes(L.name) ? cacheShaderLayer(api, L, CA === true ? {} : CA) : [L])) : layers;
  return {
    layers: out,
    camera: camAt,
    grade: (t) => {
      const b = beatAt(t), light = b.light ?? 1;
      return { exposure: mix(0.78, 0.98, light), contrast: mix(1.22, 1.1, light), vignette: mix(0.28, 0.12, light), lift: [0.93, 0.9, 0.84, mix(0.04, 0, light)] };
    },
    meta: { clear: S.meta.PAPER.map((v) => v / 255) },
  };
}

// ——— lớp chữ (DOM canvas trên WebGL) ———
function splitLines(text, max = 2) {
  const w = text.split(/\s+/); if (w.length < 11 || max < 2) return [text];
  let best = 0, sc = 1e9; for (let i = 4; i < w.length - 3; i++) { const a = w.slice(0, i).join(' ').length, s = Math.abs(a - text.length / 2) - (/[,;:]$/.test(w[i - 1]) ? 25 : 0); if (s < sc) { sc = s; best = i; } }
  return [w.slice(0, best).join(' '), w.slice(best).join(' ')];
}
function overlay(t) {
  const c = OVX; c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, 1920, 1080);
  const n = FILM.narration;
  if (n && n.text) {
    const t0 = n.start_s, t1 = t0 + Math.max(2, (n.dur_s || n.text.split(/\s+/).length / 2.3) + 0.7);
    const a = ss((t - t0 + 0.1) / 0.4) * ss((t1 + 0.4 - t) / 0.5);
    if (a > 0.002) {
      const lines = splitLines(n.text), y0 = (n.position === 'top' ? 130 : 900);
      c.font = 'italic 500 50px "Cormorant Garamond"'; c.textBaseline = 'alphabetic';
      lines.forEach((ln, i) => {
        const y = y0 + i * 62, x = 140;
        // quầng giấy mờ sau chữ để đọc rõ trên nền tối/sương
        c.save(); c.globalAlpha = a * 0.55; c.filter = 'blur(14px)'; c.fillStyle = 'rgb(240,234,222)'; c.fillRect(x - 30, y - 44, c.measureText(ln).width + 60, 60); c.restore();
        c.globalAlpha = a * 0.92; c.fillStyle = 'rgb(176,46,34)'; c.fillRect(x - 30, y - 25, 13, 13);
        c.fillStyle = 'rgb(18,16,14)'; c.fillText(ln, x, y);
      });
      c.globalAlpha = 1;
    }
  }
  const T = FILM.title_card;
  if (T && t >= T.start_s) {
    const tl = t - T.start_s, p = clamp((tl - 0.3) / (T.write_s ?? 1.8));
    c.save(); c.font = 'italic 500 96px "Cormorant Garamond"';
    const w = c.measureText(FILM.title).width, x = T.x ?? 170, y = T.y ?? 250;
    c.beginPath(); c.rect(x - 12, y - 110, (w + 24) * ss(p), 160); c.clip();
    c.globalAlpha = 0.92; c.fillStyle = 'rgb(16,14,12)'; c.fillText(FILM.title, x, y); c.restore();
    if (tl > (T.seal_at ?? 2.6)) {
      const k = ss((tl - (T.seal_at ?? 2.6)) / 0.25);
      c.save(); c.globalAlpha = k; paintSeal(c, x + w + 36, y - 86, 58, { seed: 9 }); c.restore();
    }
  }
}

window.setup = async () => {
  FILM = await (await fetch('film.json')).json();
  await document.fonts.load('italic 500 50px "Cormorant Garamond"', 'Giao long sông Hồng ằ');
  ENG = new Engine(document.getElementById('view'), { scale: 1 });
  const t0 = performance.now();
  SCENE = await ENG.buildScene({ default: { id: 'ink-wash:' + (FILM.setting?.id || 'x'), build } });
  OV = document.getElementById('ov'); OVX = OV.getContext('2d');
  return { buildMs: Math.round(performance.now() - t0), layers: SCENE.layers.length, info: ENG.info().renderer, duration: FILM.duration_s };
};
window.renderFrame = (t) => { ENG.renderSceneFrame(SCENE, t); overlay(t); };
// Truy cập chỉ-đọc cho công cụ đo hiệu năng (scripts/profile.mjs); không ảnh hưởng render.
window.__studio = { get eng() { return ENG; }, get scene() { return SCENE; }, overlay: (t) => overlay(t) };

// Đường xuất nhanh (CP09): grade + chữ ghép ngay trên GPU, đọc yuv420p BT.709 bằng shader yuv-pack của Shanshui.
// Bỏ được bước chụp màn hình + nén JPEG + giải nén ở FFmpeg (~0,6–0,9 s/khung trên CPU). Trả Uint8Array W*H*1.5.
let FIN = null, OVT = null;
window.renderFrameYUV = (t) => {
  const E = ENG, gl = E.gl;
  E.renderScene(SCENE, t, E.targets.sceneA);
  if (!FIN) FIN = createTarget(gl, E.pw, E.ph, { float: false });
  E.postPass(E.targets.sceneA, FIN, E.gradeAt(SCENE, t));
  overlay(t);
  if (!OVT) { OVT = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, OVT);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); }
  gl.bindTexture(gl.TEXTURE_2D, OVT);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, OV);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  bindTarget(gl, FIN); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  gl.useProgram(E.copy.prog); setUniforms(gl, E.copy, { uDesign: [1920, 1080], uSrc: OVT, uGain: 1 }); drawQuad(gl); gl.disable(gl.BLEND);
  return E.readYUV(FIN);
};
