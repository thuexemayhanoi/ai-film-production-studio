#!/usr/bin/env node
// render.mjs — CLI kết xuất khung hình phim trường 3D (Playwright Chromium headless + SwiftShader CPU).
// Dùng chung world/build.js với trình xem thông qua trang /studio/virtual/render/stage.html.
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn, execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { performance } from 'node:perf_hooks';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../../..');
const STAGE_PATH = '/studio/virtual/render/stage.html';
const DEFAULT_SET = 'sets/STUDIO-01/set.json';
const LAUNCH_ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
const PNG_SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const MIME = {
  '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.html': 'text/html; charset=utf-8',
  '.png': 'image/png', '.css': 'text/css; charset=utf-8', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.wasm': 'application/wasm', '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json',
  '.hdr': 'application/octet-stream', '.ktx2': 'image/ktx2', '.svg': 'image/svg+xml',
};

const USAGE = `Cách dùng:
  node render.mjs shot <shot.json> --out <dir> [--width 960 --height 540 --quality high|low
       --start N --end N --step 1 --fps 24 --video name.mp4 --jobs 1 --resume]
  node render.mjs still <shot.json> --frames 0,120,240 --out <dir> [--width --height --quality --jobs --resume]`;

class UsageError extends Error { constructor(m) { super(m); this.code = 1; } }
class RenderError extends Error { constructor(m, frame, code = 2) { super(m); this.frame = frame; this.code = code; } }

const pad = (n) => String(n).padStart(6, '0');
const framePath = (out, f) => path.join(out, `frame_${pad(f)}.png`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const sha256 = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
const mb = (b) => (b ? +(b / 1048576).toFixed(1) : null);
const fmtDur = (s) => `${Math.floor(s / 60)}m${String(Math.floor(s % 60)).padStart(2, '0')}s`;

// ---------- Tham số CLI ----------
function parseArgs(argv) {
  const pos = [], opt = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { pos.push(a); continue; }
    const [k, v] = a.slice(2).split(/=(.*)/s);
    if (k === 'resume' || k === 'help') { opt[k] = true; continue; }
    const val = v ?? argv[++i];
    if (val === undefined) throw new UsageError(`Thiếu giá trị cho --${k}`);
    opt[k] = val;
  }
  return { pos, opt };
}
function int(v, name) {
  if (v === undefined || v === null) return undefined;
  const n = Number(v);
  if (!Number.isInteger(n)) throw new UsageError(`--${name} phải là số nguyên: ${v}`);
  return n;
}

// ---------- HTTP server tĩnh nội bộ (chỉ 127.0.0.1) ----------
function startServer() {
  const server = http.createServer(async (req, res) => {
    try {
      if (req.method !== 'GET' && req.method !== 'HEAD') { res.writeHead(405).end(); return; }
      const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
      if (p === '/favicon.ico') { res.writeHead(204).end(); return; }
      // Chặn '..' và byte NUL, đảm bảo không thoát repo root
      if (p.includes('\0') || p.split(/[\\/]/).includes('..')) { res.writeHead(403).end(); return; }
      let file = path.resolve(ROOT, '.' + p);
      if (file !== ROOT && !file.startsWith(ROOT + path.sep)) { res.writeHead(403).end(); return; }
      let st = await fsp.stat(file).catch(() => null);
      if (st?.isDirectory()) { file = path.join(file, 'index.html'); st = await fsp.stat(file).catch(() => null); }
      if (!st?.isFile()) { res.writeHead(404, { 'content-type': 'text/plain' }).end('404'); return; }
      res.writeHead(200, {
        'content-type': MIME[path.extname(file).toLowerCase()] ?? 'application/octet-stream',
        'content-length': st.size, 'cache-control': 'no-store',
      });
      if (req.method === 'HEAD') { res.end(); return; }
      fs.createReadStream(file).on('error', () => res.destroy()).pipe(res);
    } catch {
      if (!res.headersSent) res.writeHead(400);
      res.end();
    }
  });
  return new Promise((ok, fail) => {
    server.once('error', fail);
    server.listen(0, '127.0.0.1', () => ok(server));
  });
}

// ---------- Kiểm tra PNG hợp lệ (cho --resume) ----------
async function isValidPng(file) {
  let fh;
  try {
    fh = await fsp.open(file, 'r');
    const { size } = await fh.stat();
    if (size <= 1000) return false;
    const head = Buffer.alloc(8), tail = Buffer.alloc(12);
    await fh.read(head, 0, 8, 0);
    await fh.read(tail, 0, 12, size - 12);
    return head.equals(PNG_SIG) && tail.toString('latin1', 4, 8) === 'IEND';
  } catch { return false; } finally { await fh?.close().catch(() => {}); }
}

// ---------- Đo bộ nhớ: RSS node + browser (pid chính và cả cây tiến trình con) ----------
const mem = { nodePeak: 0, browserMainPeak: 0, browserTreePeak: 0, psOk: null };
const browserPids = new Set();
let psBusy = false;
function psTable() {
  return new Promise((ok) =>
    execFile('ps', ['-A', '-o', 'pid=,ppid=,rss='], { maxBuffer: 32 << 20 }, (e, out) => ok(e ? null : out)));
}
async function sampleMem() {
  mem.nodePeak = Math.max(mem.nodePeak, process.memoryUsage().rss);
  if (!browserPids.size || psBusy) return;
  psBusy = true;
  try {
    const out = await psTable();
    if (!out) { mem.psOk = false; return; }
    mem.psOk = true;
    const rss = new Map(), kids = new Map();
    for (const line of out.trim().split('\n')) {
      const [pid, ppid, r] = line.trim().split(/\s+/).map(Number);
      rss.set(pid, r * 1024);
      if (!kids.has(ppid)) kids.set(ppid, []);
      kids.get(ppid).push(pid);
    }
    let main = 0, tree = 0;
    for (const p of browserPids) {
      main += rss.get(p) ?? 0; // tương đương `ps -o rss= -p <pid>`
      const st = [p];
      while (st.length) { const q = st.pop(); tree += rss.get(q) ?? 0; st.push(...(kids.get(q) ?? [])); }
    }
    mem.browserMainPeak = Math.max(mem.browserMainPeak, main);
    mem.browserTreePeak = Math.max(mem.browserTreePeak, tree);
  } finally { psBusy = false; }
}

// ---------- Tiện ích ----------
function resolveSet(p, shotPath) {
  if (path.isAbsolute(p)) return p;
  const cands = [path.resolve(ROOT, p), path.resolve(ROOT, 'studio/virtual', p), path.resolve(path.dirname(shotPath), p)];
  return cands.find((c) => fs.existsSync(c)) ?? cands[0];
}
function readJsonSafe(files) {
  for (const f of files) { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch {} }
  return null;
}
async function writeAtomic(file, data) {
  await fsp.writeFile(file + '.tmp', data);
  await fsp.rename(file + '.tmp', file);
}
function splitChunks(arr, n) {
  const out = [];
  let i = 0;
  for (let k = 0; k < n; k++) {
    const len = Math.floor(arr.length / n) + (k < arr.length % n ? 1 : 0);
    out.push(arr.slice(i, i + len));
    i += len;
  }
  return out;
}
function run(cmd, args) {
  return new Promise((ok) => {
    let so = '', se = '';
    const p = spawn(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'] });
    p.stdout.on('data', (d) => (so += d));
    p.stderr.on('data', (d) => (se += d));
    p.on('error', (e) => ok({ code: -1, stdout: so, stderr: e.message }));
    p.on('close', (code) => ok({ code, stdout: so, stderr: se }));
  });
}

// ---------- Một job: một browser + một page, render dải khung liên tiếp ----------
async function runJob(j, frames, C) {
  if (!frames.length || C.abort) return;
  const t0 = performance.now();
  const errs = [];
  let cur = 'init';
  const pushErr = (s) => { const m = `[job ${j}] ${s} (khung ${cur})`; errs.push(m); console.error(m); };
  const checkErrs = (f) => { if (errs.length) throw new RenderError(errs.splice(0).join('\n'), f); };

  const browser = await chromium.launch({ headless: true, args: LAUNCH_ARGS });
  const pid = typeof browser.process === 'function' ? browser.process()?.pid : null; // Playwright mới không còn browser.process()
  if (pid) browserPids.add(pid);
  C.chromiumVersion ??= browser.version();
  try {
    const context = await browser.newContext({
      viewport: { width: C.width, height: C.height }, deviceScaleFactor: 1, serviceWorkers: 'block',
    });
    const page = await context.newPage();
    // Chặn mọi request không phải server nội bộ
    await page.route('**/*', (route) => {
      const u = route.request().url();
      if (u.startsWith(C.base + '/')) return route.continue();
      console.error(`[job ${j}] chặn request ngoài: ${u}`);
      return route.abort('blockedbyclient');
    });
    page.on('console', (m) => { if (m.type() === 'error') pushErr(`console.error: ${m.text()}`); });
    page.on('pageerror', (e) => pushErr(`pageerror: ${e.stack || e.message}`));
    page.on('crash', () => pushErr('page crash'));

    await page.goto(C.base + STAGE_PATH, { waitUntil: 'load' });
    // Chờ window.stage sẵn sàng (thoát sớm nếu trang lỗi)
    const deadline = Date.now() + 120e3;
    while (!(await page.evaluate(() => typeof window.stage?.init === 'function'))) {
      checkErrs('init');
      if (Date.now() > deadline) throw new RenderError('Hết thời gian chờ window.stage', 'init');
      await sleep(100);
    }
    const res = await page.evaluate(async ([cfg, shot]) => {
      window.__shot = shot; // stage.renderShotFrame(f) đọc shot từ đây (hoặc qua cfg.shot)
      const r = await window.stage.init({ ...cfg, shot });
      return { stats: r?.stats ?? null, png: typeof window.stage.canvasPNG === 'function' };
    }, [C.initCfg, C.shot]);
    checkErrs('init');
    C.stats ??= res.stats;
    C.startup[j] = +((performance.now() - t0) / 1000).toFixed(3);

    for (const f of frames) {
      if (C.abort) return; // job khác lỗi hoặc bị ngắt
      cur = f;
      const t = performance.now();
      let data;
      try {
        data = await page.evaluate(async ([f, png]) => {
          const s = window.stage;
          if (typeof s.renderShotFrame === 'function') await s.renderShotFrame(f);
          else await s.applyFrame(await s.evalShot(window.__shot, f));
          return png ? await s.canvasPNG() : null;
        }, [f, res.png]);
      } catch (e) { checkErrs(f); throw new RenderError(`Lỗi render: ${e.message}`, f); }
      checkErrs(f);
      const buf = data
        ? Buffer.from(data.slice(data.indexOf(',') + 1), 'base64')
        : await page.locator('canvas').first().screenshot({ type: 'png' });
      if (buf.length < 8 || !buf.subarray(0, 8).equals(PNG_SIG)) throw new RenderError('Ảnh trả về không phải PNG', f);
      await writeAtomic(framePath(C.out, f), buf);

      const dt = (performance.now() - t) / 1000;
      C.rendered++;
      C.frameTimeSum += dt;
      if (C.rendered % 10 === 0 || C.rendered === C.todoTotal) {
        const avg = C.frameTimeSum / C.rendered;
        const eta = ((C.todoTotal - C.rendered) * avg) / C.jobs;
        console.log(`[job ${j}] khung ${pad(f)} | ${avg.toFixed(2)} s/khung | ${C.rendered}/${C.todoTotal} | ETA ${fmtDur(eta)}`);
      }
    }
  } catch (e) {
    const err = e instanceof RenderError ? e : new RenderError(e.message, cur);
    err.job = j;
    C.abort = true;
    throw err;
  } finally {
    await sampleMem();
    await browser.close().catch(() => {});
    if (pid) browserPids.delete(pid);
  }
}

// ---------- Ghép video bằng ffmpeg + kiểm tra bằng ffprobe ----------
async function makeVideo(C) {
  const { out, fps, step, start, frames } = C;
  const dst = path.resolve(out, C.video);
  let input = path.join(out, 'frame_%06d.png'), startNum = start, seqDir = null;
  if (step > 1) {
    // image2 cần số liên tiếp → thư mục symlink đánh số lại 0..n-1
    seqDir = await fsp.mkdtemp(path.join(out, '.seq_'));
    await Promise.all(frames.map((f, i) => {
      const src = framePath(out, f), d = path.join(seqDir, `frame_${pad(i)}.png`);
      return fsp.symlink(src, d).catch(() => fsp.copyFile(src, d));
    }));
    input = path.join(seqDir, 'frame_%06d.png');
    startNum = 0;
  }
  const args = [
    '-y', '-nostdin', '-hide_banner', '-loglevel', 'error',
    '-framerate', `${fps}/${step}`, '-start_number', String(startNum), '-i', input,
    // Ma trận bt709 + kích thước chẵn cho yuv420p
    '-vf', 'scale=w=trunc(iw/2)*2:h=trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
    '-movflags', '+faststart',
    ...(step > 1 ? ['-r', String(fps)] : []),
    dst,
  ];
  const v = { path: dst, ffmpeg_args: args };
  const t = performance.now();
  const r = await run('ffmpeg', args);
  v.encode_s = +((performance.now() - t) / 1000).toFixed(2);
  if (seqDir) await fsp.rm(seqDir, { recursive: true, force: true });
  if (r.code !== 0) { v.error = r.stderr.trim() || `ffmpeg mã ${r.code}`; return v; }

  const p = await run('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-count_frames',
    '-show_entries', 'stream=nb_read_frames,r_frame_rate,width,height,pix_fmt', '-of', 'json', dst]);
  v.expected_frames = frames.length * step;
  try {
    const s = JSON.parse(p.stdout).streams[0];
    v.probe = s;
    v.frame_count = Number(s.nb_read_frames);
    v.frame_count_ok = v.frame_count === v.expected_frames;
  } catch { v.probe_error = p.stderr.trim() || 'ffprobe không đọc được'; }
  return v;
}

// ---------- Chương trình chính ----------
async function main() {
  const { pos, opt } = parseArgs(process.argv.slice(2));
  const [mode, shotArg] = pos;
  if (opt.help || !['shot', 'still'].includes(mode) || !shotArg) throw new UsageError(USAGE);
  if (!opt.out) throw new UsageError('Thiếu --out <dir>\n' + USAGE);

  const shotPath = path.resolve(shotArg);
  const shotRaw = await fsp.readFile(shotPath).catch(() => { throw new UsageError(`Không đọc được ${shotPath}`); });
  let shot;
  try { shot = JSON.parse(shotRaw); } catch (e) { throw new UsageError(`shot JSON lỗi: ${e.message}`); }

  const setFile = resolveSet(shot.set_path ?? DEFAULT_SET, shotPath);
  const setRel = path.relative(ROOT, setFile);
  if (setRel.startsWith('..') || path.isAbsolute(setRel)) throw new UsageError(`set nằm ngoài repo: ${setFile}`);
  const setRaw = await fsp.readFile(setFile).catch(() => { throw new UsageError(`Không đọc được set: ${setFile}`); });

  const R = shot.render ?? {};
  const width = int(opt.width, 'width') ?? R.width ?? 960;
  const height = int(opt.height, 'height') ?? R.height ?? 540;
  const quality = opt.quality ?? R.quality ?? 'high';
  if (!['high', 'low'].includes(quality)) throw new UsageError('--quality phải là high|low');
  const fps = Number(opt.fps ?? shot.fps ?? 24);
  if (!(fps > 0)) throw new UsageError('--fps không hợp lệ');
  const step = mode === 'shot' ? int(opt.step, 'step') ?? 1 : 1;
  if (step < 1) throw new UsageError('--step phải >= 1');

  let frames, start = null, end = null;
  if (mode === 'shot') {
    const fr = Array.isArray(shot.frames) ? shot.frames : null; // studio.shot/1: frames = [đầu, cuối)
    start = int(opt.start, 'start') ?? shot.start ?? shot.frame_start ?? fr?.[0] ?? 0;
    const dur = shot.duration_frames ?? shot.frames;
    end = int(opt.end, 'end') ?? shot.end ?? shot.frame_end ?? fr?.[1] ?? (Number.isInteger(dur) ? start + dur : undefined);
    if (!Number.isInteger(end)) throw new UsageError('Không xác định được --end (shot thiếu end/duration_frames)');
    frames = [];
    for (let f = start; f < end; f += step) frames.push(f);
  } else {
    if (!opt.frames) throw new UsageError('still cần --frames 0,120,240');
    frames = [...new Set(String(opt.frames).split(',').filter(Boolean).map((s) => int(s.trim(), 'frames')))].sort((a, b) => a - b);
    if (opt.video) console.error('Bỏ qua --video ở chế độ still');
  }
  if (!frames.length) throw new UsageError('Dải khung rỗng');
  if (frames[0] < 0 || frames.at(-1) > 999999) throw new UsageError('Chỉ số khung phải trong [0, 999999]');

  const out = path.resolve(opt.out);
  await fsp.mkdir(out, { recursive: true });
  // Dọn file tạm sót lại từ lần chạy bị ngắt
  for (const n of await fsp.readdir(out)) if (/^frame_\d{6}\.png\.tmp$/.test(n)) await fsp.rm(path.join(out, n), { force: true });

  const C = {
    mode, shot, out, width, height, quality, fps, step, start, end, frames,
    video: mode === 'shot' ? opt.video ?? null : null, resume: !!opt.resume,
    initCfg: { setPath: '/' + setRel.split(path.sep).join('/'), quality, width, height, lighting: opt.lighting ?? shot.lighting ?? null },
    startup: [], rendered: 0, skipped: 0, frameTimeSum: 0, abort: false, interrupted: false,
    stats: null, chromiumVersion: null,
  };
  process.on('SIGINT', () => {
    if (C.abort) process.exit(130);
    C.abort = C.interrupted = true;
    console.error('Đang dừng (Ctrl+C lần nữa để thoát ngay)...');
  });

  // Quét --resume trước, rồi chia các khung cần render thành N phần liên tiếp
  const todo = [];
  for (const f of frames) {
    if (C.resume && (await isValidPng(framePath(out, f)))) C.skipped++;
    else todo.push(f);
  }
  C.todoTotal = todo.length;
  C.jobs = Math.max(1, Math.min(int(opt.jobs, 'jobs') ?? 1, todo.length || 1));
  console.log(`${mode} ${shot.id ?? path.basename(shotPath)}: ${frames.length} khung, render ${todo.length}, bỏ qua ${C.skipped}, jobs ${C.jobs}`);

  const startedAt = new Date().toISOString();
  const tAll = performance.now();
  const server = await startServer();
  C.base = `http://127.0.0.1:${server.address().port}`;
  const timer = setInterval(sampleMem, 1000);
  timer.unref();

  let fail = null;
  try {
    const results = await Promise.allSettled(splitChunks(todo, C.jobs).map((ch, j) => runJob(j, ch, C)));
    fail = results.find((r) => r.status === 'rejected')?.reason ?? null;
  } finally {
    clearInterval(timer);
    server.closeAllConnections?.();
    server.close();
  }
  await sampleMem();
  const renderWall = (performance.now() - tAll) / 1000;

  let code = 0, status = 'ok', video = null;
  if (fail) {
    status = 'failed';
    code = fail.code ?? 2;
    console.error(`LỖI (job ${fail.job ?? '?'}, khung ${fail.frame ?? '?'}): ${fail.message}`);
  } else if (C.interrupted) {
    status = 'interrupted';
    code = 130;
  } else if (C.video) {
    const missing = [];
    for (const f of frames) if (!(await isValidPng(framePath(out, f)))) missing.push(f);
    if (missing.length) {
      video = { error: `thiếu ${missing.length} khung, ví dụ ${missing.slice(0, 5).join(',')}` };
    } else {
      console.log(`ffmpeg -> ${C.video}`);
      video = await makeVideo(C);
    }
    if (video.error) { console.error(`Video lỗi: ${video.error}`); code = 3; status = 'video_failed'; }
    else console.log(`Video ${video.path}: ${video.frame_count ?? '?'} khung (kỳ vọng ${video.expected_frames})`);
  }

  const threePkg = readJsonSafe([
    path.join(ROOT, 'node_modules/three/package.json'),
    path.join(ROOT, 'studio/virtual/node_modules/three/package.json'),
  ]);
  let playwrightVersion = null;
  try { playwrightVersion = require('playwright/package.json').version; } catch {}

  const log = {
    shot_id: shot.id ?? shot.shot_id ?? path.basename(shotPath, '.json'),
    mode, status,
    error: fail ? { job: fail.job ?? null, frame: fail.frame ?? null, message: fail.message } : null,
    shot_path: path.relative(ROOT, shotPath), shot_sha256: sha256(shotRaw),
    set_path: setRel, set_sha256: sha256(setRaw),
    params: {
      width, height, quality, fps, step, start, end,
      frames: mode === 'still' ? frames : undefined,
      jobs: C.jobs, resume: C.resume, video: C.video, lighting: C.initCfg.lighting,
    },
    timing: {
      startup_s: C.startup.filter((x) => x != null),
      startup_max_s: C.startup.length ? Math.max(...C.startup.filter((x) => x != null)) : null,
      avg_frame_s: C.rendered ? +(C.frameTimeSum / C.rendered).toFixed(3) : null,
      wall_per_frame_s: C.rendered ? +(renderWall / C.rendered).toFixed(3) : null,
      total_s: +((performance.now() - tAll) / 1000).toFixed(2),
      render_wall_s: +renderWall.toFixed(2),
    },
    memory: {
      node_rss_peak_mb: mb(mem.nodePeak),
      browser_main_rss_peak_mb: mb(mem.browserMainPeak),
      browser_tree_rss_peak_mb: mb(mem.browserTreePeak),
      ps_available: mem.psOk,
    },
    frames: { requested: frames.length, rendered: C.rendered, skipped: C.skipped },
    stats: C.stats,
    versions: {
      three: threePkg?.version ?? null, chromium: C.chromiumVersion, playwright: playwrightVersion,
      node: process.version, platform: `${process.platform}-${process.arch}`,
    },
    video,
    started_at: startedAt, finished_at: new Date().toISOString(),
  };
  await writeAtomic(path.join(out, 'render_log.json'), JSON.stringify(log, null, 2) + '\n');
  console.log(`Xong (${status}): render ${C.rendered}, bỏ qua ${C.skipped}, ${log.timing.total_s}s -> ${path.join(out, 'render_log.json')}`);
  return code;
}

main().then(
  // Thoát dứt khoát: không để trình duyệt/kết nối sót giữ tiến trình treo.
  (code) => { process.exit(code ?? 0); },
  (e) => { console.error(e instanceof UsageError ? e.message : e.stack || e.message); process.exit(e.code ?? 1); },
);
