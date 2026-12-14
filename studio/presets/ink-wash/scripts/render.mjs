// Preset ink-wash · render khung JPEG bằng Chromium headless + SwiftShader (theo harness CP05/CP07).
// usage: node render.mjs <presetDir> <film.json> <framesDir> [--worker i n] [--times t1,t2] 
// Phục vụ presetDir làm web root, chép film.json vào runtime/film.json, mở runtime/index.html.
import { chromium } from 'playwright';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const [root, filmPath, framesDir] = process.argv.slice(2, 5).map((p) => path.resolve(p));
const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv.slice(i + 1) : null; };
const film = JSON.parse(fs.readFileSync(filmPath, 'utf8'));
fs.writeFileSync(path.join(root, 'runtime', 'film.json'), JSON.stringify(film));
const fps = film.fps || 24, total = Math.round(film.duration_s * fps);
let frames;
if (arg('--times')) frames = arg('--times')[0].split(',').map((t) => ({ t: +t, name: `t_${String(t).replace('.', '_')}` }));
else { const [wi, wn] = arg('--worker') ? arg('--worker').slice(0, 2).map(Number) : [0, 1]; const per = Math.ceil(total / wn), a = wi * per, b = Math.min(total, a + per); frames = []; for (let f = a; f < b; f++) frames.push({ t: f / fps, name: `f_${String(f).padStart(5, '0')}` }); }
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => { const p = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  if (!p.startsWith(root)) { r.writeHead(403); r.end(); return; }
  fs.readFile(p, (e, d) => { if (e) { r.writeHead(404); r.end(); console.log(`ERR missing ${q.url}`); return; } r.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); r.end(d); }); });
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
let errors = 0;
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl', '--disable-gpu-sandbox'] });
const pg = await b.newPage({ viewport: { width: 1920, height: 1080 } });
pg.on('pageerror', (e) => { errors++; console.log(`ERR pageerror: ${String(e.message || e).slice(0, 500)}`); });
pg.on('console', (m) => { if (m.type() === 'error') { errors++; console.log(`ERR console: ${m.text().slice(0, 400)}`); } });
try {
  await pg.goto(`http://127.0.0.1:${srv.address().port}/runtime/index.html`, { waitUntil: 'load', timeout: 120000 });
  await pg.waitForFunction(() => typeof window.setup === 'function', null, { timeout: 60000 });
  const t = Date.now(); const info = await pg.evaluate(() => window.setup());
  console.log(`INFO setup ${((Date.now() - t) / 1000).toFixed(1)} s ${JSON.stringify(info)} frames=${frames.length}`);
} catch (e) { errors++; console.log(`ERR setup: ${String(e.message || e).slice(0, 500)}`); }
if (!errors) {
  fs.mkdirSync(framesDir, { recursive: true }); const t0 = Date.now();
  for (const [i, f] of frames.entries()) {
    try { await pg.evaluate((t) => window.renderFrame(t), f.t); await pg.screenshot({ path: path.join(framesDir, `${f.name}.jpg`), type: 'jpeg', quality: 93 }); }
    catch (e) { errors++; console.log(`ERR frame ${f.t}: ${String(e.message || e).slice(0, 400)}`); break; }
    if (i % 48 === 0) console.log(`INFO ${f.name} ${((Date.now() - t0) / 1000 / (i + 1)).toFixed(2)} s/frame`);
  }
  console.log(`INFO done ${frames.length} frames in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
}
await b.close(); srv.close(); process.exit(errors ? 1 : 0);
