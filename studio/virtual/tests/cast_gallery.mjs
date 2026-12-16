// Ảnh thử dàn diễn viên: toàn thân ngày + đêm, cận mặt 7 biểu cảm cho từng vai; in số tam giác.
// node studio/virtual/tests/cast_gallery.mjs <out_dir> [cast_dir ...]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { fileURLToPath } from 'node:url'; import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const OUT = path.resolve(process.argv[2] || 'runs/cast_gallery');
const DIRS = process.argv.slice(3).length ? process.argv.slice(3) : ['studio/virtual/cast'];
fs.mkdirSync(OUT, { recursive: true });
const profiles = DIRS.flatMap((d) => fs.readdirSync(path.join(ROOT, d)).filter((f) => f.endsWith('.json')).sort()
  .map((f) => JSON.parse(fs.readFileSync(path.join(ROOT, d, f), 'utf8'))).filter((p) => p.schema === 'studio.cast/1'));
const MIME = { '.js': 'text/javascript', '.html': 'text/html', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const f = path.resolve(ROOT, '.' + decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res);
}).listen(0, '127.0.0.1');
await new Promise((ok) => server.once('listening', ok));
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1600, height: 700 } });
const errs = []; page.on('pageerror', (e) => errs.push(e.message)); page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
await page.goto(`http://127.0.0.1:${server.address().port}/studio/virtual/tests/cast_gallery.html`);
await page.waitForFunction('window.galleryReady === true', null, { timeout: 60000 });
const shot = async (name, opt) => {
  const info = await page.evaluate((o) => window.gallery(o), opt);
  await page.locator('canvas').first().screenshot({ path: path.join(OUT, name) });
  return info;
};
const report = { full: await shot('cast_day.png', { profiles }), errors: errs };
await shot('cast_night.png', { profiles, night: true });
await shot('cast_back.png', { profiles, back: true });
const EX = ['neutral', 'fear', 'sad', 'angry', 'surprise', 'suspicious', 'calm'];
report.faces = [];
for (const p of profiles) report.faces.push(await shot(`face_${p.id}.png`, { profiles: [p], mode: 'faces', exprs: EX, width: 1600, height: 420 }));
await browser.close(); server.close();
report.ok = errs.length === 0;
fs.writeFileSync(path.join(OUT, 'cast_report.json'), JSON.stringify(report, null, 1));
console.log(JSON.stringify({ ok: report.ok, errors: errs, actors: report.full.map((a) => [a.id, a.triangles]) }));
