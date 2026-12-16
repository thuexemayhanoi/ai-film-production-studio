// Dựng ảnh thử bộ đạo cụ (ngày + đêm, quạt gập/xoè) và in thống kê tam giác.
// node studio/virtual/tests/props_gallery.mjs <out_dir>
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const OUT = path.resolve(process.argv[2] || 'runs/props_gallery');
fs.mkdirSync(OUT, { recursive: true });
const MIME = { '.js': 'text/javascript', '.html': 'text/html', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const f = path.resolve(ROOT, '.' + p);
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res);
}).listen(0, '127.0.0.1');
await new Promise((ok) => server.once('listening', ok));
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage();
const errs = []; page.on('pageerror', (e) => errs.push(e.message)); page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
await page.goto(`http://127.0.0.1:${server.address().port}/studio/virtual/tests/props_gallery.html`);
await page.waitForFunction('window.galleryReady === true', null, { timeout: 60000 });
let report = null;
for (const [name, opt] of [['day', {}], ['night', { night: true, state: { nen: { lit: true } } }], ['fan_closed', { state: { quat_nan: { open: 0 }, nen: { lit: false } } }]]) {
  const r = await page.evaluate((o) => window.gallery(o), opt);
  fs.writeFileSync(path.join(OUT, `props_${name}.png`), Buffer.from(r.png.split(',')[1], 'base64'));
  report = r.props;
}
await browser.close(); server.close();
fs.writeFileSync(path.join(OUT, 'props_report.json'), JSON.stringify({ props: report, errors: errs }, null, 1));
console.log(JSON.stringify({ ok: errs.length === 0 && report.every((p) => p.triangles <= 3000), props: report, errors: errs }));
