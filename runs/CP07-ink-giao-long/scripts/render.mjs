// CP07 · render toàn phim bằng Chromium headless (SwiftShader WebGL) → khung JPEG.
// Dựa trên harness CP05 render_shot.mjs; khác ở chỗ: một trang cho cả phim, khung theo chỉ số toàn cục.
// usage: node render.mjs <engineDir> <framesDir> [--worker i n] [--times t1,t2,...] [--fps 24]
// In "ERR ..." khi trang lỗi, "INFO ..." cho tiến độ. Thoát 1 nếu có lỗi.
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const [engineDir, framesDir] = process.argv.slice(2, 4).map((p) => path.resolve(p));
const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv.slice(i + 1) : null; };
const film = JSON.parse(fs.readFileSync(path.join(engineDir, 'film.json'), 'utf8'));
const fps = +(arg('--fps')?.[0] || film.fps || 24), W = film.width || 1920, H = film.height || 1080;
const total = Math.round(film.duration_s * fps);
let frames;
if (arg('--times')) frames = arg('--times')[0].split(',').map((t) => ({ t: +t, name: `t_${String(t).replace('.', '_')}` }));
else {
  const [wi, wn] = arg('--worker') ? arg('--worker').slice(0, 2).map(Number) : [0, 1];
  const per = Math.ceil(total / wn), a = wi * per, b = Math.min(total, a + per);
  frames = []; for (let f = a; f < b; f++) frames.push({ t: f / fps, name: `f_${String(f).padStart(5, '0')}` });
}

const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.woff2': 'font/woff2' };
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
  const p = path.join(engineDir, rel);
  if (!p.startsWith(engineDir)) { res.writeHead(403); res.end(); return; }
  fs.readFile(p, (e, d) => {
    if (e) { res.writeHead(404); res.end(); console.log(`ERR missing file ${req.url}`); return; }
    res.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); res.end(d);
  });
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));

let errors = 0;
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader',
  '--ignore-gpu-blocklist', '--enable-webgl', '--disable-gpu-sandbox'] });
const page = await browser.newPage({ viewport: { width: W, height: H } });
page.on('pageerror', (e) => { errors++; console.log(`ERR pageerror: ${String(e.message || e).slice(0, 500)}`); });
page.on('console', (m) => { if (m.type() === 'error') { errors++; console.log(`ERR console: ${m.text().slice(0, 500)}`); } });
try {
  await page.goto(`http://127.0.0.1:${server.address().port}/index.html`, { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction(() => typeof window.setup === 'function' && typeof window.renderFrame === 'function', null, { timeout: 60000 });
  const ts = Date.now(); const info = await page.evaluate(() => window.setup());
  console.log(`INFO setup ${((Date.now() - ts) / 1000).toFixed(1)} s ${JSON.stringify(info)} frames=${frames.length}`);
} catch (e) { console.log(`ERR setup failed: ${String(e.message || e).slice(0, 500)}`); errors++; }
if (!errors) {
  fs.mkdirSync(framesDir, { recursive: true });
  const t0 = Date.now();
  for (const [i, f] of frames.entries()) {
    try {
      await page.evaluate((t) => window.renderFrame(t), f.t);
      await page.screenshot({ path: path.join(framesDir, `${f.name}.jpg`), type: 'jpeg', quality: 94, clip: { x: 0, y: 0, width: W, height: H } });
    } catch (e) { errors++; console.log(`ERR renderFrame(${f.t.toFixed(3)}): ${String(e.message || e).slice(0, 400)}`); break; }
    if (i % 48 === 0) console.log(`INFO ${f.name} ${((Date.now() - t0) / 1000 / (i + 1)).toFixed(2)} s/frame`);
  }
  console.log(`INFO done ${frames.length} frames in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
}
await browser.close(); server.close();
process.exit(errors ? 1 : 0);
