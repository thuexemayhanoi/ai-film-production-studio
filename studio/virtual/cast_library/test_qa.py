import json
import sys
import unittest
from pathlib import Path
from qa_policy import CRITERIA, GRADES, verdict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hq"))
from morph_math import smoothstep, target


class Tests(unittest.TestCase):
    def test_grades(self):
        review = dict(evidence="sheet.jpg", video_sha256="a"*64, motion_reviewed=True, severity="cosmetic")
        for n in range(1, 11):
            scores = dict.fromkeys(CRITERIA, 10)
            scores["toc"] = n
            self.assertEqual(verdict(scores, review)[0], GRADES.get(n, "FAIL"))
        self.assertEqual(verdict(scores, dict(review, blockers=["clipping"]))[0], "FAIL")
        for sha in ("video", "z"*64, True, "a"*65):
            self.assertEqual(verdict(scores,dict(review, video_sha256=sha))[0], "BLOCKED")
        self.assertEqual(verdict(scores,dict(review, severity="major"))[0], "FAIL")
        for k in review:
            self.assertEqual(verdict(scores, {x:v for x,v in review.items() if x != k})[0], "BLOCKED")
        for v in (None, 11, True, "7"):
            self.assertEqual(verdict(dict(scores, mat=v), review)[0], "BLOCKED")

    def test_cache_refit(self):
        from offline import CORRECTIONS, HQ, correction_current, sha
        self.assertTrue(correction_current("A01", {}))
        for cid, script in CORRECTIONS.items():
            self.assertFalse(correction_current(cid, {}))
            self.assertFalse(correction_current(cid, {"refit":"old"}))
            self.assertTrue(correction_current(cid, {"refit":sha(HQ/script)}))

    def test_mapping(self):
        self.assertEqual(target("chin/a|b", -.3), ("chin/a", .3))
        self.assertEqual(target("chin/a|b", .4), ("chin/b", .4))
        self.assertEqual([smoothstep(3,1,i) for i in range(5)], [1,1,.5,0,0])
        actors = json.loads((HERE/"CAST_REGISTRY.json").read_text())["actors"]
        self.assertEqual(len(set(a["actor_id"] for a in actors)), 50)
        for a in actors:
            for k,v in a["hq"].get("modifiers", {}).items():
                name, n = target(k,v)
                self.assertNotIn("|", name)
                self.assertTrue(0 <= n <= 1)
