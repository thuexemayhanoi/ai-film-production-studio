// Kiểm nhanh: nạp stage, init, render 1 khung, in mọi lỗi trang. Dùng khi debug.
import { createRequire } from 'node:module';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const mime = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.html': 'text/html', '.png': 'image/png' };
const srv = http.createServer((q, r) => { const p = path.join(root, decodeURIComponent(q.url.split('?')[0])); if (!p.startsWith(root) || !fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mime[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const port = srv.address().port;
const shotPath = process.argv[2] || 'studio/virtual/tests/shots/VS01_yard_to_house.json';
const frames = String(process.argv[3] || '0').split(',').map(Number); const out = process.argv[4] || '/tmp/smoke';
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage({ viewport: { width: 960, height: 540 } });
pg.on('console', (m) => { if (['error', 'warning'].includes(m.type())) console.log('[' + m.type() + ']', m.text()); });
pg.on('pageerror', (e) => console.log('[pageerror]', e.message));
await pg.goto(`http://127.0.0.1:${port}/studio/virtual/render/stage.html`);
await pg.waitForFunction(() => window.stageReady, null, { timeout: 30000 });
const shot = JSON.parse(fs.readFileSync(path.join(root, shotPath), 'utf8'));
let t = Date.now();
const info = await pg.evaluate((s) => window.stage.init({ shot: s, width: 960, height: 540 }), shot);
console.log('init', Date.now() - t, 'ms', JSON.stringify(info));
for (const frame of frames) {
  t = Date.now();
  const r = await pg.evaluate((f) => window.stage.renderShotFrame(f), frame);
  console.log('frame', Date.now() - t, 'ms', JSON.stringify(r));
  const data = await pg.evaluate(() => window.stage.canvasPNG());
  fs.writeFileSync(`${out}_${String(frame).padStart(4, '0')}.png`, Buffer.from(data.split(',')[1], 'base64'));
}
await b.close(); srv.close();
