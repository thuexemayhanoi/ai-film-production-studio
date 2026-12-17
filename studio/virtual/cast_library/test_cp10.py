"""Audit an assembled CP10 review without Blender or external services."""
import hashlib
import json
from pathlib import Path
import unittest

from qa_policy import CRITERIA, GRADES, verdict


ROOT=Path(__file__).resolve().parent
QA=ROOT/'qa'/'cp10'


def load(path):
    return json.loads(path.read_text())


@unittest.skipUnless(QA.is_dir(), 'Requires the CP10 review bundle')
class CastReview(unittest.TestCase):
    def test_evidence(self):
        actors=load(ROOT/'CAST_REGISTRY.json')['actors']
        self.assertEqual(50,len(set(a['actor_id'] for a in actors)))
        self.assertEqual(50,len(set(a['cast_id'] for a in actors)))
        for n in range(1,11):
            data=load(QA/f'batch_{n:02}.json')
            notes=load(QA/f'notes_{n:02}.json')
            jpg=QA/f'batch_{n:02}.jpg'
            actual=hashlib.sha256(jpg.read_bytes()).hexdigest()
            self.assertEqual(actual,data['sha256'])
            self.assertEqual(actual,notes['reviewed_sha256'])
            self.assertEqual(data['samples'],list(range(67)))
            self.assertEqual(sum(data['frames_per_action'].values()),67)
            self.assertEqual(len(data['actors']),5)
            for actor,item in zip(actors[5*n-5:5*n],data['actors'],strict=True):
                cid=actor['cast_id']
                note=notes['actors'][cid]
                q=actor['qa']
                with self.subTest(cid=cid):
                    for k in ['actor_id','cast_id']:
                        self.assertEqual(actor[k],item[k])
                    self.assertEqual(q['evidence'],str(jpg.relative_to(ROOT.parents[2])))
                    self.assertEqual(q['revision'],'CP10')
                    self.assertEqual(q['sheet_sha256'],actual)
                    self.assertEqual(note['reviewed_frames'],item['frames'])
                    self.assertEqual(item['frames'],67)
                    self.assertEqual(item['flags'],q['blockers'])
                    self.assertEqual(note['observation'],q['defects'][0])
                    self.assertEqual(note['severity'],q['severity'])
                    self.assertEqual(note['scores'],q['scores'])
                    self.assertEqual(set(q['scores']),set(CRITERIA))
                    self.assertEqual(len(item['stages']['still']['hashes']),4)
                    self.assertEqual(item['stages']['motion']['hashes']['motion.mp4'],q['video_sha256'])
                    grade,_=verdict(q['scores'],q)
                    self.assertEqual(q['grade'],grade)
                    self.assertEqual(actor['status']=='QA_PASS',grade in GRADES.values())
                    if actor['status']=='QA_PASS':
                        self.assertGreaterEqual(min(q['scores'].values()),6)
                        mm=item['mm']
                        self.assertGreaterEqual(mm['floor_min'],-3)
                        self.assertTrue(-3<=mm['seat_min']<=10)
                        self.assertLessEqual(mm['switch_max'],3)
                        self.assertLessEqual(mm['ankle_max_step'],20)
                        self.assertLessEqual(mm['touch_min'],10)


if __name__=='__main__':
    unittest.main()
