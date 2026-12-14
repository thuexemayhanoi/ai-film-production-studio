"""Regression checks on per-shot cache identity and integrity."""

import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .pipeline import render_cached


class ShotCacheTest(unittest.TestCase):
    def test_only_dependent_assets_invalidate_and_corruption_is_rebuilt(self):
        episode = {"id": "first", "title": "First"}
        shot = {"id": "master", "duration_s": 2, "location": "studio", "motion": "hold",
                "cast": ["iris"], "dialogue": [], "start_s": 0, "end_s": 2}
        library = {"characters": {"iris": {"voice": "slt"}, "rowan": {"voice": "rms"}},
                   "locations": {"studio": {}}, "motions": {"hold": {}}}

        def fake_cpu(_shot, _episode, _library, path, _settings):
            path.write_bytes(b"rendered scene")
            return []

        with (tempfile.TemporaryDirectory() as tmp,
              patch("serial_studio.cpu.render_shot", side_effect=fake_cpu) as cpu,
              patch("serial_studio.pipeline.check_shape")):
            folder = Path(tmp)

            def run(profiles, beat=shot):
                return render_cached(episode, beat, profiles, {}, {}, folder, folder, None)

            first = run(library)
            self.assertFalse(first["cache_hit"])
            modified = copy.deepcopy(library)
            modified["characters"]["rowan"]["voice"] = "awb"
            self.assertTrue(run(modified, {**shot, "start_s": 6, "end_s": 8})["cache_hit"])
            modified["characters"]["iris"]["voice"] = "kal"
            self.assertFalse(run(modified)["cache_hit"])
            first["file"].write_bytes(b"incomplete file")
            recovered = run(library)
            self.assertFalse(recovered["cache_hit"])
            self.assertEqual(recovered["sha256"], first["sha256"])
            self.assertEqual(cpu.call_count, 3)
