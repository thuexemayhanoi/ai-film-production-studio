#!/usr/bin/env python3
"""Điều phối dựng NGUYÊN MỘT PHIM trong phim trường 3D số (Three.js CPU).

Dùng lại các công cụ có sẵn: director/performance.py, render/render.mjs,
post/export_cues.mjs, post/sound.py, post/assemble.py, post/film_qa.py.

Cách dùng (mọi đường dẫn trong film.json tương đối với gốc repo):

  film.py voice    films/BAIDAU_A60/film.json          # TTS theo voice bible (có cache) + khẩu hình
  film.py plan     films/BAIDAU_A60/film.json          # kiểm film.json, sinh gen/*.json
  film.py cues     films/BAIDAU_A60/film.json          # xuất cue bước chân / cửa cho âm thanh
  film.py render   films/BAIDAU_A60/film.json [--quality preview|final] [--shot ID ...]
                   [--coverage] [--resume] [--jobs 3]
  film.py assemble films/BAIDAU_A60/film.json [--quality ...]
  film.py qa       films/BAIDAU_A60/film.json [--quality ...]
  film.py contact  films/BAIDAU_A60/film.json [--quality ...]
  film.py all      films/BAIDAU_A60/film.json [--quality ...] [--jobs 3] [--coverage]
  film.py split3   films/BAIDAU_A60/film.json --shots ID1 ID2 ID3 [--quality preview] [--at f1,f2]

Sản phẩm:
  <run_dir>/gen/       performance.json, performance.compiled.json, lipsync.json, shots/<id>.json,
                       cues.json, sound.json, edl.json, plan_report.txt
  <run_dir>/audio/     <line_id>.wav, manifest.json, lip_<line_id>.json
  <run_dir>/render_<q>/hd_<shot>_<a>/frame_%06d.png, manifest.json, cache_report.json, versions/
  <run_dir>/out_<q>/   <edit_id>.mp4, subtitles.srt, qa.json, contact.jpg

Biến môi trường: VD_VTTS (mặc định /opt/vieneu-tts/bin/vtts), VD_FONT (font cho drawtext).
Mã thoát: 0 ok, 1 QA không đạt, 2 lỗi dữ liệu, 3 lỗi công cụ ngoài, 130 Ctrl-C.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIRTUAL = ROOT / 'studio' / 'virtual'
POST = VIRTUAL / 'post'
RENDER_MJS = VIRTUAL / 'render' / 'render.mjs'
EXPORT_CUES = POST / 'export_cues.mjs'
SOUND_PY = POST / 'sound.py'
ASSEMBLE_PY = POST / 'assemble.py'
QA_PY = POST / 'film_qa.py'
ENGINE_GLOBS = ['studio/virtual/actors/*.js', 'studio/virtual/world/*.js', 'studio/virtual/camera/*.js',
                'studio/virtual/render/stage.html', 'studio/virtual/render/render.mjs']
QUALITY = {'preview': 'low', 'final': 'high'}
DEFAULT_VTTS = '/opt/vieneu-tts/bin/vtts'
EST_S_PER_CHAR = 0.09
SUB_TAIL_FRAMES = 6
LINE_OPTIONAL_SOUND_KEYS = ('gain_db', 'pan', 'lowpass_hz', 'wet')
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')
REQUIRED = {
    'schema': str, 'film_id': str, 'run_dir': str, 'set_path': str, 'set_version': str,
    'fps': (int, float), 'frames': list, 'lighting': str, 'performance': str, 'cast_dir': str,
    'actors': list, 'lines': list, 'shots': list, 'format': dict,
}
FONT_CANDIDATES = ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/TTF/DejaVuSans.ttf',
                   '/usr/share/fonts/dejavu/DejaVuSans.ttf', '/System/Library/Fonts/Supplemental/Arial.ttf']


class DataError(Exception):
    """Lỗi dữ liệu đầu vào (mã thoát 2)."""


class ToolError(Exception):
    """Lỗi công cụ ngoài (mã thoát 3)."""


# ---------------------------------------------------------------- tiện ích chung

def rel(p) -> str:
    p = Path(p).resolve()
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def fmt_num(x) -> str:
    x = float(x)
    return str(int(x)) if x.is_integer() else f'{x:g}'


def now_iso() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def read_json(p, what: str):
    p = Path(p)
    if not p.is_file():
        raise DataError(f'Không thấy {what}: {rel(p)}')
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        raise DataError(f'{what} không phải JSON hợp lệ ({rel(p)}:{e.lineno}:{e.colno}): {e.msg}')


def write_json(p, obj) -> Path:
    """Ghi JSON nguyên tử (tmp rồi os.replace)."""
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.replace(tmp, p)
    return p


def run(cmd, *, timeout=None, capture=False, check=True):
    cmd = [str(c) for c in cmd]
    print('$ ' + shlex.join(cmd), flush=True)
    try:
        return subprocess.run(cmd, cwd=ROOT, timeout=timeout, check=check, text=True, capture_output=capture)
    except FileNotFoundError:
        raise ToolError(f'Không tìm thấy chương trình "{cmd[0]}" — cài đặt hoặc kiểm tra PATH.')
    except subprocess.TimeoutExpired:
        raise ToolError(f'Quá thời gian {timeout} s: {shlex.join(cmd)[:300]}')
    except subprocess.CalledProcessError as e:
        tail = (e.stderr or '')[-1500:] if capture else '(xem đầu ra phía trên)'
        raise ToolError(f'Lệnh lỗi (mã {e.returncode}): {shlex.join(cmd)[:300]}\n{tail}'.rstrip())


def resolve_input(path: str) -> Path:
    p = Path(path)
    if p.exists():
        return p.resolve()
    if not p.is_absolute() and (ROOT / p).exists():
        return (ROOT / p).resolve()
    raise DataError(f'Không thấy film.json: {path}')


def font_opt() -> str:
    for c in [os.environ.get('VD_FONT'), *FONT_CANDIDATES]:
        if c and Path(c).is_file():
            return "fontfile='" + c.replace("'", '') + "':"
    return ''


def dt_escape(text: str) -> str:
    return text.replace('\\', '\\\\').replace("'", '’').replace('%', '\\%').replace(':', '\\:')


def drawtext(text: str, size: int = 22, raw: bool = False) -> str:
    t = text if raw else dt_escape(text)
    return (f"drawtext={font_opt()}text='{t}':fontsize={size}:fontcolor=white:"
            f"box=1:boxcolor=black@0.6:boxborderw=6:x=10:y=10")


def missing_frames(d: Path, a: int, b: int) -> list[int]:
    out = []
    for f in range(a, b):
        p = d / f'frame_{f:06d}.png'
        if not (p.is_file() and p.stat().st_size > 0):
            out.append(f)
    return out


def wav_params(p: Path):
    try:
        with wave.open(str(p)) as w:
            return w.getframerate(), w.getnchannels(), w.getsampwidth()
    except (wave.Error, EOFError):
        return None


def wav_duration(p: Path) -> float:
    try:
        with wave.open(str(p)) as w:
            return w.getnframes() / w.getframerate()
    except (wave.Error, EOFError) as e:
        raise ToolError(f'Không đọc được WAV {rel(p)}: {e}')


def count_frames(mp4: Path) -> int:
    r = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
             'stream=nb_read_frames', '-of', 'csv=p=0', mp4], capture=True)
    try:
        return int(r.stdout.strip().split(',')[0])
    except ValueError:
        raise ToolError(f'ffprobe không đếm được khung của {rel(mp4)}: {r.stdout!r}')


# ---------------------------------------------------------------- kiểm film.json

def _pair(x) -> bool:
    return isinstance(x, list) and len(x) == 2 and all(isinstance(v, int) for v in x) and x[0] < x[1]


def _vec3(x) -> bool:
    return isinstance(x, list) and len(x) == 3 and all(isinstance(v, (int, float)) for v in x)


def validate_camera(where, s, a, b, E, W):
    cam = s.get('camera')
    if not isinstance(cam, dict) or not cam.get('name'):
        E.append(f'{where}: thiếu "camera" hoặc "camera.name"')
        return
    keys = cam.get('keys')
    if not isinstance(keys, list) or not keys:
        E.append(f'{where}: camera cần ≥ 1 key')
        return
    for j, k in enumerate(keys):
        if not isinstance(k, dict) or not isinstance(k.get('f'), (int, float)) \
                or not _vec3(k.get('pos')) or not _vec3(k.get('look')):
            E.append(f'{where}: camera.keys[{j}] cần "f", "pos" [x,y,z], "look" [x,y,z]')
        elif not a <= k['f'] <= b:
            W.append(f'{where}: key camera f={k["f"]} nằm ngoài cảnh [{a}, {b}]')


def validate_shots(d, f0, f1, E, W):
    seen, expect = set(), f0
    if not d['shots']:
        E.append('"shots" rỗng — cần ít nhất một cảnh')
    for kind, lst in (('shots', d['shots']), ('coverage', d.get('coverage', []))):
        for i, s in enumerate(lst):
            where = f'{kind}[{i}]'
            sid = s.get('id') if isinstance(s, dict) else None
            if not isinstance(sid, str) or not ID_RE.match(sid):
                E.append(f'{where}: "id" thiếu hoặc không hợp lệ (chỉ chữ, số, _ . -)')
                continue
            where = f'{kind}[{i}] "{sid}"'
            if sid in seen:
                E.append(f'{where}: id trùng — mỗi cảnh/coverage cần id duy nhất')
            seen.add(sid)
            if not _pair(s.get('frames')):
                E.append(f'{where}: "frames" phải là [đầu, cuối) số nguyên, đầu < cuối')
                continue
            a, b = s['frames']
            if kind == 'shots':
                if a != expect:
                    E.append(f'{where}: bắt đầu ở {a} nhưng cần {expect} (cảnh phải liền nhau, không hở/chồng)')
                expect = b
            elif a < f0 or b > f1:
                E.append(f'{where}: frames [{a}, {b}) nằm ngoài phim [{f0}, {f1})')
            validate_camera(where, s, a, b, E, W)
    if d['shots'] and expect != f1:
        E.append(f'các cảnh kết thúc ở khung {expect}, cần {f1} (= frames[1] của phim)')


def validate_lines(d, f0, f1, E, W):
    ids = set()
    for i, ln in enumerate(d['lines']):
        where = f'lines[{i}]'
        if not isinstance(ln, dict):
            E.append(f'{where}: phải là object')
            continue
        lid = ln.get('id')
        if not isinstance(lid, str) or not ID_RE.match(lid):
            E.append(f'{where}: "id" thiếu hoặc không hợp lệ (dùng làm tên file)')
            continue
        where = f'lines[{i}] "{lid}"'
        if lid in ids:
            E.append(f'{where}: id trùng')
        ids.add(lid)
        if not isinstance(ln.get('speaker'), str) or not ln['speaker']:
            E.append(f'{where}: thiếu "speaker" (khóa trong voice_bible.characters)')
        if not isinstance(ln.get('text'), str) or not ln['text'].strip():
            E.append(f'{where}: "text" rỗng')
        fr = ln.get('frame')
        if not isinstance(fr, int) or not f0 <= fr < f1:
            E.append(f'{where}: "frame" phải là số nguyên trong [{f0}, {f1})')
        actor = ln.get('actor')
        if actor is not None and actor not in d['actors']:
            E.append(f'{where}: actor "{actor}" không có trong "actors" {d["actors"]} (dùng null cho giọng ngoài hình)')
        sp = ln.get('speed')
        if sp is not None and (not isinstance(sp, (int, float)) or sp <= 0):
            E.append(f'{where}: "speed" phải là số > 0')


def validate_misc(d, f0, f1, E, W):
    for k in ('width', 'height', 'lufs', 'true_peak'):
        if not isinstance(d['format'].get(k), (int, float)):
            E.append(f'format.{k} thiếu hoặc không phải số')
    pv = d.get('preview', {})
    if not isinstance(pv, dict) or any(not isinstance(pv.get(k, 1), int) for k in ('width', 'height')):
        E.append('"preview" phải là {"width": int, "height": int}')
    if not isinstance(d.get('coverage', []), list):
        E.append('"coverage" phải là danh sách')
    snd = d.get('sound', {})
    if not isinstance(snd, dict):
        E.append('"sound" phải là object')
        return
    for j, x in enumerate(snd.get('sfx', [])):
        if not isinstance(x, dict) or not isinstance(x.get('type'), str) or not isinstance(x.get('frame'), int):
            E.append(f'sound.sfx[{j}]: cần "type" và "frame" (khung phim)')
        elif not f0 <= x['frame'] < f1:
            W.append(f'sound.sfx[{j}]: frame {x["frame"]} nằm ngoài phim [{f0}, {f1})')


def validate_film(d) -> tuple[list[str], list[str]]:
    E, W = [], []
    if not isinstance(d, dict):
        return ['film.json phải là object JSON'], W
    for k, t in REQUIRED.items():
        if k not in d:
            E.append(f'thiếu khóa bắt buộc "{k}"')
        elif not isinstance(d[k], t):
            E.append(f'"{k}" sai kiểu')
    if E:
        return E, W
    if d['schema'] != 'studio.film/1':
        E.append(f'schema "{d["schema"]}" không hỗ trợ — cần "studio.film/1"')
    if not _pair(d['frames']):
        return E + ['"frames" phải là [đầu, cuối) số nguyên, đầu < cuối'], W
    if d['fps'] <= 0:
        E.append('"fps" phải > 0')
    f0, f1 = d['frames']
    validate_shots(d, f0, f1, E, W)
    validate_lines(d, f0, f1, E, W)
    validate_misc(d, f0, f1, E, W)
    return E, W


# ---------------------------------------------------------------- mô hình phim

class Film:
    def __init__(self, path: str):
        self.path = resolve_input(path)
        self.d = read_json(self.path, 'film.json')
        errors, self.warnings = validate_film(self.d)
        if errors:
            raise DataError(f'{rel(self.path)} không hợp lệ:\n  - ' + '\n  - '.join(errors))
        self.id = self.d['film_id']
        self.fps = self.d['fps']
        self.f0, self.f1 = self.d['frames']
        self.run_dir = ROOT / self.d['run_dir']
        self.gen = self.run_dir / 'gen'
        self.audio = self.run_dir / 'audio'

    def p(self, key: str) -> Path:
        if not self.d.get(key):
            raise DataError(f'film.json thiếu "{key}"')
        return ROOT / self.d[key].lstrip('/')

    @property
    def shots(self):
        return self.d['shots']

    @property
    def coverage(self):
        return self.d.get('coverage', [])

    @property
    def lines(self):
        return self.d['lines']

    @property
    def all_shots(self):
        return self.shots + self.coverage

    @property
    def edit_id(self):
        return f'{self.id}_V1'

    def find_shots(self, ids):
        pool = {s['id']: s for s in self.all_shots}
        unknown = [i for i in ids if i not in pool]
        if unknown:
            raise DataError(f'Không có cảnh {unknown} — các id hợp lệ: {sorted(pool)}')
        return [pool[i] for i in ids]

    def size(self, q: str) -> tuple[int, int]:
        src = self.d['format'] if q == 'final' else self.d.get('preview', {})
        dw, dh = (self.d['format']['width'], self.d['format']['height']) if q == 'final' else (960, 540)
        return int(src.get('width', dw)), int(src.get('height', dh))

    def shot_json(self, sid: str) -> Path:
        return self.gen / 'shots' / f'{sid}.json'

    def render_dir(self, q: str) -> Path:
        return self.run_dir / f'render_{q}'

    def frames_dir(self, q: str, s) -> Path:
        return self.render_dir(q) / f'hd_{s["id"]}_{s["frames"][0]}'

    def out_dir(self, q: str) -> Path:
        return self.run_dir / f'out_{q}'

    def audio_manifest(self) -> dict:
        p = self.audio / 'manifest.json'
        return read_json(p, 'manifest âm thanh') if p.exists() else {}


# ---------------------------------------------------------------- sinh dữ liệu gen

def import_performance():
    d = VIRTUAL / 'director'
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    try:
        import performance
    except ImportError as e:
        raise ToolError(f'Không import được {rel(d / "performance.py")}: {e}')
    return performance


def check_set(film: Film, P):
    sp = film.p('set_path')
    data = read_json(sp, 'file phim trường (set)')
    have, want = data.get('set_version'), film.d['set_version']
    if have != want:
        raise DataError(f'set_version lệch: film.json yêu cầu "{want}" nhưng {rel(sp)} là "{have}" — '
                        f'cập nhật "set_version" trong film.json hoặc dùng đúng phiên bản phim trường.')
    try:
        return P.load_set(str(sp))
    except P.PerformanceError as e:
        raise DataError(f'Không nạp được phim trường {rel(sp)}: {e}')


def line_durations(film: Film, W: list) -> dict[str, float]:
    man, durs, missing = film.audio_manifest(), {}, []
    for ln in film.lines:
        e = man.get(ln['id'])
        if e and e.get('dur_s') and (film.audio / f'{ln["id"]}.wav').is_file():
            durs[ln['id']] = float(e['dur_s'])
        else:
            durs[ln['id']] = len(ln['text']) * EST_S_PER_CHAR
            missing.append(ln['id'])
    if missing:
        W.append(f'thiếu audio cho {len(missing)} thoại ({", ".join(missing)}) — chạy voice trước; '
                 f'thời lượng đang ước tính {EST_S_PER_CHAR} s/ký tự')
    return durs


def dur_frames(film: Film, dur_s: float) -> int:
    return math.ceil(dur_s * film.fps)


def build_performance(film: Film, durs: dict) -> tuple[dict, int]:
    perf = copy.deepcopy(read_json(film.p('performance'), 'performance gốc'))
    events = perf.get('events') if isinstance(perf, dict) else None
    if not isinstance(events, list):
        raise DataError(f'performance gốc {film.d["performance"]} thiếu danh sách "events"')
    kept = [e for e in events if not (isinstance(e, dict) and e.get('action') == 'say')]
    for ln in film.lines:
        if ln.get('actor'):
            a = ln['frame']
            kept.append({'frames': [a, a + dur_frames(film, durs[ln['id']])], 'actor': ln['actor'],
                         'action': 'say', 'line_id': ln['id'], 'text': unicodedata.normalize('NFC', ln['text'])})
    perf['events'] = kept
    return perf, len(events) - (len(kept) - sum(1 for ln in film.lines if ln.get('actor')))


def make_shot(film: Film, s: dict, frames=None) -> dict:
    fr = list(frames or s['frames'])
    shot = {
        'schema': 'studio.shot/1',
        'set_path': film.d['set_path'],
        'fps': film.fps,
        'frames': fr,
        'lighting': s.get('lighting', film.d['lighting']),
        'performance': '/' + rel(film.gen / 'performance.compiled.json'),
        'perf_frame0': fr[0],
        'actors': film.d['actors'],
        'cast_dir': '/' + film.d['cast_dir'].lstrip('/'),
    }
    lip = film.gen / 'lipsync.json'
    if lip.is_file():
        shot['lipsync'] = '/' + rel(lip)
    shot['shot_id'] = s['id']
    shot['camera'] = s['camera']
    if 'fill_light' in s:
        shot['fill_light'] = s['fill_light']
    for k in ('exposure_scale', 'practical_scale', 'lighting_keys'):  # lighting_keys: [{f, preset}] đổi ánh sáng giữa cảnh
        if k in s:
            shot[k] = s[k]
    return shot


def make_edl(film: Film, durs: dict) -> dict:
    fmt = {'width': 1920, 'height': 1080, 'fps': film.fps, 'pix_fmt': 'yuv420p', 'color': 'bt709',
           'audio_rate': 48000, 'lufs': -14.0, 'true_peak': -1.5}
    fmt.update(film.d['format'])
    fmt['fps'] = film.fps
    segments = [{'cam': s['id'], 'shot': rel(film.shot_json(s['id'])), 'frames': list(s['frames']),
                 'why': s.get('why', '')} for s in film.shots]
    subs = []
    for ln in sorted(film.lines, key=lambda x: x['frame']):
        if ln.get('subtitle'):
            end = ln['frame'] + dur_frames(film, durs[ln['id']]) + SUB_TAIL_FRAMES
            subs.append({'start_f': ln['frame'], 'end_f': min(end, film.f1), 'line_id': ln['id'],
                         'text': unicodedata.normalize('NFC', ln['text'])})
    return {'schema': 'studio.edl/1', 'edit_id': film.edit_id, 'film_id': film.id, 'fps': film.fps,
            'frames': [film.f0, film.f1], 'format': fmt, 'segments': segments, 'subtitles': subs,
            'labels': [{'text': unicodedata.normalize('NFC', str(l['text'])), 'start_f': int(l.get('start_f', film.f0)),
                        'end_f': int(l.get('end_f', film.f0 + 4 * film.fps)), 'pos': l.get('pos', 'bottom')}
                       for l in film.d.get('labels', [])],
            'sound': rel(film.gen / 'sound.json')}


def make_sound(film: Film) -> dict:
    out = {'id': film.edit_id, 'fps': film.fps, 'duration_s': round((film.f1 - film.f0) / film.fps, 6)}
    if (film.gen / 'cues.json').is_file():
        out['cues'] = 'cues.json'
    out['cue_frame_offset'] = film.f0
    for k, v in (film.d.get('sound') or {}).items():
        if k == 'sfx':
            out['sfx'] = [{**{kk: vv for kk, vv in x.items() if kk != 'frame'},
                           't': round((x['frame'] - film.f0) / film.fps, 4)} for x in v]
        else:
            out[k] = v
    dialogue = []
    for ln in film.lines:
        wav = os.path.relpath(film.audio / f'{ln["id"]}.wav', film.gen)
        dl = {'line_id': ln['id'], 'actor': ln.get('actor'), 'wav': Path(wav).as_posix(),
              'start_s': round((ln['frame'] - film.f0) / film.fps, 4), 'space': ln.get('space')}
        dl.update({k: ln[k] for k in LINE_OPTIONAL_SOUND_KEYS if k in ln})
        dialogue.append(dl)
    out['dialogue'] = dialogue
    return out


def clean_stale_shots(film: Film):
    keep = {s['id'] for s in film.all_shots} | {'_probe'}
    for p in (film.gen / 'shots').glob('*.json'):
        if p.stem not in keep:
            print(f'  xóa shot cũ không còn trong film.json: {rel(p)}')
            p.unlink()


# ---------------------------------------------------------------- lệnh: plan

def cmd_plan(film: Film, args):
    P = import_performance()
    W = list(film.warnings)
    set_data = check_set(film, P)
    if not film.p('cast_dir').is_dir():
        W.append(f'không thấy thư mục cast {film.d["cast_dir"]}')
    durs = line_durations(film, W)
    perf, removed = build_performance(film, durs)
    write_json(film.gen / 'performance.json', perf)
    rep = P.validate(perf, set_data)
    if not rep.ok:
        print(P.format_report(rep, perf))
        raise DataError('Lần diễn không hợp lệ — sửa performance gốc hoặc khung thoại rồi chạy lại plan.')
    W += [f'performance: {w}' for w in rep.warnings]
    try:
        compiled = P.compile_performance(perf, set_data, strict=True)
    except P.PerformanceError as e:
        raise DataError(f'Biên dịch lần diễn thất bại: {e}')
    write_json(film.gen / 'performance.compiled.json', compiled)
    for s in film.all_shots:
        write_json(film.shot_json(s['id']), make_shot(film, s))
    clean_stale_shots(film)
    write_json(film.gen / 'edl.json', make_edl(film, durs))
    write_json(film.gen / 'sound.json', make_sound(film))
    print_plan_summary(film, W, removed)


def print_plan_summary(film: Film, W: list, removed_say: int):
    n = film.f1 - film.f0
    lip = sum(1 for ln in film.lines if ln.get('actor'))
    sub = sum(1 for ln in film.lines if ln.get('subtitle'))
    rows = [f'Phim {film.id} — "{film.d.get("title", "")}"',
            f'  cảnh: {len(film.shots)} (+{len(film.coverage)} coverage)',
            f'  thời lượng: {n / film.fps:.2f} s ({n} khung @ {fmt_num(film.fps)} fps)',
            f'  thoại: {len(film.lines)} ({lip} khớp khẩu hình, {sub} có phụ đề); bỏ {removed_say} sự kiện say cũ',
            f'  cảnh báo ({len(W)}):'] + [f'    - {w}' for w in W] + [f'  đã ghi: {rel(film.gen)}/']
    text = '\n'.join(rows)
    print(text)
    (film.gen / 'plan_report.txt').write_text(f'{now_iso()}\n{text}\n', encoding='utf-8')


# ---------------------------------------------------------------- lệnh: voice

def load_bible(film: Film) -> dict:
    B = read_json(film.p('voice_bible'), 'voice bible')
    if B.get('schema') != 'vd-voice-bible-v1':
        raise DataError(f'voice bible schema "{B.get("schema")}" — cần "vd-voice-bible-v1"')
    chars = B.get('characters')
    if not isinstance(chars, dict) or not chars:
        raise DataError('voice bible thiếu "characters"')
    unknown = sorted({ln['speaker'] for ln in film.lines} - set(chars))
    if unknown:
        raise DataError(f'speaker {unknown} không có trong voice bible — các giọng có: {sorted(chars)}')
    return B


def voice_params(B: dict, ln: dict) -> dict:
    c = B['characters'][ln['speaker']]
    if not c.get('voice') or c.get('seed') is None:
        raise DataError(f'voice bible: "{ln["speaker"]}" thiếu "voice" hoặc "seed"')
    speed = ln['speed'] if ln.get('speed') is not None else c.get('speed', 1.0)
    text = unicodedata.normalize('NFC', ln['text'])
    rev = str(c.get('model_rev') or B.get('model_rev', ''))
    key = hashlib.sha256(f'{text}|{c["voice"]}|{c["seed"]}|{fmt_num(speed)}|{rev}'.encode()).hexdigest()
    return {'text': text, 'voice': c['voice'], 'seed': c['seed'], 'speed': fmt_num(speed), 'key': key}


def to_wav48(src: Path, dst: Path):
    if wav_params(src) == (48000, 1, 2):
        os.replace(src, dst)
        return
    part = dst.with_name(dst.stem + '.part.wav')
    run(['ffmpeg', '-y', '-hide_banner', '-nostdin', '-v', 'error', '-i', src, '-ac', '1', '-ar', '48000',
         '-c:a', 'pcm_s16le', part], capture=True)
    os.replace(part, dst)
    src.unlink(missing_ok=True)


def synth_line(film: Film, ln: dict, vp: dict, vtts: str) -> Path:
    wav = film.audio / f'{ln["id"]}.wav'
    tmp = film.audio / f'.tmp_{ln["id"]}.wav'
    try:
        run([vtts, 'say', vp['text'], '-o', tmp, '--voice', vp['voice'], '--seed', vp['seed'],
             '--speed', vp['speed']], timeout=300)
        if not tmp.is_file() or tmp.stat().st_size <= 44:
            raise ToolError(f'VTTS không tạo audio cho {ln["id"]} ({rel(tmp)})')
        to_wav48(tmp, wav)
    finally:
        tmp.unlink(missing_ok=True)
    return wav


def make_lipsync(film: Film):
    lips = []
    for ln in film.lines:
        if not ln.get('actor'):
            continue
        wav = film.audio / f'{ln["id"]}.wav'
        if not wav.is_file():
            raise DataError(f'Thiếu {rel(wav)} — chạy voice lại.')
        out = film.audio / f'lip_{ln["id"]}.json'
        run([sys.executable, SOUND_PY, 'lipsync', '--wav', wav, '--start-s', f'{ln["frame"] / film.fps:.4f}',
             '--actor', ln['actor'], '--fps', fmt_num(film.fps), '-o', out], timeout=600)
        lips.append(out)
    dst = film.gen / 'lipsync.json'
    dst.parent.mkdir(parents=True, exist_ok=True)
    if lips:
        run([sys.executable, SOUND_PY, 'lipsync-merge', '-o', dst, *lips], timeout=600)
    else:
        write_json(dst, {'schema': 'studio.lipsync/1', 'fps': film.fps})
    print(f'khẩu hình: {len(lips)} thoại → {rel(dst)}')


def cmd_voice(film: Film, args):
    B = load_bible(film)
    vtts = os.environ.get('VD_VTTS', DEFAULT_VTTS)
    film.audio.mkdir(parents=True, exist_ok=True)
    man_p = film.audio / 'manifest.json'
    man = film.audio_manifest()
    reused = made = 0
    for ln in film.lines:
        vp = voice_params(B, ln)
        wav = film.audio / f'{ln["id"]}.wav'
        e = man.get(ln['id'])
        if e and e.get('key') == vp['key'] and wav.is_file() and wav.stat().st_size > 44:
            print(f'[{ln["id"]}] tái dùng {rel(wav)}')
            reused += 1
            continue
        print(f'[{ln["id"]}] {ln["speaker"]}: {vp["text"]}')
        synth_line(film, ln, vp, vtts)
        man[ln['id']] = {'key': vp['key'], 'wav': rel(wav), 'dur_s': round(wav_duration(wav), 4),
                         'voice': vp['voice'], 'seed': vp['seed'], 'speaker': ln['speaker'], 'text': vp['text']}
        write_json(man_p, man)
        made += 1
    write_json(man_p, man)
    print(f'giọng: {made} mới, {reused} tái dùng → {rel(man_p)}')
    make_lipsync(film)


# ---------------------------------------------------------------- lệnh: cues

def cmd_cues(film: Film, args):
    if not (film.gen / 'performance.compiled.json').is_file():
        raise DataError('Chưa có gen/performance.compiled.json — chạy plan trước.')
    probe = make_shot(film, film.shots[0], frames=[film.f0, film.f1])
    probe['shot_id'] = '_probe'
    probe_p = write_json(film.gen / 'shots' / '_probe.json', probe)
    out = film.gen / 'cues.json'
    run(['node', EXPORT_CUES, probe_p, out], timeout=1800)
    if not out.is_file():
        raise ToolError(f'export_cues.mjs không tạo {rel(out)}')
    write_json(film.gen / 'sound.json', make_sound(film))
    print(f'cues → {rel(out)}; cập nhật {rel(film.gen / "sound.json")}')


# ---------------------------------------------------------------- lệnh: render

def engine_files() -> list[Path]:
    files = sorted({p for g in ENGINE_GLOBS for p in ROOT.glob(g) if p.is_file()})
    if RENDER_MJS not in files:
        raise DataError(f'Không thấy engine render {rel(RENDER_MJS)}')
    return files


def input_hash(film: Film, sid: str, q: str, w: int, h: int) -> str:
    hs = hashlib.sha256()

    def add(label, p: Path, required=True):
        if not p.is_file():
            if required:
                raise DataError(f'Thiếu {label}: {rel(p)} — chạy plan trước.')
            return
        hs.update(f'{label}:{rel(p)}\n'.encode())
        hs.update(p.read_bytes())

    add('shot', film.shot_json(sid))
    add('performance', film.gen / 'performance.compiled.json')
    add('lipsync', film.gen / 'lipsync.json', required=False)
    add('set', film.p('set_path'))
    for p in engine_files():
        add('engine', p)
    hs.update(f'{q}|{w}x{h}'.encode())
    return hs.hexdigest()


def archive_dir(d: Path, vdir: Path, name: str):
    vdir.mkdir(parents=True, exist_ok=True)
    dst = vdir / name
    if dst.exists():
        dst = vdir / f'{name}_{time.strftime("%Y%m%d-%H%M%S")}'
    print(f'  hash đổi — chuyển bản cũ → {rel(dst)}')
    shutil.move(str(d), str(dst))


def select_shots(film: Film, ids, coverage: bool):
    if ids:
        return film.find_shots(ids)
    return film.shots + (film.coverage if coverage else [])


class RenderCtx:
    def __init__(self, film: Film, q: str, jobs: int, force_resume: bool):
        self.film, self.q, self.jobs, self.force_resume = film, q, jobs, force_resume
        self.w, self.h = film.size(q)
        self.rdir = film.render_dir(q)
        self.rdir.mkdir(parents=True, exist_ok=True)
        self.man_p = self.rdir / 'manifest.json'
        self.man = read_json(self.man_p, 'manifest render') if self.man_p.exists() else {}
        self.report = []

    def save(self):
        write_json(self.man_p, self.man)

    def log(self, sid, action, h, sec):
        self.report.append({'shot': sid, 'action': action, 'hash': h, 'seconds': sec})


def render_one(ctx: RenderCtx, s: dict):
    film, sid = ctx.film, s['id']
    a, b = s['frames']
    d = film.frames_dir(ctx.q, s)
    h = input_hash(film, sid, ctx.q, ctx.w, ctx.h)
    e = ctx.man.get(sid)
    same = bool(e) and e.get('hash') == h
    if same and e.get('status') == 'done' and not missing_frames(d, a, b):
        print(f'[{sid}] tái dùng ({b - a} khung, hash {h[:8]})')
        ctx.log(sid, 'reused', h, 0)
        return
    resume = False
    if d.is_dir() and any(d.iterdir()):
        if same or (e is None and ctx.force_resume):
            resume = True
        else:
            archive_dir(d, ctx.rdir / 'versions', f'{sid}_{((e or {}).get("hash") or "unknown")[:8]}')
    action = 'resumed' if resume else 'rendered'
    ctx.man[sid] = {'hash': h, 'frames': [a, b], 'status': 'partial', 'seconds': None,
                    'dir': rel(d), 'rendered_at': None}
    ctx.save()
    print(f'[{sid}] {"render tiếp" if resume else "render"} {b - a} khung [{a}, {b}) {ctx.w}x{ctx.h} '
          f'{QUALITY[ctx.q]}, hash {h[:8]}')
    cmd = ['node', RENDER_MJS, 'shot', film.shot_json(sid), '--out', d, '--width', ctx.w, '--height', ctx.h,
           '--quality', QUALITY[ctx.q], '--jobs', ctx.jobs]
    if resume:
        cmd.append('--resume')
    t0 = time.monotonic()
    try:
        run(cmd)
    except KeyboardInterrupt:
        ctx.log(sid, 'interrupted', h, round(time.monotonic() - t0, 1))
        raise
    except ToolError:
        ctx.log(sid, 'failed', h, round(time.monotonic() - t0, 1))
        raise
    sec = round(time.monotonic() - t0, 1)
    miss = missing_frames(d, a, b)
    if miss:
        ctx.log(sid, 'failed', h, sec)
        raise ToolError(f'[{sid}] render xong nhưng thiếu/rỗng {len(miss)} khung (vd {miss[:5]}) — '
                        f'chạy lại: film.py render ... --shot {sid} --resume')
    ctx.man[sid].update(status='done', seconds=sec, rendered_at=now_iso())
    ctx.save()
    ctx.log(sid, action, h, sec)
    print(f'[{sid}] xong {sec} s')


def cmd_render(film: Film, args):
    ctx = RenderCtx(film, args.quality, getattr(args, 'jobs', 3), getattr(args, 'resume', False))
    sel = select_shots(film, getattr(args, 'shot', None), getattr(args, 'coverage', False))
    try:
        for s in sel:
            render_one(ctx, s)
    finally:
        write_json(ctx.rdir / 'cache_report.json',
                   {'quality': ctx.q, 'width': ctx.w, 'height': ctx.h, 'written_at': now_iso(), 'shots': ctx.report})
    counts = {k: sum(1 for r in ctx.report if r['action'] == k) for k in ('reused', 'rendered', 'resumed')}
    print(f'render {ctx.q}: {counts} → {rel(ctx.rdir / "cache_report.json")}')


# ---------------------------------------------------------------- lệnh: assemble / qa / contact

def edl_for(film: Film, q: str) -> tuple[Path, dict]:
    base = film.gen / 'edl.json'
    E = read_json(base, 'EDL (chạy plan trước)')
    if q == 'final':
        return base, E
    w, h = film.size(q)
    E = dict(E, format={**E['format'], 'width': w, 'height': h})
    return write_json(film.gen / 'edl_preview.json', E), E


def out_mp4(film: Film, q: str, E: dict) -> Path:
    return film.out_dir(q) / f'{E["edit_id"]}.mp4'


def cmd_assemble(film: Film, args):
    q = args.quality
    edl_p, E = edl_for(film, q)
    if not (film.gen / 'sound.json').is_file():
        raise DataError('Thiếu gen/sound.json — chạy plan trước.')
    for s in film.shots:
        miss = missing_frames(film.frames_dir(q, s), *s['frames'])
        if miss:
            raise DataError(f'Cảnh {s["id"]} thiếu {len(miss)} khung — chạy: film.py render ... --quality {q}')
    run([sys.executable, ASSEMBLE_PY, '--edl', edl_p, '--frames-root', film.render_dir(q), '--out', film.out_dir(q)])
    print(f'phim → {rel(out_mp4(film, q, E))}')


def append_qa_row(qa_p: Path, row: dict, ok: bool):
    if not qa_p.is_file():
        raise ToolError(f'film_qa.py không ghi {rel(qa_p)}')
    Q = read_json(qa_p, 'qa.json')
    Q.setdefault('checks', []).append(row)
    Q['ok'] = bool(Q.get('ok')) and ok
    write_json(qa_p, Q)


def cmd_qa(film: Film, args):
    q = args.quality
    edl_p, E = edl_for(film, q)
    out = film.out_dir(q)
    mp4 = out_mp4(film, q, E)
    if not mp4.is_file():
        raise DataError(f'Không thấy {rel(mp4)} — chạy assemble --quality {q} trước.')
    cmd = [sys.executable, QA_PY, '--edl', edl_p, '--mp4', mp4]
    for flag, p in (('--cues', film.gen / 'cues.json'), ('--sound', film.gen / 'sound.json'),
                    ('--srt', out / 'subtitles.srt')):
        if p.is_file():
            cmd += [flag, p]
    qa_p = out / 'qa.json'
    cmd += ['-o', qa_p]
    rc = run(cmd, check=False).returncode
    n, want = count_frames(mp4), film.f1 - film.f0
    ok = n == want
    print(f'{"PASS" if ok else "FAIL"} frames_film {n} (cần {want})')
    append_qa_row(qa_p, {'check': 'frames_film', 'result': 'PASS' if ok else 'FAIL', 'value': n, 'want': want}, ok)
    if rc == 0 and not ok:
        rc = 1
    print(f'QA tổng: {"PASS" if rc == 0 else "FAIL"} → {rel(qa_p)}')
    return rc


def contact_picks(film: Film) -> list[tuple[str, int]]:
    picks = []
    for s in film.shots:
        a, b = s['frames']
        for f in dict.fromkeys((a, (a + b) // 2)):
            picks.append((s['id'], f))
    return picks


def grab_frame(film: Film, mp4: Path, f: int, label: str, tw: int, th: int, dst: Path):
    t = max(0.0, (f - film.f0 - 0.25) / film.fps)
    run(['ffmpeg', '-y', '-hide_banner', '-nostdin', '-v', 'error', '-ss', f'{t:.4f}', '-i', mp4,
         '-frames:v', '1', '-vf', f'scale={tw}:{th},{drawtext(label)}', '-update', '1', dst], capture=True)


def cmd_contact(film: Film, args):
    q = args.quality
    _, E = edl_for(film, q)
    mp4 = out_mp4(film, q, E)
    if not mp4.is_file():
        raise DataError(f'Không thấy {rel(mp4)} — chạy assemble --quality {q} trước.')
    w, h = film.size(q)
    tw, th = 480, max(2, round(480 * h / w / 2) * 2)
    tiles = film.out_dir(q) / '_contact'
    shutil.rmtree(tiles, ignore_errors=True)
    tiles.mkdir(parents=True)
    picks = contact_picks(film)
    for k, (sid, f) in enumerate(picks):
        grab_frame(film, mp4, f, f'{sid} f{f}', tw, th, tiles / f'{k:04d}.png')
    cols = 4
    rows = math.ceil(len(picks) / cols)
    for k in range(len(picks), rows * cols):
        run(['ffmpeg', '-y', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', f'color=c=black:s={tw}x{th}',
             '-frames:v', '1', '-update', '1', tiles / f'{k:04d}.png'], capture=True)
    dst = film.out_dir(q) / 'contact.jpg'
    run(['ffmpeg', '-y', '-v', 'error', '-nostdin', '-framerate', '1', '-i', tiles / '%04d.png',
         '-vf', f'tile={cols}x{rows}:padding=4:margin=4', '-frames:v', '1', '-q:v', '3', '-update', '1', dst],
        capture=True)
    shutil.rmtree(tiles, ignore_errors=True)
    print(f'contact sheet ({len(picks)} ô) → {rel(dst)}')


# ---------------------------------------------------------------- lệnh: all

def cmd_all(film: Film, args):
    q = args.quality
    steps = [('voice', cmd_voice), ('plan', cmd_plan), ('cues', cmd_cues), ('render', cmd_render),
             ('assemble', cmd_assemble), ('qa', cmd_qa), ('contact', cmd_contact)]
    tp = film.run_dir / f'timings_{q}.json'
    timings, rc = {}, 0
    for name, fn in steps:
        print(f'\n=== {name} ===', flush=True)
        t0 = time.monotonic()
        try:
            r = fn(film, args) or 0
        finally:
            timings[name] = round(time.monotonic() - t0, 2)
            write_json(tp, {'quality': q, 'steps': timings, 'total_s': round(sum(timings.values()), 2),
                            'written_at': now_iso()})
        if name == 'qa':
            rc = r
    print(f'\nxong: {timings} → {rel(tp)}')
    return rc


# ---------------------------------------------------------------- lệnh: split3

def parse_at(text: str | None) -> list[int]:
    if not text:
        return []
    try:
        return [int(x) for x in text.split(',') if x.strip()]
    except ValueError:
        raise DataError(f'--at phải là danh sách khung số nguyên, vd 500,620 (nhận "{text}")')


def split3_video(film: Film, ss: list, dirs: list[Path], a: int, dst: Path):
    cmd = ['ffmpeg', '-y', '-hide_banner', '-nostdin', '-v', 'error']
    for d in dirs:
        cmd += ['-framerate', fmt_num(film.fps), '-start_number', a, '-i', d / 'frame_%06d.png']
    parts = [f"[{k}:v]scale=640:360,{drawtext(f'{s['id']} f%{{eif\\:n+{a}\\:d}}', raw=True)}[v{k}]"
             for k, s in enumerate(ss)]
    fc = ';'.join(parts) + ';[v0][v1][v2]hstack=inputs=3,format=yuv420p[v]'
    cmd += ['-filter_complex', fc, '-map', '[v]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', dst]
    run(cmd, capture=True)


def split3_stills(mp4: Path, at: list[int], a: int, dst: Path):
    tmp = dst.with_name('_split3_at')
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    pngs = []
    for k, f in enumerate(at):
        p = tmp / f'{k:03d}.png'
        run(['ffmpeg', '-y', '-v', 'error', '-nostdin', '-i', mp4, '-vf', f'select=eq(n\\,{f - a})',
             '-frames:v', '1', '-update', '1', p], capture=True)
        pngs.append(p)
    cmd = ['ffmpeg', '-y', '-v', 'error', '-nostdin']
    for p in pngs:
        cmd += ['-i', p]
    if len(pngs) > 1:
        cmd += ['-filter_complex', f'{"".join(f"[{k}:v]" for k in range(len(pngs)))}vstack=inputs={len(pngs)}']
    run(cmd + ['-frames:v', '1', '-q:v', '3', '-update', '1', dst], capture=True)
    shutil.rmtree(tmp, ignore_errors=True)


def cmd_split3(film: Film, args):
    q = args.quality
    ss = film.find_shots(args.shots)
    if len({tuple(s['frames']) for s in ss}) != 1:
        raise DataError('split3 cần 3 cảnh có CÙNG dải frames: ' +
                        ', '.join(f'{s["id"]} {s["frames"]}' for s in ss))
    a, b = ss[0]['frames']
    at = parse_at(args.at)
    bad = [f for f in at if not a <= f < b]
    if bad:
        raise DataError(f'--at {bad} nằm ngoài dải [{a}, {b})')
    dirs = [film.frames_dir(q, s) for s in ss]
    for s, d in zip(ss, dirs):
        miss = missing_frames(d, a, b)
        if miss:
            raise DataError(f'{s["id"]} thiếu {len(miss)} khung ở {rel(d)} — chạy: '
                            f'film.py render ... --quality {q} --shot {s["id"]}')
    dst = film.run_dir / 'qa_split3.mp4'
    split3_video(film, ss, dirs, a, dst)
    print(f'split3 → {rel(dst)}')
    if at:
        jpg = film.run_dir / 'qa_split3_at.jpg'
        split3_stills(dst, at, a, jpg)
        print(f'ảnh tĩnh tại {at} → {rel(jpg)}')


# ---------------------------------------------------------------- CLI

COMMANDS = {'plan': cmd_plan, 'voice': cmd_voice, 'cues': cmd_cues, 'render': cmd_render,
            'assemble': cmd_assemble, 'qa': cmd_qa, 'contact': cmd_contact, 'all': cmd_all, 'split3': cmd_split3}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog='film.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    def add(name, help_):
        p = sub.add_parser(name, help=help_)
        p.add_argument('film', help='đường dẫn film.json')
        return p

    def quality(p):
        p.add_argument('--quality', choices=sorted(QUALITY), default='preview', help='preview (mặc định) hoặc final')

    add('plan', 'kiểm film.json, sinh gen/*.json')
    add('voice', 'TTS theo voice bible (có cache) + khẩu hình')
    add('cues', 'xuất cue âm thanh từ shot thăm dò')
    r = add('render', 'render khung các cảnh (có cache theo hash)')
    quality(r)
    r.add_argument('--shot', nargs='+', metavar='ID', help='chỉ render các cảnh này')
    r.add_argument('--coverage', action='store_true', help='thêm các góc coverage')
    r.add_argument('--resume', action='store_true', help='render tiếp thư mục có sẵn dù manifest mất')
    r.add_argument('--jobs', type=int, default=3)
    for name, help_ in (('assemble', 'ghép phim theo EDL'), ('qa', 'QA phim đã ghép'), ('contact', 'contact sheet')):
        quality(add(name, help_))
    al = add('all', 'voice → plan → cues → render → assemble → qa → contact')
    quality(al)
    al.add_argument('--jobs', type=int, default=3)
    al.add_argument('--coverage', action='store_true')
    s3 = add('split3', 'video chia ba khung đồng bộ cho 3 góc cùng dải frames')
    s3.add_argument('--shots', nargs=3, required=True, metavar='ID')
    s3.add_argument('--at', help='khung phim cần ảnh tĩnh, vd 500,620')
    quality(s3)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        film = Film(args.film)
        return COMMANDS[args.cmd](film, args) or 0
    except DataError as e:
        print(f'LỖI DỮ LIỆU: {e}', file=sys.stderr)
        return 2
    except ToolError as e:
        print(f'LỖI CÔNG CỤ: {e}', file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print('\nĐã dừng (Ctrl-C). Manifest giữ trạng thái "partial" — chạy lại để render tiếp.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
