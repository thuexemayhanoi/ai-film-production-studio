"""Regression checks for serial continuity, selection and media provenance."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from .plan import PlanError, build_plan


SAMPLE = Path(__file__).parent / "examples" / "a-lamp-for-low-water.json"


class PlanTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.path = self.directory / "project.json"
        self.project = json.loads(SAMPLE.read_text(encoding="utf-8"))

    def compile(self, purpose="pilot"):
        self.path.write_text(json.dumps(self.project), encoding="utf-8")
        return build_plan(self.path, purpose)

    def test_wardrobe_and_story_facts_follow_the_series(self):
        pilot = self.compile()
        first, second = pilot["episodes"]
        self.assertEqual(first["continuity_out"], second["continuity_in"])
        self.assertNotEqual(first["continuity_in"], first["continuity_out"])
        self.assertEqual(second["shots"][0]["start_s"], 0)
        for episode in pilot["episodes"]:
            offsets = [shot["start_s"] for shot in episode["shots"][1:]]
            self.assertEqual(offsets, [shot["end_s"] for shot in episode["shots"][:-1]])

    def test_smoke_uses_continuity_only_from_selected_shots(self):
        pilot = self.compile()
        smoke = self.compile("smoke")
        episode = smoke["episodes"][0]
        source = pilot["episodes"][0]
        self.assertEqual(episode["shots"], source["shots"][:len(episode["shots"])])
        self.assertEqual(episode["duration_s"], episode["shots"][-1]["end_s"])
        self.assertTrue(30 <= episode["duration_s"] <= 60)
        self.assertNotEqual(episode["continuity_out"], source["continuity_out"])
        chapter_shots = [key for chapter in episode["chapters"] for key in chapter["shot_ids"]]
        self.assertEqual(chapter_shots, [shot["id"] for shot in episode["shots"]])

    def test_each_production_episode_has_its_own_duration_gate(self):
        with self.assertRaisesRegex(PlanError, "ep-01 must run"):
            self.compile("production")
        for episode in self.project["episodes"]:
            for chapter in episode["chapters"]:
                for beat in chapter["beats"]:
                    beat["duration_s"] *= 6
        plan = self.compile("production")
        self.assertEqual(len(plan["episodes"]), 2)
        self.assertTrue(all(600 <= episode["duration_s"] <= 3600 for episode in plan["episodes"]))

    def test_rejects_duplicate_shots_and_discontinuous_facts(self):
        first = self.project["episodes"][0]["chapters"][0]["beats"][0]
        duplicate = copy.deepcopy(first)
        self.project["episodes"][1]["chapters"][0]["beats"].append(duplicate)
        with self.assertRaisesRegex(PlanError, "beat.id reuses ID"):
            self.compile()
        self.project["episodes"][1]["chapters"][0]["beats"].pop()
        first["continuity_requires"] = {"tower-key": "lost"}
        with self.assertRaisesRegex(PlanError, "requires 'tower-key'"):
            self.compile()

    def test_rejects_overlapping_planned_dialogue(self):
        beat = self.project["episodes"][0]["chapters"][0]["beats"][0]
        beat["dialogue"] = [
            {"at_s": 0, "duration_s": 4, "who": "iris", "text": "Stay at the steps."},
            {"at_s": 3, "who": "rowan", "text": "I will."},
        ]
        with self.assertRaisesRegex(PlanError, "overlaps planned dialogue"):
            self.compile()

    def test_library_can_be_reused_from_project_relative_json(self):
        value = self.project["library"]
        (self.directory / "library.json").write_text(json.dumps(value), encoding="utf-8")
        self.project["library"] = "library.json"
        self.assertEqual(self.compile()["library"], value)

    def test_external_clip_requires_rights_and_contained_path(self):
        beat = self.project["episodes"][0]["chapters"][0]["beats"][0]
        clip = {"path": "shot.mp4", "sha256": "a" * 64, "source": "test", "license": "CC0-1.0"}
        beat["external_clip"] = clip
        with self.assertRaisesRegex(PlanError, "commercial_use"):
            self.compile()
        clip["commercial_use"] = True
        clip["path"] = "../shot.mp4"
        with self.assertRaisesRegex(PlanError, "relative"):
            self.compile()
        clip["path"] = "shot.mp4"
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "shot.mp4"
            target.touch()
            link = self.directory / "shot.mp4"
            link.symlink_to(target)
            with self.assertRaisesRegex(PlanError, "outside the project"):
                self.compile()
            link.unlink()
        (self.directory / "shot.mp4").touch()
        self.assertEqual(self.compile()["episodes"][0]["shots"][0]["external_clip"], clip)


if __name__ == "__main__":
    unittest.main()
