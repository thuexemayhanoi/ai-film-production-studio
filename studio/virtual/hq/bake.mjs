// HQ bake: chạy chính engine Three.js (giải chuyển động, camera, đạo cụ) rồi ghi dữ liệu từng khung
// cho trình dựng Blender Cycles (studio/virtual/hq/hq_render.py). Không vẽ hình ở bước này.
// Dùng: node studio/virtual/hq/bake.mjs <shot.json> --out <dir> [--from F --to F] [--world]
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../../..');
const LAUNCH_ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.wav': 'audio/wav' };

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const shotPath = path.resolve(args[0]);
const outDir = path.resolve(opt('--out', 'hq_bake'));
const shot = JSON.parse(fs.readFileSync(shotPath, 'utf8'));
const f0 = +opt('--from', shot.frames[0]), f1 = +opt('--to', shot.frames[1]);
const setPath = '/' + path.relative(ROOT, path.resolve(ROOT, shot.set_path || 'sets/STUDIO-01/set.json')).split(path.sep).join('/');

const server = http.createServer(async (req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (p.includes('\0') || p.split(/[\\/]/).includes('..')) { res.writeHead(403).end(); return; }
  const file = path.resolve(ROOT, '.' + p);
  if (!file.startsWith(ROOT + path.sep)) { res.writeHead(403).end(); return; }
  const st = await fsp.stat(file).catch(() => null);
  if (!st?.isFile()) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'content-type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch({ headless: true, args: LAUNCH_ARGS });
try {
  const page = await (await browser.newContext({ viewport: { width: 640, height: 360 } })).newPage();
  const errs = [];
  page.on('pageerror', (e) => errs.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
  await page.route('**/*', (r) => (r.request().url().startsWith(base + '/') ? r.continue() : r.abort()));
  await page.goto(base + '/studio/virtual/render/stage.html', { waitUntil: 'load' });
  await page.waitForFunction(() => typeof window.stage?.bakeFrame === 'function');
  await page.evaluate(async ([setPath, shot]) => window.stage.init({ setPath, quality: 'high', width: 640, height: 360, lighting: shot.lighting, shot }), [setPath, shot]);
  if (errs.length) throw new Error(errs.join('\n'));
  await fsp.mkdir(outDir, { recursive: true });
  if (args.includes('--world')) {
    const b64 = await page.evaluate(async (f) => { await window.stage.bakeFrame(f); return window.stage.exportGLB(); }, f0);
    await fsp.writeFile(path.join(outDir, 'world.glb'), Buffer.from(b64, 'base64'));
    console.log('world.glb', (Buffer.from(b64, 'base64').length / 1e6).toFixed(1), 'MB');
  }
  const frames = [];
  const t0 = Date.now();
  for (let f = f0; f < f1; f++) {
    frames.push(await page.evaluate((f) => window.stage.bakeFrame(f), f));
    if (errs.length) throw new Error(errs.join('\n'));
  }
  const bake = { schema: 'studio.hq.bake/1', shot_id: shot.id || shot.shot_id || path.basename(shotPath, '.json'), fps: shot.fps || 24,
    set_path: shot.set_path, lighting: shot.lighting, frames_range: [f0, f1], frames };
  await fsp.writeFile(path.join(outDir, 'bake.json'), JSON.stringify(bake));
  console.log(`bake ${frames.length} khung, ${((Date.now() - t0) / 1000).toFixed(1)} s ->`, path.join(outDir, 'bake.json'));
} finally { await browser.close(); server.close(); }
