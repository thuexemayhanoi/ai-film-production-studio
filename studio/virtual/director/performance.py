#!/usr/bin/env python3
'''studio/virtual/director/performance.py

Kiểm tra và biên dịch một LẦN DIỄN (studio.performance/1) của phim trường 3D trước khi render.

- Chỉ dùng thư viện chuẩn; KHÔNG bao giờ eval/exec nội dung tệp: đầu vào chỉ đọc bằng json,
  giới hạn 2 MB mỗi tệp.
- Khung trong events là khung CỤC BỘ [đầu, cuối); khung phim = film_frames[0] + cục bộ.
- Điều kiện của hành động được kiểm tại khung đầu; hiệu ứng (tay, chủ sở hữu prop, cửa,
  vị trí/hướng diễn viên) có hiệu lực tại khung cuối của hành động.
- Toạ độ giữ hệ của set (X đông, Y bắc, Z lên). Đổi sang three.js chỉ làm trong world/loader.

CLI:
  python3 performance.py check <perf.json> [--set sets/STUDIO-01/set.json] [--json]
  python3 performance.py compile <perf.json> -o out.json [--set ...]
'''
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Callable

MAX_BYTES = 2 * 1024 * 1024
SCHEMA = 'studio.performance/1'
COMPILED_SCHEMA = 'studio.performance.compiled/1'
EXPECTED_FPS = 24
DOOR_PASS_MIN_DEG = 60.0
REACH_M = 1.5
MAX_WALK_SPEED = 2.0
NL = chr(10)

ACTIONS: dict[str, tuple[str, ...]] = {
    'idle': (),
    'walk_to': ('target',),
    'turn_to': (),
    'look_at': ('target',),
    'unlatch': ('target', 'hand'),
    'latch': ('target', 'hand'),
    'push_open': ('target', 'hand', 'end_deg'),
    'close': ('target', 'hand'),
    'pick': ('prop', 'hand'),
    'place': ('prop', 'target', 'hand'),
    'give': ('prop', 'to', 'hand'),
    'receive': ('prop', 'from', 'hand'),
    'say': (),
    'blink': (),
    'sit': ('target',),
    'stand_up': (),
    'gesture': ('name',),
    'appear': (),
    'disappear': (),
    'pull_open': ('target', 'hand', 'end_deg'),
    'emote': ('expr',),
}
WORLD_EVENT_KINDS = ('shift',)
ACTION_LIST = ', '.join(sorted(ACTIONS))
OVERLAP_OK = frozenset({'look_at', 'say', 'blink', 'gesture', 'appear', 'disappear', 'emote'})
EXPRESSIONS = ('neutral', 'fear', 'sad', 'angry', 'surprise', 'suspicious', 'calm')
HANDS = ('left', 'right')
DOOR_ACTIONS = ('unlatch', 'latch', 'push_open', 'pull_open', 'close')
OPEN_ACTIONS = ('push_open', 'pull_open')


# ------------------------------------------------------------------ tiện ích
def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _vec3(p: Any) -> list[float] | None:
    if isinstance(p, (list, tuple)) and len(p) in (2, 3) and all(_is_num(x) for x in p):
        v = [float(x) for x in p]
        return v if len(v) == 3 else v + [0.0]
    return None


def _dist2d(a: list[float], b: list[float]) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _seg_point_dist2d(a: list[float], b: list[float], p: list[float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 <= 0:
        return _dist2d(a, p)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])


def _heading_of(a: list[float], b: list[float]) -> float | None:
    '''Hướng theo quy ước set: 0 = +Y (bắc), dương = ngược chiều kim đồng hồ.'''
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return None
    return round(math.degrees(math.atan2(-dx, dy)), 3)


def _hand_key(hand: str) -> str:
    return hand + '_hand'


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if _is_num(a) and _is_num(b):
        return abs(float(a) - float(b)) <= 1e-6
    return a == b


def _norm_via(via: Any) -> list[str]:
    if via is None:
        return []
    if isinstance(via, str):
        return [via]
    if isinstance(via, list):
        return [v for v in via if isinstance(v, str)]
    return []


def _dump(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


# ------------------------------------------------------------------ đọc tệp
def _read_json_limited(path: Any) -> tuple[bytes, Any]:
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        raise ValueError(f'tệp {path} quá lớn ({size} byte; giới hạn {MAX_BYTES}).')
    with open(path, 'rb') as fh:
        raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f'tệp {path} vượt giới hạn {MAX_BYTES} byte.')
    return raw, json.loads(raw.decode('utf-8-sig'))


def load_set(path: Any) -> dict:
    '''Đọc set.json (chỉ JSON, tối đa 2 MB); gắn _sha256 và _path để báo cáo.'''
    raw, data = _read_json_limited(path)
    if not isinstance(data, dict):
        raise ValueError('set.json phải là object JSON.')
    data['_sha256'] = hashlib.sha256(raw).hexdigest()
    data['_path'] = os.fspath(path)
    return data


def load_performance(path: Any) -> Any:
    '''Đọc tệp lần diễn (chỉ JSON, tối đa 2 MB).'''
    return _read_json_limited(path)[1]


def set_sha256(set_data: Any) -> str:
    if isinstance(set_data, dict) and isinstance(set_data.get('_sha256'), str):
        return set_data['_sha256']
    clean = {k: v for k, v in (set_data or {}).items() if not str(k).startswith('_')} if isinstance(set_data, dict) else {}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


# ------------------------------------------------------------------ chỉ mục set
class SetIndex:
    def __init__(self, set_data: dict):
        self.data = set_data
        self.objects: dict[str, dict] = {}
        self.props: dict[str, dict] = {}
        for o in set_data.get('objects') or []:
            if isinstance(o, dict) and isinstance(o.get('id'), str):
                self.objects[o['id']] = o
        for p in set_data.get('props') or []:
            if isinstance(p, dict) and isinstance(p.get('id'), str):
                self.props[p['id']] = p
        self.doors = {k: o for k, o in self.objects.items() if o.get('type') == 'door_hinged'}
        self.houses = [o for o in self.objects.values() if str(o.get('type', '')).startswith('house')]
        self.no_step = [o for o in self.objects.values()
                        if _is_num(o.get('no_step_radius')) and _vec3(o.get('center'))]
        presets = set_data.get('lighting_presets')
        self.presets = presets if isinstance(presets, dict) else {}
        b = set_data.get('bounds') if isinstance(set_data.get('bounds'), dict) else {}
        self.bmin, self.bmax = _vec3(b.get('min')), _vec3(b.get('max'))

    def anchors_of(self, oid: str) -> dict:
        a = self.objects.get(oid, {}).get('anchors')
        return a if isinstance(a, dict) else {}

    def anchor_pos(self, ref: Any) -> list[float] | None:
        if not isinstance(ref, str) or '.' not in ref:
            return None
        oid, _, name = ref.partition('.')
        return _vec3(self.anchors_of(oid).get(name))

    def object_pos(self, oid: Any) -> list[float] | None:
        o = self.objects.get(oid) if isinstance(oid, str) else None
        if not o:
            return None
        for k in ('center', 'threshold'):
            v = _vec3(o.get(k))
            if v:
                return v
        lo, hi = _vec3(o.get('min')), _vec3(o.get('max'))
        if lo and hi:
            return [(lo[n] + hi[n]) / 2 for n in range(3)]
        return None

    def anchor_problem(self, ref: Any) -> tuple[str, str, str] | None:
        if not isinstance(ref, str) or not ref:
            return ('BAD_TYPE', f'Điểm neo {ref!r} phải là chuỗi dạng ID.tên.',
                    'Viết dạng ID.tên, ví dụ TABLE_01.stand.')
        oid, _, name = ref.partition('.')
        if oid not in self.objects:
            return ('UNKNOWN_OBJECT', f'Đối tượng {oid} (trong {ref}) không có trong set.',
                    'Kiểm tra objects[].id trong set.json (phân biệt hoa thường).')
        anchors = self.anchors_of(oid)
        if not name or name not in anchors:
            avail = ', '.join(sorted(anchors)) or '(không có neo)'
            return ('UNKNOWN_ANCHOR', f'Điểm neo {ref} không tồn tại.', f'Neo hiện có của {oid}: {avail}.')
        return None

    def wall_crossings(self, a: list[float], b: list[float]) -> list[tuple]:
        '''Các lần đoạn a→b cắt mặt phẳng tường trước của nhà: (house_id, door_id|None, x, y).'''
        out = []
        for h in self.houses:
            lo, hi = _vec3(h.get('min')), _vec3(h.get('max'))
            if not lo or not hi:
                continue
            y = lo[1]
            if not ((a[1] < y <= b[1]) or (b[1] < y <= a[1])):
                continue
            t = (y - a[1]) / (b[1] - a[1])
            x = a[0] + t * (b[0] - a[0])
            if not (lo[0] < x < hi[0]):
                continue
            door = None
            for did, d in self.doors.items():
                th = _vec3(d.get('threshold'))
                w = d.get('clear_width', 0)
                if th and _is_num(w) and abs(th[1] - y) < 0.3 and abs(x - th[0]) <= w / 2 + 1e-6:
                    door = did
                    break
            out.append((h.get('id'), door, x, y))
        return out


# ------------------------------------------------------------------ báo cáo
@dataclass
class Report:
    ok: bool = True
    errors: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    end_state: dict = field(default_factory=dict)
    timeline: list[dict] = field(default_factory=list)
    set_sha256: str | None = None

    def codes(self) -> list[str]:
        return [e['code'] for e in self.errors]

    def to_dict(self) -> dict:
        return {'ok': self.ok, 'errors': self.errors, 'warnings': self.warnings,
                'end_state': self.end_state, 'timeline': self.timeline, 'set_sha256': self.set_sha256}


class PerformanceError(Exception):
    def __init__(self, report: Report):
        super().__init__(f'lần diễn có {len(report.errors)} lỗi')
        self.report = report


# ------------------------------------------------------------------ bộ kiểm tra
class _Checker:
    def __init__(self, perf: Any, set_data: Any):
        self.raw_ok = isinstance(perf, dict)
        self.perf: dict = perf if isinstance(perf, dict) else {}
        self.set: dict = set_data if isinstance(set_data, dict) else {}
        self.r = Report(set_sha256=set_sha256(self.set))
        # Đạo cụ riêng của phim (perf.props) chỉ bổ sung vào chỉ mục, không đổi set đã khóa.
        fprops = self.perf.get('props') if isinstance(self.perf.get('props'), list) else []
        self.film_props = [q for q in fprops if isinstance(q, dict) and isinstance(q.get('id'), str)]
        merged = dict(self.set)
        merged['props'] = list(self.set.get('props') or []) + self.film_props
        # Dấu đứng của phim (perf.marks: {"ten": [x, y, z]}) → anchor "MARK.ten"; không đổi set đã khóa
        mk = self.perf.get('marks') if isinstance(self.perf.get('marks'), dict) else {}
        self.marks = {k: [float(c) for c in v] for k, v in mk.items()
                      if isinstance(k, str) and isinstance(v, list) and len(v) == 3 and all(_is_num(c) for c in v)}
        if self.marks:
            merged['objects'] = list(self.set.get('objects') or []) + [{'id': 'MARK', 'type': 'film_marks', 'anchors': self.marks}]
        self.idx = SetIndex(merged)
        self.film_id = self._s(self.perf.get('film_id'))
        self.scene_id = self._s(self.perf.get('scene_id'))
        self.performance_id = self._s(self.perf.get('performance_id'))
        self.f0: int | None = None
        self.duration: int | None = None
        self.fps = EXPECTED_FPS
        self.actors: dict[str, dict] = {}
        self.doors: dict[str, dict] = {}
        self.props: dict[str, dict] = {}
        self.events: list[tuple[int, int, int, dict]] = []
        self.event_extra: dict[int, dict] = {}
        self.give_pairs: dict[int, tuple] = {}
        self.placed: dict[str, int] = {}
        self.attach_cur: dict[str, tuple[str, int]] = {}
        self.attachments: list[dict] = []
        self.door_keys: dict[str, list[dict]] = {}
        self.cams: dict[str, list[dict]] = {}
        self.start_state: dict = {}
        self.simulated = False

    @staticmethod
    def _s(v: Any) -> str | None:
        return v if isinstance(v, str) else None

    def _ff(self, f: Any) -> int | None:
        return self.f0 + f if (self.f0 is not None and _is_int(f)) else None

    def _issue(self, code, message, fix, obj=None, frame=None) -> dict:
        fl = frame if _is_int(frame) else None
        return {'code': code, 'film_id': self.film_id, 'scene_id': self.scene_id,
                'performance_id': self.performance_id, 'frame_local': fl, 'frame_film': self._ff(fl),
                'object': obj, 'message': message, 'fix': fix}

    def err(self, code, message, fix, obj=None, frame=None) -> None:
        self.r.errors.append(self._issue(code, message, fix, obj, frame))

    def warn(self, code, message, fix, obj=None, frame=None) -> None:
        self.r.warnings.append(self._issue(code, message, fix, obj, frame))

    def _tl(self, f, obj, change, i, action) -> None:
        self.r.timeline.append({'frame_local': f, 'frame_film': self._ff(f), 'object': obj,
                                'change': copy.deepcopy(change), 'event': i, 'action': action})

    def _snapshot(self) -> dict:
        out: dict = {}
        for k, v in self.actors.items():
            out[k] = copy.deepcopy(v)
        for k, v in self.doors.items():
            out[k] = dict(v)
        for k, v in self.props.items():
            out[k] = dict(v)
        return out

    def _door_max(self, did: str) -> float:
        mx = self.idx.doors.get(did, {}).get('max_open_deg', 90)
        return float(mx) if _is_num(mx) else 90.0

    def _hand_owner(self, ref: Any) -> tuple[str, str] | None:
        if isinstance(ref, str):
            aid, _, part = ref.partition('.')
            if aid in self.actors and part in ('left_hand', 'right_hand'):
                return aid, part
        return None

    def _still_owned_code(self, pid: str) -> str:
        ptype = str(self.idx.props.get(pid, {}).get('type', ''))
        return 'LAMP_STILL_OWNED' if 'lamp' in ptype else 'PROP_STILL_OWNED'

    # -------------------------------------------------------------- chạy
    def run(self) -> Report:
        if not self.raw_ok:
            self.err('BAD_TYPE', 'Lần diễn phải là object JSON.', 'Kiểm tra tệp: gốc phải là object.', 'performance')
            self.r.ok = False
            return self.r
        self.check_header()
        self.check_cast_start()
        self.check_events()
        self.check_world_events()
        self.check_prop_states()
        if self.duration is not None:
            self.simulate()
        self.check_expect_end()
        self.check_cameras()
        self.r.ok = not self.r.errors
        return self.r

    # -------------------------------------------------------------- sự kiện thế giới (chủ ý kịch bản)
    def check_world_events(self) -> None:
        '''world_events: vật dịch chuyển có chủ ý (ví dụ ghế tự dịch). Ghi rõ để phân biệt với lỗi vật lý.'''
        self.world_events: list[dict] = []
        wev = self.perf.get('world_events')
        if wev is None:
            return
        if not isinstance(wev, list):
            self.err('BAD_TYPE', 'world_events phải là mảng.', 'Ví dụ: [{"frames":[40,70],"object":"CHAIR_01","kind":"shift","delta":[0.05,0.02],"dheading":6,"note":"..."}]', 'world_events')
            return
        for i, w in enumerate(wev):
            if not isinstance(w, dict):
                self.err('BAD_TYPE', f'world_events[{i}] phải là object.', 'Sửa phần tử.', 'world_events')
                continue
            fr, obj, kind = w.get('frames'), w.get('object'), w.get('kind')
            ok = isinstance(fr, list) and len(fr) == 2 and all(_is_int(x) for x in fr) and 0 <= fr[0] < fr[1] and \
                (self.duration is None or fr[1] <= self.duration)
            if not ok:
                self.err('EVENT_FRAMES_INVALID', f'world_events[{i}] frames {_dump(fr)} không hợp lệ.', 'Dùng [đầu, cuối) cục bộ trong thời lượng.', 'world_events')
                continue
            if obj not in self.idx.objects and obj not in self.idx.props:
                self.err('UNKNOWN_OBJECT', f'world_events[{i}]: {obj!r} không có trong set.', 'Dùng ID đối tượng của set, ví dụ CHAIR_01.', 'world_events', fr[0])
                continue
            if kind not in WORLD_EVENT_KINDS:
                self.err('UNKNOWN_ACTION', f'world_events[{i}]: kind {kind!r} không hỗ trợ.', f'Dùng: {", ".join(WORLD_EVENT_KINDS)}.', 'world_events', fr[0])
                continue
            dl = w.get('delta', [0, 0])
            dh = w.get('dheading', 0)
            if not (isinstance(dl, list) and len(dl) == 2 and all(_is_num(x) for x in dl) and _is_num(dh)):
                self.err('BAD_TYPE', f'world_events[{i}]: delta [dx, dy] (m) và dheading (độ) phải là số.', 'Ví dụ delta [0.05, 0.02], dheading 6.', 'world_events', fr[0])
                continue
            if math.hypot(*dl) > 0.5 or abs(dh) > 45:
                self.warn('WORLD_EVENT_LARGE', f'world_events[{i}]: {obj} dịch {math.hypot(*dl):.2f} m / {dh}° — lớn bất thường.', 'Kiểm lại ý đồ kịch bản.', 'world_events', fr[0])
            if not isinstance(w.get('note'), str) or not w['note'].strip():
                self.warn('WORLD_EVENT_NO_NOTE', f'world_events[{i}] thiếu note giải thích ý đồ.', 'Thêm note để QA phân biệt với lỗi vật lý.', 'world_events', fr[0])
            self.world_events.append({'frames_local': list(fr), 'frame_film': [self._ff(fr[0]), self._ff(fr[1])],
                                      'object': obj, 'kind': kind, 'delta': [float(dl[0]), float(dl[1])],
                                      'dheading': float(dh), 'intentional': True, 'note': w.get('note', '')})

    # -------------------------------------------------------------- trạng thái đạo cụ (quạt xoè, nến tắt...)
    def check_prop_states(self) -> None:
        '''prop_states: [{"frames":[a,b],"prop":"QUAT_01","state":{"open":1}}] — số được nội suy mượt, giá trị khác đổi ở giữa khoảng.'''
        self.prop_states: list[dict] = []
        ps = self.perf.get('prop_states')
        if ps is None:
            return
        if not isinstance(ps, list):
            self.err('BAD_TYPE', 'prop_states phải là mảng.', 'Ví dụ: [{"frames":[40,52],"prop":"QUAT_01","state":{"open":1}}]', 'prop_states')
            return
        for i, w in enumerate(ps):
            fr = w.get('frames') if isinstance(w, dict) else None
            ok = isinstance(fr, list) and len(fr) == 2 and all(_is_int(x) for x in fr) and 0 <= fr[0] < fr[1] and \
                (self.duration is None or fr[1] <= self.duration)
            if not ok:
                self.err('EVENT_FRAMES_INVALID', f'prop_states[{i}] frames {_dump(fr)} không hợp lệ.', 'Dùng [đầu, cuối) cục bộ trong thời lượng.', 'prop_states')
                continue
            pid, st = w.get('prop'), w.get('state')
            if pid not in self.idx.props:
                self.err('UNKNOWN_PROP', f'prop_states[{i}]: đạo cụ {pid!r} không có trong set/props của phim.', 'Khai báo trong perf.props.', 'prop_states', fr[0])
                continue
            if not isinstance(st, dict) or not st:
                self.err('BAD_TYPE', f'prop_states[{i}].state phải là object khác rỗng.', 'Ví dụ {"open": 1}.', 'prop_states', fr[0])
                continue
            self.prop_states.append({'frames_local': list(fr), 'frame_film': [self._ff(fr[0]), self._ff(fr[1])], 'prop': pid, 'state': dict(st)})

    # -------------------------------------------------------------- 1. schema
    def check_header(self) -> None:
        p = self.perf
        sch, ver = p.get('schema'), p.get('schema_version')
        if sch is None and ver is None:
            self.err('MISSING_KEY', 'Thiếu khóa schema (hoặc schema_version).', f'Thêm schema: {SCHEMA}.', 'schema')
        elif sch is not None and sch != SCHEMA:
            self.err('BAD_SCHEMA', f'schema {sch!r} không được hỗ trợ.', f'Dùng schema: {SCHEMA} (hoặc schema_version: 1).', 'schema')
        elif sch is None and not (_is_int(ver) and ver == 1):
            self.err('BAD_SCHEMA', f'schema_version {ver!r} không được hỗ trợ.', 'Dùng schema_version: 1.', 'schema_version')
        required = (('film_id', str), ('set_id', str), ('set_version', str), ('scene_id', str),
                    ('performance_id', str), ('film_frames', list), ('events', list))
        for key, typ in required:
            if key not in p:
                self.err('MISSING_KEY', f'Thiếu khóa bắt buộc {key}.', f'Thêm {key} ({typ.__name__}).', key)
            elif not isinstance(p[key], typ):
                tn = type(p[key]).__name__
                self.err('BAD_TYPE', f'{key} phải là {typ.__name__}, đang là {tn}.', f'Sửa kiểu của {key}.', key)
        optional = (('fps', int), ('seed', int), ('lighting', str), ('cast', dict), ('start', dict),
                    ('edit_camera', str), ('expect_end', dict))
        for key, typ in optional:
            v = p.get(key)
            if v is not None and (not isinstance(v, typ) or isinstance(v, bool)):
                self.err('BAD_TYPE', f'{key} phải là {typ.__name__}.', f'Sửa kiểu của {key}.', key)
        if p.get('cameras') is not None and not isinstance(p.get('cameras'), (dict, list)):
            self.err('BAD_TYPE', 'cameras phải là object (máy → key) hoặc mảng tên máy.', 'Sửa cameras.', 'cameras')
        ff = p.get('film_frames')
        if isinstance(ff, list):
            if len(ff) == 2 and all(_is_int(x) for x in ff) and 0 <= ff[0] < ff[1]:
                self.f0, self.duration = ff[0], ff[1] - ff[0]
            else:
                self.err('FILM_FRAMES_INVALID', f'film_frames {_dump(ff)} không hợp lệ.',
                         'Dùng [đầu, cuối) số nguyên với 0 ≤ đầu < cuối.', 'film_frames')
        fps = p.get('fps')
        if fps is None:
            self.warn('FPS_MISSING', 'Thiếu fps; giả định 24.', 'Thêm fps: 24.', 'fps')
        elif _is_int(fps) and fps != EXPECTED_FPS:
            self.warn('FPS_MISMATCH', f'fps = {fps} khác quy ước set (24).',
                      'Đặt fps: 24 hoặc xác nhận với đạo diễn hình ảnh.', 'fps')
            if fps > 0:
                self.fps = fps
        sid, sver = self.set.get('set_id'), self.set.get('set_version')
        psid, psver = p.get('set_id'), p.get('set_version')
        if 'set_id' in p and 'set_version' in p and (psid != sid or psver != sver):
            sha = self.r.set_sha256
            self.err('SET_MISMATCH',
                     f'Lần diễn viết cho set {psid}@{psver} nhưng set hiện tại là {sid}@{sver} (sha256 {sha}).',
                     'Đổi set_id/set_version cho khớp set.json hiện tại (rồi kiểm lại mọi neo), hoặc chạy với --set đúng phiên bản.',
                     'set')
        seed, sseed = p.get('seed'), self.set.get('seed')
        if _is_int(seed) and _is_int(sseed) and seed != sseed:
            self.warn('SEED_MISMATCH', f'seed {seed} khác seed của set ({sseed}).', 'Dùng seed của set để tái lập kết quả.', 'seed')
        lit = p.get('lighting')
        if lit is None:
            self.warn('LIGHTING_MISSING', 'Thiếu lighting.', 'Chọn một preset trong lighting_presets của set.', 'lighting')
        elif isinstance(lit, str) and lit not in self.idx.presets:
            avail = ', '.join(sorted(self.idx.presets)) or '(không có)'
            self.err('UNKNOWN_LIGHTING', f'Preset ánh sáng {lit} không có trong set.', f'Dùng một trong: {avail}.', 'lighting')

    # -------------------------------------------------------------- 2. cast + start
    def check_cast_start(self) -> None:
        p = self.perf
        cast = p.get('cast') if isinstance(p.get('cast'), dict) else {}
        start = p.get('start') if isinstance(p.get('start'), dict) else {}
        for did, d in self.idx.doors.items():
            sd = d.get('state_default') if isinstance(d.get('state_default'), dict) else {}
            od = sd.get('open_deg', 0)
            self.doors[did] = {'open_deg': float(od) if _is_num(od) else 0.0, 'latched': sd.get('latched') is True}
        for pid, pr in self.idx.props.items():
            loc = pr.get('default_location')
            self.props[pid] = {'lit': pr.get('lit_default') is True, 'attached_to': loc if isinstance(loc, str) else None}
        ids = list(cast)
        for k, v in start.items():
            if k not in cast and k not in self.idx.objects and k not in self.idx.props and isinstance(v, dict):
                ids.append(k)
        for aid in ids:
            if aid in self.idx.objects or aid in self.idx.props:
                self.err('ACTOR_ID_CONFLICT', f'Mã diễn viên {aid} trùng ID đối tượng/prop của set.',
                         'Đổi mã diễn viên (ví dụ MAI, BA).', aid)
                continue
            self.actors[aid] = {'anchor': None, 'pos': None, 'heading': 0.0, 'visible': True,
                                'left_hand': None, 'right_hand': None, 'sitting': False}
            c = cast.get(aid)
            if aid not in cast:
                self.warn('ACTOR_NOT_IN_CAST', f'{aid} có trong start nhưng không có trong cast.', f'Thêm cast.{aid}.profile.', aid)
            elif not (isinstance(c, dict) and isinstance(c.get('profile'), str)):
                self.warn('CAST_PROFILE_MISSING', f'cast.{aid} thiếu profile.', f'Thêm cast.{aid}.profile (đường dẫn hồ sơ diễn viên).', aid)
        for k, v in start.items():
            if not isinstance(v, dict):
                self.err('BAD_TYPE', f'start.{k} phải là object.', f'Sửa start.{k}.', k)
            elif k in self.actors:
                self._start_actor(k, v)
            elif k in self.doors:
                self._start_door(k, v)
            elif k in self.props:
                self._start_prop(k, v)
            elif k in self.idx.objects:
                self.warn('START_UNSUPPORTED', f'start.{k}: đối tượng này không có trạng thái mô phỏng.', f'Bỏ start.{k}.', k)
        self._reconcile_start(start)
        for aid, st in self.actors.items():
            if st['pos'] is None:
                self.warn('ACTOR_NO_START', f'{aid} chưa có vị trí đầu (start.{aid}.anchor).',
                          f'Thêm start.{aid}.anchor, ví dụ DOOR_01.outside.', aid, 0)
        for pid, pr in self.props.items():
            if pr['attached_to'] is not None:
                self.attach_cur[pid] = (pr['attached_to'], 0)
        for did, d in self.doors.items():
            self.door_keys[did] = [{'frame_local': 0, 'frame_film': self._ff(0), 'open_deg': d['open_deg'],
                                    'latched': d['latched'], 'cause': 'start', 'event': None}]
        self.start_state = self._snapshot()

    def _start_actor(self, aid: str, v: dict) -> None:
        st = self.actors[aid]
        anc = v.get('anchor')
        if anc is not None:
            prob = self.idx.anchor_problem(anc)
            if prob:
                self.err(prob[0], f'start.{aid}.anchor: {prob[1]}', prob[2], aid, 0)
            else:
                st['anchor'] = anc
                st['pos'] = self.idx.anchor_pos(anc)
        elif v.get('pos') is not None:
            pos = _vec3(v.get('pos'))
            if pos is None:
                self.err('BAD_TYPE', f'start.{aid}.pos phải là mảng 3 số.', 'Dùng anchor hoặc pos [x, y, z].', aid, 0)
            else:
                st['pos'] = pos
        vis = v.get('visible')
        if vis is not None and not isinstance(vis, bool):
            self.err('BAD_TYPE', f'start.{aid}.visible phải là true/false.', 'Dùng visible: false nếu diễn viên xuất hiện sau (appear).', aid, 0)
        st['visible'] = vis is not False
        h = v.get('heading')
        if h is not None:
            if _is_num(h):
                st['heading'] = float(h)
            else:
                self.err('BAD_TYPE', f'start.{aid}.heading phải là số độ.', 'Dùng heading số (0 = bắc).', aid, 0)
        for hand in HANDS:
            key = _hand_key(hand)
            val = v.get(key)
            if val is None:
                continue
            if not isinstance(val, str) or val not in self.idx.props:
                plist = ', '.join(sorted(self.idx.props)) or '(không có)'
                self.err('UNKNOWN_PROP', f'start.{aid}.{key} = {val!r} không phải prop của set.',
                         f'Dùng prop có trong set: {plist}, hoặc null.', aid, 0)
                continue
            st[key] = val
        if v.get('sitting') is True:
            st['sitting'] = True

    def _start_door(self, did: str, v: dict) -> None:
        d = self.doors[did]
        mx = self._door_max(did)
        if 'open_deg' in v:
            od = v['open_deg']
            if _is_num(od) and 0 <= od <= mx:
                d['open_deg'] = float(od)
            else:
                self.err('DOOR_ANGLE_INVALID', f'start.{did}.open_deg = {od!r} ngoài [0, {mx:g}].',
                         f'Đặt open_deg trong [0, {mx:g}].', did, 0)
        if 'latched' in v:
            if isinstance(v['latched'], bool):
                d['latched'] = v['latched']
            else:
                self.err('BAD_TYPE', f'start.{did}.latched phải là true/false.', 'Sửa kiểu latched.', did, 0)
        if d['latched'] and d['open_deg'] > 0:
            odv = d['open_deg']
            self.err('START_INCONSISTENT', f'start.{did}: cửa vừa chốt vừa mở {odv:g}°.',
                     'Cửa chốt phải có open_deg = 0.', did, 0)

    def _start_prop(self, pid: str, v: dict) -> None:
        pr = self.props[pid]
        if 'lit' in v:
            if isinstance(v['lit'], bool):
                pr['lit'] = v['lit']
            else:
                self.err('BAD_TYPE', f'start.{pid}.lit phải là true/false.', 'Sửa kiểu lit.', pid, 0)
        if 'attached_to' not in v:
            return
        at = v['attached_to']
        if at is None or self._hand_owner(at):
            pr['attached_to'] = at
            return
        if isinstance(at, str) and (at.endswith('.left_hand') or at.endswith('.right_hand')):
            who = at.partition('.')[0]
            self.err('UNKNOWN_ACTOR', f'start.{pid}.attached_to = {at}: diễn viên {who} không có trong cast/start.',
                     'Khai báo diễn viên trong cast và start.', pid, 0)
            return
        prob = self.idx.anchor_problem(at)
        if prob:
            self.err(prob[0], f'start.{pid}.attached_to: {prob[1]}', prob[2], pid, 0)
        else:
            pr['attached_to'] = at

    def _reconcile_start(self, start: dict) -> None:
        for pid, pr in self.props.items():
            own = self._hand_owner(pr['attached_to'])
            if own:
                aid, key = own
                cur = self.actors[aid][key]
                if cur is None:
                    self.actors[aid][key] = pid
                elif cur != pid:
                    self.err('START_INCONSISTENT', f'{pid}.attached_to = {aid}.{key} nhưng {aid}.{key} đang giữ {cur}.',
                             'Sửa start sao cho tay và attached_to khớp nhau.', pid, 0)
        for aid, st in self.actors.items():
            for hand in HANDS:
                key = _hand_key(hand)
                pid = st[key]
                if pid is None or pid not in self.props:
                    continue
                want = f'{aid}.{key}'
                at = self.props[pid]['attached_to']
                if at == want:
                    continue
                explicit = isinstance(start.get(pid), dict) and 'attached_to' in start[pid]
                if explicit or self._hand_owner(at):
                    self.err('START_INCONSISTENT', f'{aid} cầm {pid} ở {key} nhưng {pid}.attached_to = {at}.',
                             f'Đặt start.{pid}.attached_to = {want} hoặc bỏ {pid} khỏi tay {aid}.', aid, 0)
                else:
                    self.props[pid]['attached_to'] = want

    # -------------------------------------------------------------- 3. events
    def check_events(self) -> None:
        evs = self.perf.get('events')
        if not isinstance(evs, list):
            return
        for i, ev in enumerate(evs):
            if not isinstance(ev, dict):
                self.err('BAD_TYPE', f'events[{i}] phải là object.', 'Mỗi sự kiện là object có frames, actor, action.', f'events[{i}]')
                continue
            parsed = self._check_event(i, ev)
            if parsed:
                self.events.append(parsed)
        self._check_overlaps()

    def _check_event(self, i: int, ev: dict):
        action, actor, fr = ev.get('action'), ev.get('actor'), ev.get('frames')
        obj = actor if isinstance(actor, str) else f'events[{i}]'
        a = b = None
        ok = True
        if isinstance(fr, list) and len(fr) == 2 and all(_is_int(x) for x in fr):
            a, b = fr
            lim = self.duration
            if a < 0 or a >= b or (lim is not None and b > lim):
                lims = '?' if lim is None else str(lim)
                self.err('EVENT_FRAMES_INVALID',
                         f'events[{i}] ({action}) có frames {_dump(fr)} không hợp lệ: cần 0 ≤ đầu < cuối ≤ {lims}.',
                         f'Sửa frames về khung CỤC BỘ trong [0, {lims}]; khung phim = film_frames[0] + cục bộ.',
                         obj, a if a >= 0 else None)
                ok = False
        else:
            self.err('EVENT_FRAMES_INVALID', f'events[{i}] thiếu frames hoặc frames không phải [đầu, cuối] số nguyên.',
                     'Thêm frames: [đầu, cuối] (khung cục bộ, cuối không tính).', obj)
            ok = False
        fl = a if (_is_int(a) and a >= 0) else None
        if not isinstance(action, str) or action not in ACTIONS:
            self.err('UNKNOWN_ACTION', f'Hành động {action!r} (events[{i}]) không được hỗ trợ.',
                     f'Dùng một trong: {ACTION_LIST}.', obj, fl)
            return None
        if not isinstance(actor, str) or actor not in self.actors:
            self.err('UNKNOWN_ACTOR', f'Diễn viên {actor!r} (events[{i}]) không có trong cast hoặc start.',
                     'Khai báo diễn viên trong cast (kèm profile) và vị trí trong start.', obj, fl)
            return None
        req = ', '.join(ACTIONS[action]) or '(không có)'
        for key in ACTIONS[action]:
            if ev.get(key) is None:
                self.err('MISSING_PARAM', f'{action} (events[{i}]) thiếu tham số {key}.',
                         f'Thêm {key}; tham số bắt buộc của {action}: {req}.', actor, fl)
                ok = False
        if action == 'turn_to' and ev.get('target') is None and ev.get('heading') is None:
            self.err('MISSING_PARAM', f'turn_to (events[{i}]) cần target hoặc heading.', 'Thêm target (neo/ID) hoặc heading (độ).', actor, fl)
            ok = False
        if action == 'say' and not (isinstance(ev.get('line_id'), str) or isinstance(ev.get('text'), str)):
            self.err('MISSING_PARAM', f'say (events[{i}]) cần line_id hoặc text.', 'Thêm line_id (thoại trong kịch bản) hoặc text.', actor, fl)
            ok = False
        if not ok:
            return None
        if not self._check_refs(i, ev, action, actor, fl):
            return None
        return (a, b, i, ev)

    def _target_problem(self, t: Any) -> tuple[str, str, str] | None:
        if not isinstance(t, str) or not t:
            return ('BAD_TYPE', f'mục tiêu {t!r} phải là chuỗi.', 'Dùng ID đối tượng/diễn viên hoặc neo ID.tên.')
        if t in self.idx.objects or t in self.idx.props or t in self.actors:
            return None
        if '.' in t:
            return self.idx.anchor_problem(t)
        return ('UNKNOWN_OBJECT', f'mục tiêu {t} không có trong set, props hay cast.', 'Kiểm tra objects[].id, props[].id hoặc cast.')

    def _check_refs(self, i: int, ev: dict, action: str, actor: str, fl) -> bool:
        problems: list[tuple[str, str, str]] = []

        def need_anchor(ref, what):
            prob = self.idx.anchor_problem(ref)
            if prob:
                problems.append((prob[0], f'{what}: {prob[1]}', prob[2]))

        def need_hand():
            h = ev.get('hand')
            if not isinstance(h, str) or h not in HANDS:
                problems.append(('BAD_HAND', f'tay {h!r} không hợp lệ.', 'Dùng hand: left hoặc right.'))

        def need_prop():
            pid = ev.get('prop')
            if not isinstance(pid, str) or pid not in self.idx.props:
                plist = ', '.join(sorted(self.idx.props)) or '(không có)'
                problems.append(('UNKNOWN_PROP', f'prop {pid!r} không có trong set.', f'Dùng prop có trong set: {plist}.'))

        if action == 'walk_to':
            need_anchor(ev.get('target'), 'đích')
            via = ev.get('via')
            if via is not None:
                if not isinstance(via, (str, list)):
                    problems.append(('BAD_TYPE', 'via phải là chuỗi hoặc mảng neo.', 'Ví dụ via: [DOOR_01.threshold].'))
                else:
                    for v in ([via] if isinstance(via, str) else via):
                        need_anchor(v, 'via')
            sp = ev.get('speed')
            if sp is not None and not (_is_num(sp) and sp > 0):
                problems.append(('BAD_TYPE', f'speed {sp!r} phải là số dương (m/s).', 'Bỏ speed (mặc định 1.0) hoặc đặt số dương.'))
        elif action in ('turn_to', 'look_at'):
            t = ev.get('target')
            if t is not None:
                prob = self._target_problem(t)
                if prob:
                    problems.append(prob)
            h = ev.get('heading')
            if action == 'turn_to' and h is not None and not _is_num(h):
                problems.append(('BAD_TYPE', f'heading {h!r} phải là số độ.', 'Dùng heading là số (độ, 0 = bắc).'))
        elif action in DOOR_ACTIONS:
            t = ev.get('target')
            if not isinstance(t, str) or t not in self.idx.doors:
                code = 'BAD_TARGET' if isinstance(t, str) and t in self.idx.objects else 'UNKNOWN_OBJECT'
                dlist = ', '.join(sorted(self.idx.doors)) or '(không có)'
                problems.append((code, f'{t!r} không phải cửa của set.', f'Dùng một cửa: {dlist}.'))
            elif action in OPEN_ACTIONS:
                mx = self._door_max(t)
                e = ev.get('end_deg')
                if not (_is_num(e) and 0 < e <= mx):
                    problems.append(('DOOR_ANGLE_INVALID', f'end_deg {e!r} ngoài (0, {mx:g}].',
                                     f'Đặt end_deg trong (0, {mx:g}]; muốn đi qua cần ≥ {DOOR_PASS_MIN_DEG:g}.'))
            need_hand()
        elif action in ('pick', 'place', 'give', 'receive'):
            need_prop()
            need_hand()
            if action == 'place':
                need_anchor(ev.get('target'), 'đích đặt')
            if action in ('give', 'receive'):
                key = 'to' if action == 'give' else 'from'
                o = ev.get(key)
                if not isinstance(o, str) or o not in self.actors or o == actor:
                    problems.append(('UNKNOWN_ACTOR', f'{key} = {o!r} không phải diễn viên khác trong cast/start.',
                                     f'Đặt {key} là mã một diễn viên khác {actor}.'))
        elif action == 'sit':
            t = ev.get('target')
            if not isinstance(t, str) or t not in self.idx.objects:
                problems.append(('UNKNOWN_OBJECT', f'ghế {t!r} không có trong set.', 'Dùng ID ghế, ví dụ CHAIR_01.'))
            elif not str(self.idx.objects[t].get('type', '')).startswith('chair'):
                problems.append(('BAD_TARGET', f'{t} không phải ghế.', 'Dùng đối tượng có type chair_*.'))
        elif action == 'emote' and (ev.get('expr') not in EXPRESSIONS or not (ev.get('amount') is None or (_is_num(ev.get('amount')) and 0 <= ev['amount'] <= 1))):
            problems.append(('BAD_PARAM', f'emote: expr {ev.get("expr")!r} / amount {ev.get("amount")!r} không hợp lệ.',
                             f'expr ∈ {", ".join(EXPRESSIONS)}; amount 0..1 (mặc định 1).'))
        elif action == 'gesture' and not isinstance(ev.get('name'), str):
            problems.append(('BAD_TYPE', 'gesture.name phải là chuỗi.', 'Ví dụ name: nod.'))
        for code, msg, fix in problems:
            self.err(code, f'{action} (events[{i}]) của {actor}: {msg}', fix, actor, fl)
        return not problems

    def _check_overlaps(self) -> None:
        by_actor: dict[str, list] = {}
        for t in self.events:
            if t[3]['action'] not in OVERLAP_OK:
                by_actor.setdefault(t[3]['actor'], []).append(t)
        for actor, lst in by_actor.items():
            lst.sort(key=lambda t: (t[0], t[1], t[2]))
            prev = None
            for cur in lst:
                if prev is not None and cur[0] < prev[1]:
                    pa, ca = prev[3]['action'], cur[3]['action']
                    self.err('EVENT_OVERLAP',
                             f'{actor}: {ca} (events[{cur[2]}], khung {cur[0]}–{cur[1]}) chồng thời gian với {pa} (events[{prev[2]}], khung {prev[0]}–{prev[1]}).',
                             f'Dời {ca} bắt đầu từ khung {prev[1]} hoặc rút ngắn {pa}; chỉ look_at/say/blink/gesture được chồng.',
                             actor, cur[0])
                if prev is None or cur[1] > prev[1]:
                    prev = cur

    # -------------------------------------------------------------- 4. mô phỏng
    def simulate(self) -> None:
        self._pair_gives()
        pending: list[tuple[int, int, Callable[[int], None]]] = []
        seq = 0
        for a, b, i, ev in sorted(self.events, key=lambda t: (t[0], t[1], t[2])):
            self._flush(pending, a)
            for fn in self._apply(a, b, i, ev):
                pending.append((b, seq, fn))
                seq += 1
        self._flush(pending, None)
        for pid, (owner, frm) in self.attach_cur.items():
            if self.duration > frm:
                self.attachments.append(self._att(pid, owner, frm, self.duration))
        self.attachments.sort(key=lambda x: (x['prop'], x['from_frame_local']))
        self.simulated = True
        self.r.end_state = self._snapshot()

    @staticmethod
    def _flush(pending: list, upto) -> None:
        pending.sort(key=lambda t: (t[0], t[1]))
        while pending and (upto is None or pending[0][0] <= upto):
            end, _, fn = pending.pop(0)
            fn(end)

    def _pair_gives(self) -> None:
        gives = [t for t in self.events if t[3]['action'] == 'give']
        recvs = [t for t in self.events if t[3]['action'] == 'receive']
        used: set[int] = set()
        for ga, gb, gi, gev in gives:
            match = None
            for r in recvs:
                ra, rb, ri, rev = r
                if ri in used:
                    continue
                if (rev['actor'] == gev['to'] and rev['from'] == gev['actor'] and rev['prop'] == gev['prop']
                        and ra < gb and ga < rb):
                    match = r
                    break
            if match is None:
                gact, gto, gp = gev['actor'], gev['to'], gev['prop']
                self.err('GIVE_UNPAIRED', f'{gact} give {gp} cho {gto} (events[{gi}]) nhưng không có receive tương ứng chồng thời gian.',
                         f'Thêm receive của {gto} với from = {gact}, prop = {gp}, frames chồng [{ga}, {gb}).', gact, ga)
            else:
                used.add(match[2])
                self.give_pairs[gi] = match
        for ra, rb, ri, rev in recvs:
            if ri not in used:
                ract, rfrom, rp = rev['actor'], rev['from'], rev['prop']
                self.err('RECEIVE_UNPAIRED', f'{ract} receive {rp} từ {rfrom} (events[{ri}]) nhưng không có give tương ứng.',
                         f'Thêm give của {rfrom} với to = {ract}, prop = {rp}, frames chồng [{ra}, {rb}).', ract, ra)

    def _att(self, pid, owner, a, b) -> dict:
        return {'prop': pid, 'owner': owner, 'from_frame_local': a, 'to_frame_local': b,
                'from_frame_film': self._ff(a), 'to_frame_film': self._ff(b)}

    def _attach(self, pid, owner, f, i, act) -> None:
        prev = self.attach_cur.get(pid)
        if prev is not None and f > prev[1]:
            self.attachments.append(self._att(pid, prev[0], prev[1], f))
        self.attach_cur[pid] = (owner, f)
        self.props[pid]['attached_to'] = owner
        self._tl(f, pid, {'attached_to': owner}, i, act)

    def _door_key(self, did, f, cause, i) -> None:
        d = self.doors[did]
        self.door_keys.setdefault(did, []).append({'frame_local': f, 'frame_film': self._ff(f), 'open_deg': d['open_deg'],
                                                   'latched': d['latched'], 'cause': cause, 'event': i})
        if not cause.endswith(':start'):
            self._tl(f, did, {'open_deg': d['open_deg'], 'latched': d['latched']}, i, cause)

    def _static_pos(self, t: Any) -> list[float] | None:
        if not isinstance(t, str):
            return None
        return self.idx.anchor_pos(t) or self.idx.object_pos(t)

    def _prop_pos(self, pid: str) -> list[float] | None:
        at = self.props[pid]['attached_to']
        own = self._hand_owner(at)
        if own:
            return self.actors[own[0]]['pos']
        return self.idx.anchor_pos(at)

    def _target_pos(self, t: Any) -> list[float] | None:
        pos = self._static_pos(t)
        if pos:
            return pos
        if isinstance(t, str) and t in self.actors:
            return self.actors[t]['pos']
        if isinstance(t, str) and t in self.props:
            return self._prop_pos(t)
        return None

    def _reach(self, aid, pos, what, i, a, limit=REACH_M) -> None:
        st = self.actors[aid]
        if st['pos'] and pos:
            d = _dist2d(st['pos'], pos)
            if d > limit:
                self.warn('OUT_OF_REACH', f'{aid} đứng cách {what} {d:.2f} m (> {limit:g} m) khi bắt đầu events[{i}].',
                          f'Thêm walk_to tới gần {what} kết thúc trước khung {a}.', aid, a)

    def _apply(self, a, b, i, ev) -> list[Callable[[int], None]]:
        act, aid = ev['action'], ev['actor']
        st = self.actors[aid]
        if not st.get('visible', True) and act not in ('appear', 'disappear', 'say', 'blink', 'look_at'):
            self.warn('ACTOR_HIDDEN_ACTING', f'{aid} đang ẩn mà {act} tại khung {a}.',
                      f'Thêm appear {aid} trước khung {a} nếu khán giả cần thấy hành động này.', aid, a)
        if act == 'walk_to':
            return self._do_walk(a, b, i, ev, st)
        if act in DOOR_ACTIONS:
            return self._do_door(a, i, ev, st)
        if act in ('pick', 'place', 'give'):
            return self._do_prop(a, i, ev, st)
        if act == 'turn_to':
            h = ev.get('heading')
            if not _is_num(h):
                tp = self._target_pos(ev.get('target'))
                h = _heading_of(st['pos'], tp) if (st['pos'] and tp) else None
            self.event_extra[i] = {'heading_resolved': h}

            def eff_turn(f):
                if h is not None:
                    st['heading'] = float(h)
                    self._tl(f, aid, {'heading': float(h)}, i, act)
            return [eff_turn]
        if act == 'look_at':
            tp = self._static_pos(ev.get('target'))
            if tp:
                self.event_extra[i] = {'target_pos': tp}
            return []
        if act == 'sit':
            tgt = ev['target']
            self._reach(aid, self.idx.object_pos(tgt), tgt, i, a)
            if st['sitting']:
                self.warn('ACTOR_ALREADY_SITTING', f'{aid} đã ngồi trước khung {a}.', 'Thêm stand_up hoặc bỏ sit thừa.', aid, a)

            def eff_sit(f):
                st['sitting'] = True
                self._tl(f, aid, {'sitting': True, 'seat': tgt}, i, act)
            return [eff_sit]
        if act in ('appear', 'disappear'):
            want = act == 'appear'
            if st.get('visible', True) == want:
                self.warn('VISIBILITY_NO_CHANGE', f'{aid} {act} tại khung {a} nhưng đã {"hiện" if want else "ẩn"} sẵn.',
                          f'Bỏ {act} thừa hoặc đặt start.{aid}.visible.', aid, a)
            st['visible'] = want

            def eff_vis(f):
                self._tl(f, aid, {'visible': want}, i, act)
            return [eff_vis]
        if act == 'stand_up':
            if not st['sitting']:
                self.warn('ACTOR_NOT_SITTING', f'{aid} stand_up tại khung {a} nhưng không ngồi.', 'Bỏ stand_up thừa.', aid, a)

            def eff_stand(f):
                st['sitting'] = False
                self._tl(f, aid, {'sitting': False}, i, act)
            return [eff_stand]
        return []

    def _do_walk(self, a, b, i, ev, st) -> list:
        aid = ev['actor']
        if st['sitting']:
            self.err('ACTOR_SITTING', f'{aid} đang ngồi mà walk_to (events[{i}]) tại khung {a}.', 'Thêm stand_up trước khi đi.', aid, a)
        via = _norm_via(ev.get('via'))
        target = ev['target']
        tpos = self.idx.anchor_pos(target)
        pts = [self.idx.anchor_pos(v) for v in via] + [tpos]
        path = ([st['pos']] if st['pos'] else []) + [q for q in pts if q]
        if st['pos'] is None:
            self.warn('ACTOR_NO_POSITION', f'{aid} chưa có vị trí đầu; không kiểm được đoạn đầu của walk_to (events[{i}]).',
                      f'Đặt start.{aid}.anchor.', aid, a)
        need: dict[str, str] = {}
        for v in via:
            oid, _, name = v.partition('.')
            if oid in self.idx.doors and name == 'threshold':
                need.setdefault(oid, f'via {v}')
        for p, q in zip(path, path[1:]):
            for hid, did, x, y in self.idx.wall_crossings(p, q):
                if did is None:
                    self.err('WALK_THROUGH_WALL', f'walk_to (events[{i}]) của {aid} cắt tường trước {hid} tại x={x:.2f}, y={y:.2f}, ngoài khung cửa.',
                             'Thêm via qua ngưỡng cửa (ví dụ DOOR_01.threshold) hoặc đổi đích.', aid, a)
                else:
                    need.setdefault(did, f'đường đi cắt mặt phẳng cửa tại x={x:.2f}')
        for did, why in need.items():
            d = self.doors[did]
            od = d['open_deg']
            if d['latched']:
                self.err('DOOR_LATCHED_PASS', f'{aid} đi qua {did} ({why}) tại khung {a} khi cửa còn chốt (open_deg={od:g}).',
                         f'Thêm unlatch rồi push_open {did} (end_deg ≥ {DOOR_PASS_MIN_DEG:g}) kết thúc trước hoặc đúng khung {a}.', did, a)
            elif od < DOOR_PASS_MIN_DEG:
                self.err('DOOR_NOT_OPEN_PASS', f'{aid} đi qua {did} ({why}) tại khung {a} khi cửa chỉ mở {od:g}° (< {DOOR_PASS_MIN_DEG:g}°).',
                         f'push_open {did} với end_deg ≥ {DOOR_PASS_MIN_DEG:g}, kết thúc trước khung {a}.', did, a)
        for ob in self.idx.no_step:
            c = _vec3(ob['center'])
            rad = float(ob['no_step_radius'])
            oid = ob['id']
            for p, q in zip(path, path[1:]):
                if _seg_point_dist2d(p, q, c) < rad:
                    self.warn('WALK_NO_STEP_ZONE', f'walk_to (events[{i}]) của {aid} đi vào vùng cấm bước quanh {oid} (bán kính {rad:g} m).',
                              f'Thêm via vòng qua {oid}.', aid, a)
                    break
        length = sum(_dist2d(p, q) for p, q in zip(path, path[1:]))
        secs = (b - a) / self.fps
        nominal = float(ev['speed']) if _is_num(ev.get('speed')) else 1.0
        if secs > 0 and length > 0:
            spd = length / secs
            if spd > MAX_WALK_SPEED or spd > nominal * 1.5:
                need_frames = math.ceil(length / nominal * self.fps)
                self.warn('WALK_TOO_FAST', f'walk_to (events[{i}]) của {aid}: {length:.2f} m trong {secs:.2f} s = {spd:.2f} m/s (danh định {nominal:g} m/s).',
                          f'Kéo dài lên khoảng {need_frames} khung hoặc tăng speed.', aid, a)
        heading = None
        for p, q in zip(path, path[1:]):
            h = _heading_of(p, q)
            if h is not None:
                heading = h
        self.event_extra[i] = {'via': via, 'path': [list(p) for p in path], 'target_pos': tpos, 'length_m': round(length, 3)}

        def eff(f):
            st['anchor'] = target
            if tpos:
                st['pos'] = list(tpos)
            if heading is not None:
                st['heading'] = heading
            self._tl(f, aid, {'anchor': target, 'pos': tpos, 'heading': st['heading']}, i, 'walk_to')
        return [eff]

    def _do_door(self, a, i, ev, st) -> list:
        act, aid, did, hand = ev['action'], ev['actor'], ev['target'], ev['hand']
        hk = _hand_key(hand)
        d = self.doors[did]
        if st[hk] is not None:
            held = st[hk]
            self.err('HAND_BUSY', f'{aid} {act} {did} bằng tay {hand} tại khung {a} nhưng tay đang cầm {held}.',
                     f'Dùng tay còn lại, hoặc place/give {held} trước khung {a}.', aid, a)
        self._reach(aid, _vec3(self.idx.doors[did].get('threshold')), did, i, a)
        if act == 'unlatch':
            if not d['latched']:
                self.err('DOOR_NOT_LATCHED', f'{aid} unlatch {did} tại khung {a} nhưng cửa đang không chốt.',
                         'Bỏ unlatch, hoặc sửa start/latch trước đó.', did, a)

            def eff(f):
                d['latched'] = False
                self._door_key(did, f, act, i)
        elif act == 'latch':
            if d['open_deg'] > 0:
                od = d['open_deg']
                self.err('DOOR_LATCH_OPEN', f'{aid} latch {did} tại khung {a} khi cửa đang mở {od:g}°.',
                         f'Thêm close {did} kết thúc trước khung {a}.', did, a)
            elif d['latched']:
                self.warn('DOOR_ALREADY_LATCHED', f'{did} đã chốt sẵn tại khung {a}.', 'Bỏ sự kiện latch thừa.', did, a)

            def eff(f):
                d['latched'] = True
                self._door_key(did, f, act, i)
        elif act in OPEN_ACTIONS:
            blocked = d['latched']
            end_deg = float(ev['end_deg'])
            if blocked:
                self.err('DOOR_PUSH_LATCHED', f'Mở cửa khi còn chốt: {aid} {act} {did} tại khung {a}.',
                         f'Thêm unlatch {did} (tay rảnh) kết thúc trước hoặc đúng khung {a}.', did, a)
            elif end_deg <= d['open_deg']:
                od = d['open_deg']
                self.warn('DOOR_NO_CHANGE', f'{act} {did} tới {end_deg:g}° nhưng cửa đã mở {od:g}°.', 'Tăng end_deg hoặc bỏ sự kiện.', did, a)
            self._door_key(did, a, act + ':start', i)

            def eff(f):
                if not blocked:
                    d['open_deg'] = end_deg
                self._door_key(did, f, act, i)
        else:
            if d['open_deg'] <= 0:
                self.warn('DOOR_NO_CHANGE', f'close {did} tại khung {a} nhưng cửa đã đóng.', 'Bỏ sự kiện close thừa.', did, a)
            self._door_key(did, a, act + ':start', i)

            def eff(f):
                d['open_deg'] = 0.0
                self._door_key(did, f, act, i)
        return [eff]

    def _holds(self, aid, hk, pid, act, a) -> bool:
        st = self.actors[aid]
        if st[hk] == pid:
            return True
        held, at = st[hk], self.props[pid]['attached_to']
        since = self.placed.get(pid)
        if since is not None and self._hand_owner(at) is None:
            self.err(self._still_owned_code(pid),
                     f'{aid} {act} {pid} tại khung {a} nhưng {pid} đã được đặt ở {at} từ khung {since}; tay {hk} không còn giữ nó.',
                     f'Thêm pick {pid} trước khung {a}, hoặc bỏ {act}; kiểm lại expect_end.', pid, a)
        else:
            self.err('PROP_NOT_IN_HAND', f'{aid} {act} {pid} tại khung {a} nhưng {hk} đang giữ {held} ({pid} đang ở {at}).',
                     f'Đổi hand cho đúng, hoặc pick {pid} bằng tay này trước khung {a}.', pid, a)
        return False

    def _do_prop(self, a, i, ev, st) -> list:
        act, aid, pid, hand = ev['action'], ev['actor'], ev['prop'], ev['hand']
        hk = _hand_key(hand)
        if act == 'pick':
            ok = True
            if st[hk] is not None:
                held = st[hk]
                self.err('HAND_BUSY', f'{aid} pick {pid} bằng tay {hand} tại khung {a} nhưng tay đang cầm {held}.',
                         f'Dùng tay còn lại hoặc place/give {held} trước khung {a}.', aid, a)
                ok = False
            own = self._hand_owner(self.props[pid]['attached_to'])
            if own:
                holder = f'{own[0]}.{own[1]}'
                self.err('PROP_IN_OTHER_HAND', f'{aid} pick {pid} tại khung {a} nhưng {pid} đang ở {holder}.',
                         f'Dùng give/receive, hoặc để {own[0]} place {pid} trước.', pid, a)
                ok = False
            self._reach(aid, self._prop_pos(pid), pid, i, a)
            if not ok:
                return []
            owner = f'{aid}.{hk}'

            def eff_pick(f):
                st[hk] = pid
                self.placed.pop(pid, None)
                self._attach(pid, owner, f, i, act)
            return [eff_pick]
        if act == 'place':
            tgt = ev['target']
            ok = self._holds(aid, hk, pid, act, a)
            self._reach(aid, self.idx.anchor_pos(tgt), tgt, i, a)
            if not ok:
                return []

            def eff_place(f):
                st[hk] = None
                self.placed[pid] = f
                self._attach(pid, tgt, f, i, act)
            return [eff_place]
        ok = self._holds(aid, hk, pid, act, a)
        pair = self.give_pairs.get(i)
        if pair is None:
            return []
        rev = pair[3]
        rid, rhk = rev['actor'], _hand_key(rev['hand'])
        rst = self.actors[rid]
        if rst[rhk] is not None:
            held = rst[rhk]
            self.err('HAND_BUSY', f'{rid} nhận {pid} bằng {rhk} tại khung {a} nhưng tay đang cầm {held}.',
                     f'Đổi hand của receive hoặc để {rid} đặt {held} xuống trước khung {a}.', rid, a)
            ok = False
        self._reach(aid, rst['pos'], rid, i, a, limit=2 * REACH_M)
        if not ok:
            return []
        owner = f'{rid}.{rhk}'

        def eff_give(f):
            st[hk] = None
            rst[rhk] = pid
            self.placed.pop(pid, None)
            self._attach(pid, owner, f, i, act)
        return [eff_give]

    # -------------------------------------------------------------- 5. expect_end
    def _mismatch_code(self, key, fld, val) -> str:
        if key in self.actors and fld.endswith('_hand') and isinstance(val, str) and val in self.props:
            if self._hand_owner(self.props[val]['attached_to']) is None:
                return self._still_owned_code(val)
        if key in self.props and fld == 'attached_to' and self._hand_owner(val) \
                and self._hand_owner(self.props[key]['attached_to']) is None:
            return self._still_owned_code(key)
        return 'EXPECT_END_MISMATCH'

    def check_expect_end(self) -> None:
        exp = self.perf.get('expect_end')
        if exp is None:
            self.warn('EXPECT_END_MISSING', 'Thiếu expect_end; không đối chiếu được trạng thái cuối.', 'Thêm expect_end cho cửa, prop và tay diễn viên.', 'expect_end')
            return
        if not isinstance(exp, dict) or not self.simulated:
            return
        end = self.duration
        for key, want in exp.items():
            if not isinstance(want, dict):
                self.err('BAD_TYPE', f'expect_end.{key} phải là object.', f'Sửa expect_end.{key}.', key, end)
                continue
            if key in self.actors:
                actual = self.actors[key]
            elif key in self.doors:
                actual = self.doors[key]
            elif key in self.props:
                actual = self.props[key]
            else:
                self.err('EXPECT_END_UNKNOWN', f'expect_end.{key}: không phải diễn viên, cửa hay prop được mô phỏng.', 'Bỏ khóa này hoặc sửa tên.', key, end)
                continue
            for fld, val in want.items():
                if fld not in actual:
                    avail = ', '.join(actual)
                    self.err('EXPECT_END_UNKNOWN', f'expect_end.{key}.{fld} không phải trường trạng thái (có: {avail}).', 'Bỏ hoặc đổi tên trường.', key, end)
                    continue
                got = actual[fld]
                if _same(got, val):
                    continue
                code = self._mismatch_code(key, fld, val)
                gs, vs = _dump(got), _dump(val)
                msg = f'expect_end.{key}.{fld} = {vs} nhưng mô phỏng cuối cho {gs}.'
                if code != 'EXPECT_END_MISMATCH':
                    pid = val if key in self.actors else key
                    at = self.props[pid]['attached_to']
                    since = self.placed.get(pid)
                    since_txt = f' từ khung {since}' if since is not None else ''
                    msg += f' {pid} đã nằm ở {at}{since_txt} nhưng kịch bản vẫn coi như còn trong tay.'
                    fix = f'Sửa expect_end: {pid}.attached_to = {at} và tay tương ứng = null; hoặc thêm pick {pid} sau khi đặt.'
                else:
                    fix = f'Sửa expect_end.{key}.{fld} thành {gs}, hoặc sửa events để đạt {vs}.'
                self.err(code, msg, fix, key, end)

    # -------------------------------------------------------------- 6. camera
    def check_cameras(self) -> None:
        p = self.perf
        cams, edit = p.get('cameras'), p.get('edit_camera')
        names: list[str] = []
        if cams is None:
            self.warn('CAMERA_NONE', 'Lần diễn không khai báo cameras.', 'Thêm cameras và edit_camera.', 'cameras')
        elif isinstance(cams, list):
            for j, c in enumerate(cams):
                if isinstance(c, str) and c:
                    names.append(c)
                else:
                    self.err('BAD_TYPE', f'cameras[{j}] phải là tên máy (chuỗi).', 'Sửa danh sách cameras.', 'cameras')
            if names:
                self.warn('CAMERA_EXTERNAL', 'cameras là danh sách tên; key máy ở tệp riêng, chưa kiểm tại đây.', 'Chạy kiểm tra tệp cameras tương ứng.', 'cameras')
        elif isinstance(cams, dict):
            for name, cam in cams.items():
                names.append(name)
                self._check_camera(name, cam)
        if edit is not None and edit not in names:
            avail = ', '.join(names) or '(không có)'
            self.err('EDIT_CAMERA_UNKNOWN', f'edit_camera {edit!r} không nằm trong cameras.', f'Chọn một máy: {avail}.', 'edit_camera')
        elif edit is None and names:
            self.warn('EDIT_CAMERA_MISSING', 'Thiếu edit_camera.', 'Đặt edit_camera là một máy trong cameras.', 'edit_camera')

    def _cam_point(self, name, j, fld, v, fr) -> list[float] | None:
        if isinstance(v, str):
            pos = self.idx.anchor_pos(v)
            if pos is None:
                prob = self.idx.anchor_problem(v)
                detail = prob[1] if prob else ''
                fix = prob[2] if prob else 'Dùng neo dạng ID.tên có trong set.'
                self.err('CAMERA_ANCHOR_MISSING', f'Máy tham chiếu điểm không tồn tại: {name}.keys[{j}].{fld} = {v}. {detail}', fix, name, fr)
            return pos
        if isinstance(v, dict) and 'anchor' in v:
            base = self._cam_point(name, j, fld, v['anchor'], fr)
            off = _vec3(v.get('offset', [0, 0, 0]))
            if base is None:
                return None
            if off is None:
                self.err('CAMERA_KEY_INVALID', f'{name}.keys[{j}].{fld}.offset phải là mảng 3 số.', 'Sửa offset.', name, fr)
                return None
            return [base[n] + off[n] for n in range(3)]
        if isinstance(v, list) and len(v) == 3 and all(_is_num(x) for x in v):
            return [float(x) for x in v]
        self.err('CAMERA_KEY_INVALID', f'{name}.keys[{j}].{fld} phải là mảng 3 số hoặc tên neo.', 'Dùng [x, y, z] (m, hệ set) hoặc neo ID.tên.', name, fr)
        return None

    def _check_camera(self, name, cam) -> None:
        keys = cam if isinstance(cam, list) else (cam.get('keys') if isinstance(cam, dict) else None)
        if not isinstance(keys, list) or not keys:
            self.err('CAMERA_KEY_INVALID', f'Máy {name} không có key nào.', 'Khai báo keys: [{frame, pos, look}, ...].', name)
            return
        out = []
        prev = None
        for j, k in enumerate(keys):
            if not isinstance(k, dict):
                self.err('CAMERA_KEY_INVALID', f'{name}.keys[{j}] phải là object.', 'Mỗi key có frame, pos, look.', name)
                continue
            fr = k.get('frame', 0 if j == 0 else None)
            frv = fr if _is_int(fr) else None
            if frv is None or frv < 0 or (self.duration is not None and frv > self.duration):
                self.err('CAMERA_KEY_INVALID', f'{name}.keys[{j}].frame = {fr!r} ngoài [0, {self.duration}].', 'Dùng khung cục bộ của lần diễn.', name)
                frv = None
            elif prev is not None and frv <= prev:
                self.err('CAMERA_KEY_INVALID', f'{name}.keys[{j}].frame = {frv} không tăng (trước đó {prev}).', 'Sắp key theo khung tăng dần.', name, frv)
            if frv is not None:
                prev = frv
            res: dict = {'frame_local': frv, 'frame_film': self._ff(frv)}
            for fld in ('pos', 'look'):
                if fld not in k:
                    self.err('MISSING_KEY', f'{name}.keys[{j}] thiếu {fld}.', f'Thêm {fld}: [x, y, z] hoặc neo ID.tên.', name, frv)
                    continue
                res[fld] = self._cam_point(name, j, fld, k[fld], frv)
                if isinstance(k[fld], (str, dict)):
                    res[fld + '_ref'] = copy.deepcopy(k[fld])
            fov = k.get('fov')
            if fov is not None and not (_is_num(fov) and 5 <= fov <= 150):
                self.warn('CAMERA_FOV', f'{name}.keys[{j}].fov = {fov!r} bất thường.', 'Dùng fov 5–150 độ.', name, frv)
            pos = res.get('pos')
            if pos and self.idx.bmin and self.idx.bmax:
                if any(pos[n] < self.idx.bmin[n] or pos[n] > self.idx.bmax[n] for n in range(3)):
                    self.warn('CAMERA_OUT_OF_BOUNDS', f'{name}.keys[{j}].pos {_dump(pos)} nằm ngoài bounds của set.', 'Đưa máy vào trong bounds.', name, frv)
            for kk, vv in k.items():
                if kk not in ('frame', 'pos', 'look') and kk not in res:
                    res[kk] = copy.deepcopy(vv)
            out.append(res)
        self.cams[name] = out

    # -------------------------------------------------------------- biên dịch
    def compiled(self) -> dict:
        p = self.perf
        events = []
        for a, b, i, ev in sorted(self.events, key=lambda t: (t[0], t[1], t[2])):
            e = copy.deepcopy(ev)
            e['index'] = i
            e['frames_local'] = [a, b]
            e['frames_film'] = [self._ff(a), self._ff(b)]
            if ev['action'] == 'walk_to':
                e['via'] = _norm_via(ev.get('via'))
            e.update(copy.deepcopy(self.event_extra.get(i, {})))
            if 'target_pos' not in e and isinstance(ev.get('target'), str):
                tp = self._static_pos(ev['target'])
                if tp:
                    e['target_pos'] = tp
            if i in self.give_pairs:
                e['paired_receive'] = self.give_pairs[i][2]
            events.append(e)
        lit = p.get('lighting')
        preset = copy.deepcopy(self.idx.presets.get(lit)) if isinstance(lit, str) else None
        return {
            'schema': COMPILED_SCHEMA,
            'source_schema': SCHEMA,
            'ok': self.r.ok,
            'film_id': self.film_id,
            'scene_id': self.scene_id,
            'performance_id': self.performance_id,
            'set_id': p.get('set_id'),
            'set_version': p.get('set_version'),
            'set_sha256': self.r.set_sha256,
            'fps': self.fps,
            'seed': p.get('seed'),
            'film_frames': copy.deepcopy(p.get('film_frames')),
            'duration_frames': self.duration,
            'lighting': lit,
            'lighting_preset': preset,
            'cast': copy.deepcopy(p.get('cast') or {}),
            'conventions': {
                'frame_range': '[đầu, cuối): đầu tính, cuối không tính',
                'coords': 'hệ set: X đông, Y bắc, Z lên; đổi three.js (x, y, z) → (x, z, -y) chỉ trong world/loader',
                'effects_at': 'khung cuối của hành động',
                'door_pass_min_deg': DOOR_PASS_MIN_DEG,
            },
            'start_state': self.start_state,
            'events': events,
            'attachments': self.attachments,
            'door_states': self.door_keys,
            'world_events': copy.deepcopy(getattr(self, 'world_events', [])),
            'film_props': copy.deepcopy(self.film_props),
            'prop_states': copy.deepcopy(getattr(self, 'prop_states', [])),
            'marks': copy.deepcopy(self.marks),
            'cameras': self.cams,
            'edit_camera': p.get('edit_camera'),
            'end_state': self.r.end_state,
            'timeline': self.r.timeline,
            'warnings': self.r.warnings,
        }


# ------------------------------------------------------------------ API công khai
def validate(perf: dict, set_data: dict) -> Report:
    '''Kiểm tra lần diễn theo set; trả Report(ok, errors, warnings, end_state, timeline).'''
    return _Checker(perf, set_data).run()


def compile_performance(perf: dict, set_data: dict, strict: bool = True) -> dict:
    '''Biên dịch cho công cụ JS. strict=True: ném PerformanceError nếu còn lỗi.'''
    ch = _Checker(perf, set_data)
    rep = ch.run()
    if strict and not rep.ok:
        raise PerformanceError(rep)
    return ch.compiled()


def format_report(rep: Report, perf: Any = None) -> str:
    p = perf if isinstance(perf, dict) else {}
    fid, sid, pid = p.get('film_id', '?'), p.get('scene_id', '?'), p.get('performance_id', '?')
    lines = [f'Lần diễn {fid} / {sid} / {pid}', f'set sha256: {rep.set_sha256}']
    for tag, items in (('LỖI', rep.errors), ('CẢNH BÁO', rep.warnings)):
        for it in items:
            fl, ff = it.get('frame_local'), it.get('frame_film')
            where = '' if fl is None else f' @khung {fl} (phim {ff})'
            code, obj, msg, fix = it['code'], it.get('object'), it['message'], it['fix']
            lines.append(f'[{tag}] {code}{where} [{obj}]: {msg}')
            lines.append(f'        → Sửa: {fix}')
    ne, nw = len(rep.errors), len(rep.warnings)
    head = 'KẾT QUẢ: ĐẠT' if rep.ok else 'KẾT QUẢ: KHÔNG ĐẠT'
    lines.append(f'{head} ({ne} lỗi, {nw} cảnh báo)')
    return NL.join(lines)


def _default_set_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.normpath(os.path.join(here, '..', '..', '..', 'sets', 'STUDIO-01', 'set.json'))
    return repo if os.path.exists(repo) else os.path.join('sets', 'STUDIO-01', 'set.json')


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog='performance.py', description='Kiểm tra / biên dịch lần diễn (studio.performance/1).')
    sub = ap.add_subparsers(dest='cmd', required=True)
    pc = sub.add_parser('check', help='kiểm tra lần diễn, in báo cáo tiếng Việt')
    pc.add_argument('perf')
    pc.add_argument('--set', dest='set_path', default=None)
    pc.add_argument('--json', action='store_true', help='in báo cáo dạng JSON')
    pk = sub.add_parser('compile', help='biên dịch lần diễn cho công cụ JS')
    pk.add_argument('perf')
    pk.add_argument('-o', '--out', required=True)
    pk.add_argument('--set', dest='set_path', default=None)
    args = ap.parse_args(argv)
    try:
        set_data = load_set(args.set_path or _default_set_path())
        perf = load_performance(args.perf)
    except (OSError, ValueError, RecursionError) as exc:
        print(f'LỖI đọc dữ liệu: {exc}', file=sys.stderr)
        return 1
    if args.cmd == 'check':
        rep = validate(perf, set_data)
        if args.json:
            print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(format_report(rep, perf))
        return 0 if rep.ok else 1
    try:
        out = compile_performance(perf, set_data)
    except PerformanceError as exc:
        print(format_report(exc.report, perf))
        print('Không ghi tệp biên dịch vì còn lỗi.', file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
        fh.write(NL)
    ne, nw = len(out['events']), len(out['warnings'])
    print(f'Đã biên dịch {ne} sự kiện → {args.out} ({nw} cảnh báo).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
