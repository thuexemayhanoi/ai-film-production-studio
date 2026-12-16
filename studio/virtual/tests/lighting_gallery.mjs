// Ảnh so sánh các preset ánh sáng của set (cùng một góc máy) + kiểm hiệu ứng chập chờn/chớp tất định.
// node studio/virtual/tests/lighting_gallery.mjs <out_dir> [preset ...]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const OUT = path.resolve(process.argv[2] || 'runs/lighting_gallery');
fs.mkdirSync(OUT, { recursive: true });
const SET = JSON.parse(fs.readFileSync(path.join(ROOT, 'sets/STUDIO-01/set.json'), 'utf8'));
const presets = process.argv.slice(3).length ? process.argv.slice(3) : Object.keys(SET.lighting_presets);
const MIME = { '.js': 'text/javascript', '.html': 'text/html', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const f = path.resolve(ROOT, '.' + decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res);
}).listen(0, '127.0.0.1');
await new Promise((ok) => server.once('listening', ok));
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 960, height: 540 } });
const errs = []; page.on('pageerror', (e) => errs.push(e.message)); page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
await page.goto(`http://127.0.0.1:${server.address().port}/studio/virtual/render/stage.html`);
await page.waitForFunction('!!window.stage');
const VIEWS = { yard: { pos: [0.6, 12.9, 1.6], look: [0.0, 18.0, 1.6], focal_mm: 24 }, porch: { pos: [1.4, 15.6, 1.5], look: [-0.2, 18.2, 1.4], focal_mm: 30 } };
const report = [];
await page.evaluate(() => window.stage.init({ setPath: '/sets/STUDIO-01/set.json', quality: 'high', width: 960, height: 540, lighting: 'night_oil_lamp' }));
for (const name of presets) {
  for (const [vn, cam] of Object.entries(VIEWS)) {
    // khung cần xem: f0; preset có chớp → khung chớp mạnh nhất trong 20 s đầu; có đèn chập chờn → khung sáng nhất/tối nhất
    await page.evaluate((n) => window.stage.applyFrame(window.stage.evalShot({ lighting: n, camera: { keys: [{ f: 0, pos: [0, 12, 1.6], look: [0, 18, 1.6], focal_mm: 24 }] } }, 0)), name);
    const fxs = await page.evaluate(() => Array.from({ length: 480 }, (_, f) => window.stage.fxAt(f)));
    const frames = [0];
    if (vn === 'yard' && fxs.some((v) => v.flash > 0)) frames.push(fxs.reduce((b, v, f) => (v.flash > fxs[b].flash ? f : b), 0));
    if (vn === 'porch' && fxs[0].flicker.length) {
      const k = fxs.map((v) => v.flicker[0]);
      frames.push(k.indexOf(Math.max(...k)), k.indexOf(Math.min(...k)));
      report.push({ preset: name, flicker_range: [Math.min(...k), Math.max(...k)].map((x) => +x.toFixed(3)) });
    }
    if (fxs.some((v) => v.flash > 0)) report.push({ preset: name, flash_frames: fxs.flatMap((v, f) => (v.flash >= 0.6 ? [f] : [])) });
    for (const frame of frames) {
      const P = SET.lighting_presets[name];
      const lit = P.lamp_lit ?? !!P.moon;
      await page.evaluate(async ({ name, cam, frame, lit }) => {
        const shot = { lighting: name, camera: { keys: [{ f: 0, ...cam }] }, door: [{ f: 0, open_deg: 0, latched: false, lift: 0 }], lamp: [{ f: 0, lit, at: 'TABLE_01.top_lamp' }] };
        await window.stage.applyFrame(window.stage.evalShot(shot, frame));
      }, { name, cam, frame, lit });
      // canvas WebGL không preserveDrawingBuffer → chụp phần tử như render.mjs, không dùng toDataURL
      const buf = await page.locator('canvas').first().screenshot({ type: 'png' });
      const fn = `${name}_${vn}_f${frame}.png`; fs.writeFileSync(path.join(OUT, fn), buf);
      report.push({ preset: name, view: vn, frame, file: fn, bytes: buf.length });
    }
  }
}
// tất định: render lại cùng frame phải giống từng byte
await page.evaluate(async () => { const shot = { lighting: 'night_oil_lamp', camera: { keys: [{ f: 0, pos: [0.6, 12.9, 1.6], look: [0, 18, 1.6], focal_mm: 24 }] }, door: [{ f: 0, open_deg: 0, latched: false, lift: 0 }], lamp: [{ f: 0, lit: true, at: 'TABLE_01.top_lamp' }] };
  await window.stage.applyFrame(window.stage.evalShot(shot, 0)); });
const againBuf = await page.locator('canvas').first().screenshot({ type: 'png' });
const firstPath = path.join(OUT, 'night_oil_lamp_yard_f0.png');
const det = presets.includes('night_oil_lamp') && fs.existsSync(firstPath) ? againBuf.equals(fs.readFileSync(firstPath)) : null;
await browser.close(); server.close();
const ok = errs.length === 0 && det !== false && report.every((r) => !r.file || r.bytes > 50000);
fs.writeFileSync(path.join(OUT, 'lighting_report.json'), JSON.stringify({ ok, deterministic: det, errors: errs, shots: report }, null, 1));
console.log(JSON.stringify({ ok, deterministic: det, errors: errs, n: report.length }));
