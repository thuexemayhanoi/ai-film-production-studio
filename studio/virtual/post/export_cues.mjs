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
const cues = { schema: 'studio.cues/1', shot: shot.shot_id, fps: shot.fps || 24, frames: shot.frames, footfalls: [], door: [], lamp: [], world: [] };
// Vật liệu sàn suy từ set: nhà (gạch men), hiên/sân/đường gạch (gạch), còn lại đất.
const SET = JSON.parse(fs.readFileSync(path.join(root, shot.set_path || 'sets/STUDIO-01/set.json'), 'utf8'));
const rects = [];
for (const o of SET.objects || []) {
  if (o.type === 'house_three_bay') rects.push({ x0: o.min[0], y0: o.min[1], x1: o.max[0], y1: o.max[1], m: 'tile' }, { x0: o.min[0] - 0.5, y0: o.min[1] - 1.25, x1: o.max[0] + 0.5, y1: o.min[1], m: 'brick' });
  else if (o.type === 'brick_yard') rects.push({ x0: o.min[0], y0: o.min[1], x1: o.max[0], y1: o.max[1], m: 'brick' });
  else if (o.type === 'brick_lane') { const w = o.width / 2; rects.push({ x0: Math.min(o.from[0], o.to[0]) - w, y0: Math.min(o.from[1], o.to[1]), x1: Math.max(o.from[0], o.to[0]) + w, y1: Math.max(o.from[1], o.to[1]), m: 'brick' }); }
}
function floorAt(x, y) { for (const r of rects) if (x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1) return r.m; return 'earth'; }
for (let i = 1; i < P.length; i++) {
  const A = P[i].actors?.actors || {}, B = P[i - 1].actors?.actors || {};
  for (const [id, a] of Object.entries(A)) {
    for (const s of ['L', 'R']) if (a.stance?.[s] && !B[id]?.stance?.[s]) {
      const [fx, fy] = a.feet[s]; // vật liệu sàn theo vị trí trong STUDIO-01 (nhà lát gạch men, hiên gạch, sân đất)
      const floor = floorAt(fx, fy);
      cues.footfalls.push({ frame: P[i].frame, actor: id, foot: s, pos: a.feet[s], floor });
    }
  }
  const d0 = P[i - 1].door, d1 = P[i].door;
  if (d1.lift > d0.lift && d0.lift === 0) cues.door.push({ frame: P[i].frame, kind: 'latch_lift' });
  if (d1.latched !== d0.latched) cues.door.push({ frame: P[i].frame, kind: d1.latched ? 'latch_drop' : 'latch_free' });
  if (d1.open_deg > d0.open_deg + 0.05 && !(P[i - 2] && P[i - 1].door.open_deg > P[i - 2].door.open_deg + 0.05)) cues.door.push({ frame: P[i].frame, kind: 'swing_start' });
  if (d0.open_deg > (P[i - 2]?.door.open_deg ?? d0.open_deg) + 0.05 && Math.abs(d1.open_deg - d0.open_deg) < 0.05) cues.door.push({ frame: P[i].frame, kind: 'swing_end' });
  const W0 = P[i - 1].actors?.world || {}, W1 = P[i].actors?.world || {};
  for (const [obj, w] of Object.entries(W1)) {
    const u0 = W0[obj]?.u ?? 0;
    if (w.u > 0 && u0 === 0) cues.world.push({ frame: P[i].frame, kind: 'shift_start', object: obj, intentional: true });
    if (w.u >= 1 && u0 < 1) cues.world.push({ frame: P[i].frame, kind: 'shift_end', object: obj, intentional: true });
  }
  if (P[i].lamp_at !== P[i - 1].lamp_at) cues.lamp.push({ frame: P[i].frame, kind: 'handover', from: P[i - 1].lamp_at, to: P[i].lamp_at });
}
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(cues, null, 1));
console.log(`bước chân ${cues.footfalls.length}, cửa ${cues.door.length}, đèn ${cues.lamp.length}, vật ${cues.world.length} → ${path.relative(root, out)}`);
