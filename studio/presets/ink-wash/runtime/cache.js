// CP09 · Cache lớp khí quyển (sương, sương mặt nước, màn sương nối cảnh): thay vì tính shader thủ tục cho mọi pixel ở
// mọi khung, nướng (bake) lớp ở các mốc tuyệt đối k·period (độ phân giải giảm), rồi trộn chéo hai mốc kề nhau.
// Mốc tính theo thời gian tuyệt đối nên mọi shard ra cùng kết quả (tất định). Chỉ dùng cho lớp mềm, trôi chậm.
import { createTarget, deleteTarget, bindTarget, setUniforms, drawQuad } from '../vendor/shanshui/src/engine/gl.js';

const val = (v, t, L) => (typeof v === 'function' ? v(t, L) : v);

export function cacheShaderLayer(api, L, { period = 0.5, scale = 0.5 } = {}) {
  const E = api.engine, gl = E.gl, rect = L.rect;
  if (L.kind !== 'shader' || typeof rect === 'function') return [L];
  const [rx, ry, rw, rh] = rect;
  const pw = Math.max(1, Math.round(rw * scale * E.scale)), ph = Math.max(1, Math.round(rh * scale * E.scale));
  const keys = new Map();
  const bake = (k) => {
    if (keys.has(k)) return keys.get(k);
    for (const [kk, tg] of keys) if (kk < k - 1 || kk > k + 1) { deleteTarget(gl, tg); keys.delete(kk); }
    const prevFb = gl.getParameter(gl.FRAMEBUFFER_BINDING), prevVp = gl.getParameter(gl.VIEWPORT);
    const tk = k * period, tgt = createTarget(gl, pw, ph, { float: false });
    bindTarget(gl, tgt); gl.disable(gl.BLEND); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(L.prog.prog);
    const u = {}; for (const n in L.uniforms) u[n] = val(L.uniforms[n], tk, L);
    // camera trung tính dời về góc rect, uZ = 1: điểm rest-space P rơi đúng vào ô (P − rect.xy) của target
    const unit = setUniforms(gl, L.prog, { uTime: tk, uCam: [rx, ry, 0, 1], uRoll: 0, uDesign: [rw, rh], uRS: E.scale * scale, uZ: 1, uOpacity: 1, uDrawRect: rect, uRect: rect, ...u });
    if (L.textures) { const tx = {}; for (const n in L.textures) tx[n] = L.textures[n].tex || L.textures[n]; setUniforms(gl, L.prog, tx, unit); }
    drawQuad(gl);
    gl.bindFramebuffer(gl.FRAMEBUFFER, prevFb); gl.viewport(prevVp[0], prevVp[1], prevVp[2], prevVp[3]);   // trả lại target cảnh
    keys.set(k, tgt); return tgt;
  };
  // trộn tuyến tính chính xác hai mốc kề nhau vào một texture (premultiplied: (1−w)·A + w·B), rồi vẽ MỘT thẻ.
  // (Chồng hai thẻ kiểu "over" làm sương đặc mỏng đi ~25 % ở giữa hai mốc — đã đo PSNR 29 dB, nên không dùng.)
  const MIX = createTarget(gl, pw, ph, { float: false });
  const src = { tex: MIX.tex, w: rw, h: rh, pw, ph };
  const mixAt = (t) => {
    const f = t / period, k = Math.floor(f), w = f - k, A = bake(k), B = w > 1e-4 ? bake(k + 1) : null;
    const prevFb = gl.getParameter(gl.FRAMEBUFFER_BINDING), prevVp = gl.getParameter(gl.VIEWPORT);
    E.clear(MIX); E.blit(A, MIX, 1 - w, true); if (B) E.blit(B, MIX, w, true);
    gl.bindFramebuffer(gl.FRAMEBUFFER, prevFb); gl.viewport(prevVp[0], prevVp[1], prevVp[2], prevVp[3]);
  };
  // ảnh nướng có hàng 0 = đáy rect → vẽ thẻ với chiều cao âm để lật đúng chiều
  return [api.tex(src, { name: `${L.name || 'shader'}@cache`, rect: [rx, ry + rh, rw, -rh], z: L.z, blend: L.blend,
    update: (t) => mixAt(t), opacity: (t) => val(L.opacity, t, L) })];
}
