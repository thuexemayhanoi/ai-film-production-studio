// Đo chi phí render theo lớp + chi phí chụp khung (screenshot JPEG vs đọc YUV trên GPU), để lập kế hoạch tăng tốc phim dài.
// usage: node profile.mjs <presetDir> <film.json> <out.json> [--times 2,9,13] [--reps 4]
import { chromium } from 'playwright';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const [root, filmPath, outPath] = process.argv.slice(2, 5).map((p) => path.resolve(p));
const opt = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const times = opt('--times', '2,9,13').split(',').map(Number), reps = +opt('--reps', '4');
fs.writeFileSync(path.join(root, 'runtime', 'film.json'), fs.readFileSync(filmPath));
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(p, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); r.end(d); }); });
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl', '--disable-gpu-sandbox'] });
const pg = await b.newPage({ viewport: { width: 1920, height: 1080 } });
await pg.goto(`http://127.0.0.1:${srv.address().port}/runtime/index.html`, { waitUntil: 'load' });
await pg.waitForFunction(() => typeof window.setup === 'function');
await pg.evaluate(() => window.setup());
const res = await pg.evaluate(({ times, reps }) => {
  const { eng, scene } = window.__studio, gl = eng.gl, px = new Uint8Array(4);
  const sync = () => gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
  const timeIt = (fn) => { fn(); sync(); const t0 = performance.now(); for (let i = 0; i < reps; i++) { fn(); sync(); } return (performance.now() - t0) / reps; };
  const out = { size: [eng.pw, eng.ph], layers: scene.layers.map((L, i) => ({ i, name: L.name || L.kind, kind: L.kind })), per_time: [] };
  for (const t of times) {
    const full = timeIt(() => eng.renderSceneFrame(scene, t));
    const ov = timeIt(() => window.__studio.overlay(t));
    const per = scene.layers.map((L) => { const v = L.visible; L.visible = false; const ms = timeIt(() => eng.renderSceneFrame(scene, t)); L.visible = v; return +(full - ms).toFixed(1); });
    eng.renderScene(scene, t, eng.targets.sceneA); const yuv = timeIt(() => eng.readYUV(eng.targets.sceneA));
    const fyuv = timeIt(() => window.renderFrameYUV(t));
    out.per_time.push({ t, frame_ms: +full.toFixed(1), frame_yuv_total_ms: +fyuv.toFixed(1), overlay_ms: +ov.toFixed(1), layer_ms: per, readYUV_ms: +yuv.toFixed(1) });
  }
  return out;
}, { times, reps });
const shot = []; for (const t of times) { await pg.evaluate((t) => window.renderFrame(t), t); const t0 = Date.now(); for (let i = 0; i < reps; i++) await pg.screenshot({ type: 'jpeg', quality: 93 }); shot.push(+((Date.now() - t0) / reps).toFixed(0)); }
res.screenshot_jpeg_ms = shot;
fs.writeFileSync(outPath, JSON.stringify(res, null, 1)); console.log(JSON.stringify(res));
await b.close(); srv.close();
