// Xuất mốc âm thanh từ CHÍNH bộ giải diễn viên: khung chạm gót (bước chân), trạng thái cửa, đổi chủ đèn.
// Dùng: node studio/virtual/post/export_cues.mjs <shot.json> <out.json>
import { createRequire } from 'node:module';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const shot = JSON.parse(fs.readFileSync(path.resolve(process.argv[2]), 'utf8'));
const out = path.resolve(process.argv[3]);
const mime = { '.js': 'text/javascript', '.json': 'application/json', '.html': 'text/html' };
const srv = http.createServer((q, r) => { const p = path.join(root, decodeURIComponent(q.url.split('?')[0])); if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mime[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage();
await pg.goto(`http://127.0.0.1:${srv.address().port}/studio/virtual/render/stage.html`);
await pg.waitForFunction(() => window.stageReady === true, null, { timeout: 60000 });
await pg.evaluate((s) => window.stage.init({ setPath: '/' + (s.set_path || 'sets/STUDIO-01/set.json'), quality: 'low', width: 160, height: 90, shot: s }), shot);
const [f0, f1] = shot.frames;
const P = await pg.evaluate(([a, z]) => { const o = []; for (let f = a; f < z; f++) o.push(window.stage.probeFrame(f)); return o; }, [f0, f1]);
await b.close(); srv.close();
const cues = { schema: 'studio.cues/1', shot: shot.shot_id, fps: shot.fps || 24, frames: shot.frames, footfalls: [], door: [], lamp: [] };
for (let i = 1; i < P.length; i++) {
  const A = P[i].actors?.actors || {}, B = P[i - 1].actors?.actors || {};
  for (const [id, a] of Object.entries(A)) {
    for (const s of ['L', 'R']) if (a.stance?.[s] && !B[id]?.stance?.[s]) {
      const [fx, fy] = a.feet[s]; // vật liệu sàn theo vị trí trong STUDIO-01 (nhà lát gạch men, hiên gạch, sân đất)
      const floor = fy >= 18 && Math.abs(fx) <= 4 ? 'tile' : fy >= 16.75 && Math.abs(fx) <= 4.5 ? 'brick' : 'earth';
      cues.footfalls.push({ frame: P[i].frame, actor: id, foot: s, pos: a.feet[s], floor });
    }
  }
  const d0 = P[i - 1].door, d1 = P[i].door;
  if (d1.lift > d0.lift && d0.lift === 0) cues.door.push({ frame: P[i].frame, kind: 'latch_lift' });
  if (d1.latched !== d0.latched) cues.door.push({ frame: P[i].frame, kind: d1.latched ? 'latch_drop' : 'latch_free' });
  if (d1.open_deg > d0.open_deg + 0.05 && !(P[i - 2] && P[i - 1].door.open_deg > P[i - 2].door.open_deg + 0.05)) cues.door.push({ frame: P[i].frame, kind: 'swing_start' });
  if (d0.open_deg > (P[i - 2]?.door.open_deg ?? d0.open_deg) + 0.05 && Math.abs(d1.open_deg - d0.open_deg) < 0.05) cues.door.push({ frame: P[i].frame, kind: 'swing_end' });
  if (P[i].lamp_at !== P[i - 1].lamp_at) cues.lamp.push({ frame: P[i].frame, kind: 'handover', from: P[i - 1].lamp_at, to: P[i].lamp_at });
}
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(cues, null, 1));
console.log(`bước chân ${cues.footfalls.length}, cửa ${cues.door.length}, đèn ${cues.lamp.length} → ${path.relative(root, out)}`);
