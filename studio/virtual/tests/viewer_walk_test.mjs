// Q02/Q03 tự động trên trình xem thật: cửa đóng chặn người, nhấc then + mở cửa thì đi qua được.
import { createRequire } from 'node:module';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const outDir = process.argv[2] || path.join(root, 'runs/VS02-route/evidence');
fs.mkdirSync(outDir, { recursive: true });
const mime = { '.js': 'text/javascript', '.json': 'application/json', '.html': 'text/html', '.css': 'text/css' };
const srv = http.createServer((q, r) => { if (q.url === '/favicon.ico') { r.writeHead(204); r.end(); return; } const p = path.join(root, decodeURIComponent(q.url.split('?')[0])); if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mime[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage({ viewport: { width: 1280, height: 720 } });
const errs = []; pg.on('pageerror', (e) => errs.push(e.message)); pg.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
await pg.goto(`http://127.0.0.1:${srv.address().port}/studio/virtual/viewer/index.html?mode=walk&light=night&q=low&at=DOOR_01`);
await pg.waitForFunction(() => window.studio && window.studio.getState, null, { timeout: 60000 });
await pg.waitForTimeout(1500);
const st = () => pg.evaluate(() => window.studio.getState());
const results = []; const check = (id, ok, info) => { results.push({ id, ok, info }); console.log(ok ? 'PASS' : 'FAIL', id, JSON.stringify(info)); };
await pg.screenshot({ path: path.join(outDir, 'viewer_door_closed.jpg'), type: 'jpeg', quality: 80 });
// 1) Cửa đóng: đợi đến sát cửa rồi tiếp tục đi
await pg.mouse.click(900, 400);
await pg.keyboard.down('w');
await pg.waitForFunction(() => window.studio.getState().pos[1] > 17.6, null, { timeout: 60000 });
await pg.waitForTimeout(1000);
await pg.keyboard.up('w');
let s = await st(); check('Q03_closed_blocks', JSON.stringify(s).length > 0 && (s.pos?.[1] ?? s.position?.y ?? 99) < 17.9, s);
// 2) E nhấc then, E mở cửa
await pg.keyboard.press('e'); await pg.waitForFunction(() => !window.studio.getState().door.latched, null, { timeout: 60000 }); await pg.keyboard.press('e'); await pg.waitForFunction(() => !window.studio.getState().door.animating, null, { timeout: 60000 });
s = await st(); check('Q03_door_opened', s.door.latched === false && s.door.open_deg >= 80, s.door);
await pg.screenshot({ path: path.join(outDir, 'viewer_door_open.jpg'), type: 'jpeg', quality: 80 });
// 3) Đi qua ngưỡng vào trong
await pg.keyboard.down('w'); await pg.waitForFunction(() => window.studio.getState().pos[1] > 18.5, null, { timeout: 60000 }); await pg.keyboard.up('w');
s = await st(); const y = s.pos?.[1] ?? s.position?.y; check('Q03_pass_threshold', y > 18.5, { y, z: s.pos?.[2] });
await pg.screenshot({ path: path.join(outDir, 'viewer_inside.jpg'), type: 'jpeg', quality: 80 });
// 4) Đụng tường bên trong: đi sang phải để tránh cánh cửa mở bên trái, tới sát tường đông
await pg.keyboard.down('d');
await pg.waitForFunction(() => window.studio.getState().pos[0] > 3.3, null, { timeout: 60000 });
await pg.waitForTimeout(1000);
await pg.keyboard.up('d');
s = await st(); const x = s.pos?.[0] ?? s.position?.x; check('Q02_wall_stop', x > 3.3 && x < 3.78, { x });
// 5) Lưu cảnh → làm rối trạng thái → mở lại → phải trùng (VS02 save/load)
const saved = await pg.evaluate(() => window.studio.saveScene());
await pg.evaluate(() => { window.studio.teleport('GATE_01'); window.studio.setDoor(0, true, 0); window.studio.setLighting('day_morning'); });
const lr = await pg.evaluate((sc) => window.studio.loadScene(JSON.stringify(sc)), saved);
const back = await pg.evaluate(() => window.studio.saveScene());
const same = JSON.stringify({ ...saved, quality: 0 }) === JSON.stringify({ ...back, quality: 0 });
check('VS02_save_load_roundtrip', lr.ok && same, { saved, back });
// 6) Tệp cảnh hỏng phải bị từ chối, không làm hỏng trạng thái
const bad = await pg.evaluate(() => window.studio.loadScene({ schema: 'studio.scene/1', set_id: 'STUDIO-99', pos: [0, 0, 0], door: { open_deg: 60, latched: true } }));
const after = await pg.evaluate(() => window.studio.saveScene());
check('VS02_reject_bad_scene', !bad.ok && bad.errors.length >= 2 && JSON.stringify(after) === JSON.stringify(back), bad);
fs.writeFileSync(path.join(outDir, 'scene_sample.json'), JSON.stringify(saved, null, 2));
// 7) Bản đồ va chạm có ID (nhìn từ trên xuống, dữ liệu XY)
const cmap = await pg.evaluate(() => window.studio.world.colliders.map((c) => ({ ...c })));
const ids = [...new Set(cmap.map((c) => String(c.id || '?').split('/')[0]))].sort();
check('VS02_collision_ids', cmap.length > 20 && cmap.every((c) => c.id) && ['DOOR_01', 'WELL_01', 'TABLE_01', 'HOUSE_01'].every((k) => ids.includes(k)), { count: cmap.length, objects: ids.length });
fs.writeFileSync(path.join(outDir, 'collision_map.json'), JSON.stringify({ schema: 'studio.collision_map/1', count: cmap.length, objects: ids, colliders: cmap.map((c) => Object.fromEntries(Object.entries(c).map(([k, v]) => [k, typeof v === 'number' ? Math.round(v * 1000) / 1000 : v]))) }, null, 1));
const svg = await pg.evaluate((cm) => {
  const S = 22, X0 = -9, Y1 = 26, W = 18 * S, H = 32 * S, P = (x, y) => [(x - X0) * S, (Y1 - y) * S];
  let o = `<svg xmlns='http://www.w3.org/2000/svg' width='${W}' height='${H}' viewBox='0 0 ${W} ${H}'><rect width='100%' height='100%' fill='#111'/>`;
  for (let g = -9; g <= 9; g += 1) { const [x] = P(g, 0); o += `<line x1='${x}' y1='0' x2='${x}' y2='${H}' stroke='#222'/>`; }
  for (let g = -6; g <= 26; g += 1) { const [, y] = P(0, g); o += `<line x1='0' y1='${y}' x2='${W}' y2='${y}' stroke='#222'/>`; }
  for (const c of cm) {
    const col = String(c.id).startsWith('DOOR') ? '#f84' : String(c.id).startsWith('HOUSE') ? '#9cf' : '#8d8';
    if (c.kind === 'circle') { const [x, y] = P(c.cx, c.cy); o += `<circle cx='${x}' cy='${y}' r='${c.r * S}' fill='none' stroke='${col}'/>`; }
    else { const [x, y] = P(c.cx, c.cy); o += `<rect x='${-c.hw * S}' y='${-c.hh * S}' width='${2 * c.hw * S}' height='${2 * c.hh * S}' transform='translate(${x} ${y}) rotate(${-c.rot * 180 / Math.PI})' fill='none' stroke='${col}'/>`; }
  }
  const lab = {}; for (const c of cm) { const k = String(c.id).split('/')[0]; (lab[k] ||= []).push(c); }
  for (const [k, arr] of Object.entries(lab)) { const cx = arr.reduce((a, c) => a + c.cx, 0) / arr.length, cy = arr.reduce((a, c) => a + c.cy, 0) / arr.length; const [x, y] = P(cx, cy); if (x > 0 && x < W && y > 0 && y < H) o += `<text x='${x}' y='${y}' fill='#fff' font-size='10' font-family='monospace' text-anchor='middle'>${k}</text>`; }
  return o + '</svg>';
}, cmap);
fs.writeFileSync(path.join(outDir, 'collision_map.svg'), svg);
fs.writeFileSync(path.join(outDir, 'viewer_walk_test.json'), JSON.stringify({ results, errors: errs }, null, 2));
console.log('page errors:', errs.length ? errs.slice(0, 5) : 'none');
await b.close(); srv.close(); process.exit(results.every((r) => r.ok) && !errs.length ? 0 : 1);
