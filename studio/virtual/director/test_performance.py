'''Kiểm thử performance.py.

Chạy trong studio/virtual/director/:  python3 -m unittest test_performance -v
'''
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import performance as P  # noqa: E402

SET_PATH = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'sets', 'STUDIO-01', 'set.json'))
FIX = os.path.join(HERE, 'fixtures')
FIELDS = ('code', 'film_id', 'scene_id', 'performance_id', 'frame_local', 'frame_film', 'object', 'message', 'fix')


def fixture(name):
    return P.load_performance(os.path.join(FIX, name))


class PerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.set_data = P.load_set(SET_PATH)
        cls.valid = fixture('A04_valid.json')

    def perf(self):
        return copy.deepcopy(self.valid)

    def codes(self, rep):
        return [e['code'] for e in rep.errors]

    def assertHasError(self, rep, code):
        self.assertFalse(rep.ok)
        self.assertIn(code, self.codes(rep), msg=P.format_report(rep))
        for e in rep.errors + rep.warnings:
            for f in FIELDS:
                self.assertIn(f, e)
            self.assertTrue(e['message'])
            self.assertTrue(e['fix'])
            if e['frame_local'] is not None and e['frame_film'] is not None:
                self.assertEqual(e['frame_film'], e['frame_local'] + 456)

    # ---------------------------------------------------------- hợp lệ
    def test_valid_ok(self):
        rep = P.validate(self.perf(), self.set_data)
        self.assertTrue(rep.ok, msg=P.format_report(rep))
        self.assertEqual(rep.errors, [])
        end = rep.end_state
        self.assertIs(end['DOOR_01']['latched'], False)
        self.assertEqual(end['DOOR_01']['open_deg'], 85)
        self.assertEqual(end['LAMP_01']['attached_to'], 'TABLE_01.top_lamp')
        self.assertIsNone(end['MAI']['right_hand'])
        self.assertIsNone(end['MAI']['left_hand'])
        self.assertEqual(end['MAI']['anchor'], 'TABLE_01.stand')
        self.assertTrue(rep.timeline)
        self.assertEqual(len(rep.set_sha256), 64)

    def test_valid_compile(self):
        out = P.compile_performance(self.perf(), self.set_data)
        json.dumps(out, ensure_ascii=False)
        self.assertEqual(out['schema'], P.COMPILED_SCHEMA)
        self.assertEqual(out['events'][0]['frames_film'], [456, 504])
        att = [(a['owner'], a['from_frame_local'], a['to_frame_local']) for a in out['attachments'] if a['prop'] == 'LAMP_01']
        self.assertEqual(att, [('MAI.right_hand', 0, 300), ('TABLE_01.top_lamp', 300, 360)])
        walk = [e for e in out['events'] if e['action'] == 'walk_to'][0]
        self.assertEqual(walk['via'], ['DOOR_01.threshold'])
        self.assertEqual(len(walk['path']), 3)
        keys = out['door_states']['DOOR_01']
        self.assertIs(keys[0]['latched'], True)
        self.assertEqual(keys[-1]['open_deg'], 85)
        self.assertEqual(set(out['cameras']), {'CAM_FOLLOW', 'CAM_INSIDE', 'CAM_SIDE'})
        for cam in out['cameras'].values():
            self.assertTrue(2 <= len(cam) <= 3)
            for k in cam:
                self.assertEqual(len(k['pos']), 3)
                self.assertEqual(len(k['look']), 3)

    def test_schema_version_accepted(self):
        p = self.perf()
        del p['schema']
        p['schema_version'] = 1
        self.assertTrue(P.validate(p, self.set_data).ok)

    # ---------------------------------------------------------- fixture lỗi
    def test_bad_lamp_owned(self):
        self.assertHasError(P.validate(fixture('bad_lamp_owned.json'), self.set_data), 'LAMP_STILL_OWNED')

    def test_bad_door_latched(self):
        self.assertHasError(P.validate(fixture('bad_door_latched.json'), self.set_data), 'DOOR_LATCHED_PASS')

    def test_bad_camera_anchor(self):
        rep = P.validate(fixture('bad_camera_anchor.json'), self.set_data)
        self.assertHasError(rep, 'CAMERA_ANCHOR_MISSING')
        err = [e for e in rep.errors if e['code'] == 'CAMERA_ANCHOR_MISSING'][0]
        self.assertIn('không tồn tại', err['message'])

    def test_bad_unknown_action(self):
        rep = P.validate(fixture('bad_unknown_action.json'), self.set_data)
        self.assertHasError(rep, 'UNKNOWN_ACTION')
        err = [e for e in rep.errors if e['code'] == 'UNKNOWN_ACTION'][0]
        self.assertIn('walk_to', err['fix'])

    # ---------------------------------------------------------- luật khác
    def test_lamp_used_after_place(self):
        p = self.perf()
        p['events'][-1] = {'frames': [300, 360], 'actor': 'MAI', 'action': 'place', 'prop': 'LAMP_01',
                           'target': 'TABLE_01.top_lamp', 'hand': 'right'}
        self.assertHasError(P.validate(p, self.set_data), 'LAMP_STILL_OWNED')

    def test_push_open_latched(self):
        p = self.perf()
        del p['events'][0]
        rep = P.validate(p, self.set_data)
        self.assertHasError(rep, 'DOOR_PUSH_LATCHED')
        self.assertIn('DOOR_LATCHED_PASS', self.codes(rep))
        self.assertIn('EXPECT_END_MISMATCH', self.codes(rep))

    def test_overlap(self):
        p = self.perf()
        p['events'].append({'frames': [200, 250], 'actor': 'MAI', 'action': 'turn_to', 'heading': 90})
        self.assertHasError(P.validate(p, self.set_data), 'EVENT_OVERLAP')

    def test_look_at_may_overlap(self):
        p = self.perf()
        p['events'].append({'frames': [100, 200], 'actor': 'MAI', 'action': 'look_at', 'target': 'TABLE_01'})
        p['events'].append({'frames': [120, 160], 'actor': 'MAI', 'action': 'say', 'text': 'Mẹ ơi?'})
        rep = P.validate(p, self.set_data)
        self.assertTrue(rep.ok, msg=P.format_report(rep))

    def test_event_frames_out_of_range(self):
        p = self.perf()
        p['events'][-1]['frames'] = [300, 400]
        self.assertHasError(P.validate(p, self.set_data), 'EVENT_FRAMES_INVALID')

    def test_set_mismatch(self):
        p = self.perf()
        p['set_version'] = '0.9.0'
        rep = P.validate(p, self.set_data)
        self.assertHasError(rep, 'SET_MISMATCH')
        err = [e for e in rep.errors if e['code'] == 'SET_MISMATCH'][0]
        self.assertIn(rep.set_sha256, err['message'])

    def test_missing_key_and_fps_warning(self):
        p = self.perf()
        del p['performance_id']
        self.assertHasError(P.validate(p, self.set_data), 'MISSING_KEY')
        p = self.perf()
        p['fps'] = 25
        rep = P.validate(p, self.set_data)
        self.assertTrue(rep.ok)
        self.assertIn('FPS_MISMATCH', [w['code'] for w in rep.warnings])

    def test_unknown_anchor(self):
        p = self.perf()
        p['events'][2]['target'] = 'TABLE_01.nowhere'
        self.assertHasError(P.validate(p, self.set_data), 'UNKNOWN_ANCHOR')

    def test_give_receive(self):
        p = self.perf()
        p['cast']['BA'] = {'profile': 'films/BAIDAU_A60/cast/BA.json'}
        p['start']['BA'] = {'anchor': 'TABLE_01.stand', 'heading': 180, 'right_hand': None, 'left_hand': None}
        p['events'][3] = {'frames': [228, 300], 'actor': 'MAI', 'action': 'give', 'prop': 'LAMP_01', 'to': 'BA', 'hand': 'right'}
        p['events'].append({'frames': [228, 300], 'actor': 'BA', 'action': 'receive', 'prop': 'LAMP_01', 'from': 'MAI', 'hand': 'right'})
        p['expect_end']['LAMP_01']['attached_to'] = 'BA.right_hand'
        p['expect_end']['BA'] = {'right_hand': 'LAMP_01'}
        rep = P.validate(p, self.set_data)
        self.assertTrue(rep.ok, msg=P.format_report(rep))
        del p['events'][-1]
        self.assertHasError(P.validate(p, self.set_data), 'GIVE_UNPAIRED')

    def test_compile_raises_on_errors(self):
        with self.assertRaises(P.PerformanceError) as ctx:
            P.compile_performance(fixture('bad_door_latched.json'), self.set_data)
        self.assertIn('DOOR_LATCHED_PASS', ctx.exception.report.codes())

    def test_camera_name_list(self):
        p = self.perf()
        p['cameras'] = ['CAM_FOLLOW', 'CAM_INSIDE']
        rep = P.validate(p, self.set_data)
        self.assertTrue(rep.ok, msg=P.format_report(rep))
        self.assertIn('CAMERA_EXTERNAL', [w['code'] for w in rep.warnings])
        p['edit_camera'] = 'CAM_X'
        self.assertHasError(P.validate(p, self.set_data), 'EDIT_CAMERA_UNKNOWN')

    def test_size_limit(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, 'big.json')
            with open(path, 'wb') as fh:
                fh.write(b' ' * (P.MAX_BYTES + 1))
            with self.assertRaises(ValueError):
                P.load_performance(path)

    # ---------------------------------------------------------- CLI
    def run_cli(self, *args):
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        return subprocess.run([sys.executable, os.path.join(HERE, 'performance.py'), *args],
                              capture_output=True, text=True, encoding='utf-8', env=env)

    def test_cli(self):
        valid = os.path.join(FIX, 'A04_valid.json')
        r = self.run_cli('check', valid, '--set', SET_PATH)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('ĐẠT', r.stdout)
        r = self.run_cli('check', os.path.join(FIX, 'bad_door_latched.json'), '--set', SET_PATH, '--json')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('DOOR_LATCHED_PASS', [e['code'] for e in json.loads(r.stdout)['errors']])
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, 'out', 'A04.json')
            r = self.run_cli('compile', valid, '--set', SET_PATH, '-o', out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(out, encoding='utf-8') as fh:
                self.assertEqual(json.load(fh)['schema'], P.COMPILED_SCHEMA)


if __name__ == '__main__':
    unittest.main()
