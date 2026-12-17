// VS03 QA diễn viên: Q09 trượt chân ≤ 2 cm, tay–đích ≤ 1 cm, đèn đặt ≤ 1 cm và không giật, cửa đúng trạng thái cuối, thân không xuyên vật.
// Dùng: node studio/virtual/tests/actor_qa.mjs <shot.json> [out.json]
import { createRequire } from 'node:module';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const shotPath = path.resolve(process.argv[2] || path.join(root, 'studio/virtual/tests/shots/VS03_A04_threshold.json'));
const outPath = process.argv[3] || path.join(root, 'runs/VS03-actors/evidence/actor_qa.json');
fs.mkdirSync(path.dirname(outPath), { recursive: true });
const shot = JSON.parse(fs.readFileSync(shotPath, 'utf8'));
const mime = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.html': 'text/html' };
const srv = http.createServer((q, r) => { if (q.url === '/favicon.ico') { r.writeHead(204); r.end(); return; } const p = path.join(root, decodeURIComponent(q.url.split('?')[0])); if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mime[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(r); });
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage();
const errs = []; pg.on('pageerror', (e) => errs.push(e.message)); pg.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
pg.on('request', (q) => { if (!q.url().startsWith('http://127.0.0.1')) errs.push('chặn mạng ngoài: ' + q.url()); });
await pg.goto(`http://127.0.0.1:${srv.address().port}/studio/virtual/render/stage.html`);
await pg.waitForFunction(() => window.stageReady === true, null, { timeout: 60000 });
await pg.evaluate((s) => window.stage.init({ setPath: '/' + (s.set_path || 'sets/STUDIO-01/set.json'), quality: 'low', width: 320, height: 180, shot: s }), shot);
const [f0, f1] = shot.frames;
const probes = await pg.evaluate(([a, z]) => { const o = []; for (let f = a; f < z; f++) o.push(window.stage.probeFrame(f)); return o; }, [f0, f1]);
const colliders = await pg.evaluate(() => window.stage.world.colliders.map((c) => ({ ...c })));
const anchors = await pg.evaluate(() => { const d = (v) => [v.x, -v.z, v.y]; const w = window.stage.world; return { top: d(w.anchor('TABLE_01.top_lamp')), stand: d(w.anchor('TABLE_01.stand')) }; }); // anchor trả Vector3 three
await b.close(); srv.close();

const d2 = (a, c) => Math.hypot(a[0] - c[0], a[1] - c[1]);
const d3 = (a, c) => Math.hypot(a[0] - c[0], a[1] - c[1], a[2] - c[2]);
const ids = Object.keys(probes[0].actors?.actors || {});
const R = { shot: shot.shot_id, frames: shot.frames, checks: [], per_actor: {} };
const check = (id, ok, info) => { R.checks.push({ id, ok, ...info }); console.log(ok ? 'PASS' : 'FAIL', id, JSON.stringify(info)); };
for (const id of ids) {
  let slide = 0, slideAt = null, handErr = 0, handAt = null, hipMax = 0, clear = Infinity, clearAt = null, clearId = null;
  for (let i = 0; i < probes.length; i++) {
    const A = probes[i].actors.actors[id], fk = A.fk || {};
    for (const s of ['L', 'R']) {
      const e = fk['err' + s + '_cm']; if (e != null && A.contact?.[s] && e > handErr) { handErr = e; handAt = probes[i].frame; }
      if (i > 0) {
        const P = probes[i - 1].actors.actors[id];
        if (P.stance?.[s] && A.stance?.[s] && P.fk && fk['foot' + s]) {
          const m = d3(P.fk['foot' + s], fk['foot' + s]) * 100;
          if (m > slide) { slide = m; slideAt = probes[i].frame; }
        }
      }
    }
    // thân (vòng tròn r = 0.16 m quanh khung chậu) không được chồng va chạm tĩnh
    const p = A.pos;
    for (const c of colliders) {
      if (String(c.id).startsWith('DOOR_01')) continue; // cửa động kiểm riêng bằng trạng thái
      let g;
      if (c.kind === 'circle') g = d2(p, [c.cx, c.cy]) - c.r;
      else { const ca = Math.cos(-c.rot), sa = Math.sin(-c.rot), lx = (p[0] - c.cx) * ca - (p[1] - c.cy) * sa, ly = (p[0] - c.cx) * sa + (p[1] - c.cy) * ca; g = Math.hypot(Math.max(Math.abs(lx) - c.hw, 0), Math.max(Math.abs(ly) - c.hh, 0)); }
      if (g < clear) { clear = g; clearAt = probes[i].frame; clearId = c.id; }
    }
  }
  R.per_actor[id] = { foot_slide_max_cm: +slide.toFixed(3), at: slideAt, hand_err_max_cm: +handErr.toFixed(3), hand_at: handAt, body_clearance_m: +clear.toFixed(3), clearance_at: clearAt, nearest: clearId };
  check(`Q09_foot_slide_${id}`, slide <= 2, { max_cm: +slide.toFixed(2), at: slideAt });
  check(`Q_hand_reach_${id}`, handErr <= 1, { max_cm: +handErr.toFixed(2), at: handAt });
  check(`Q_body_clearance_${id}`, clear >= 0.16, { min_m: +clear.toFixed(3), at: clearAt, nearest: clearId });
}
// Đèn: khi thuộc bàn phải đúng anchor; khung đổi chủ không giật
let lampErr = 0, jump = 0, jumpAt = null;
for (let i = 0; i < probes.length; i++) {
  const q = probes[i];
  if (q.lamp_at === 'TABLE_01.top_lamp') lampErr = Math.max(lampErr, d3(q.lamp_pos, anchors.top) * 100);
  if (i > 0 && probes[i - 1].lamp_at !== q.lamp_at) { const j = d3(probes[i - 1].lamp_pos, q.lamp_pos) * 100; if (j > jump) { jump = j; jumpAt = q.frame; } }
}
check('Q_lamp_place', lampErr <= 1, { max_cm: +lampErr.toFixed(3) });
check('Q_lamp_handover_no_pop', jump <= 1, { jump_cm: +jump.toFixed(3), at: jumpAt });
const last = probes[probes.length - 1];
// hai kiểm tra kịch bản riêng của cảnh mẫu A04 (Mai mở cửa vào nhà); shot khác khai báo shot.qa_expect hoặc bỏ qua
const isA04 = /A04/.test(String(shot.shot_id || shotPath));
const ex = shot.qa_expect || (isA04 ? { door: { open_deg: 85, latched: false }, mai_at_stand: true } : {});
if (ex.door) check('Q_door_end_state', last.door.latched === !!ex.door.latched && Math.abs(last.door.open_deg - ex.door.open_deg) < 0.5, last.door);
if (ex.mai_at_stand && ids.includes('MAI')) check('Q_end_mark_MAI', d2(last.actors.actors.MAI.pos, anchors.stand) <= 0.05, { dist_m: +d2(last.actors.actors.MAI.pos, anchors.stand).toFixed(3) });
check('Q_page_errors', errs.length === 0, { errors: errs.slice(0, 5) });
R.ok = R.checks.every((c) => c.ok);
fs.writeFileSync(outPath, JSON.stringify(R, null, 1));
console.log(R.ok ? 'TẤT CẢ PASS' : 'CÓ FAIL', '→', path.relative(root, outPath));
process.exit(R.ok ? 0 : 1);
