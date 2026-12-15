import copy, json, subprocess, sys, tempfile, unittest
from pathlib import Path
from openpyxl import load_workbook
from growth import analyze, pipeline, ypp

class Growth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.p = p = Path(cls.tmp.name)
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=180x320:r=12','-f','lavfi','-i','sine=f=440','-t','48','-c:v','libx264','-threads','2','-preset','ultrafast','-c:a','aac',str(p/'sample.mp4')],check=True)
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=navy:s=1280x720','-frames:v','1','-threads','1',str(p/'cover.png')],check=True)
        (p/'sample.srt').write_text('1\n00:00:01,000 --> 00:00:04,000\nĐây là dữ liệu mẫu.\n',encoding='utf8')
        cls.cfg={'channel_id':'UC'+'A'*22,'language':'vi','niche':'horror-fixture','style':'2D ink','oauth_alias':'fixture-none','matrix':'private-only.xlsx','playlist_allowlist':['PL_fixture']}
        cls.job=dict(channel_id=cls.cfg['channel_id'],language='vi',topic='Bến đò giả lập',title='Một tiếng gõ dưới sàn | Truyện ma 2D',description='Tình huống hư cấu',rights_reviewed=True,made_for_kids=False,synthetic_disclosure=False,hook='Ai gõ từ dưới sàn?',keyword='truyện ma 2D',intent='entertainment',hashtags=['#TruyệnMa'],research=[{'source':'fixture-B','observed_on':'2026-12-15','fit':1},{'source':'fixture-A','observed_on':'2026-12-15','fit':2}],format='short',cut=dict(parent_video_id='AAAAAAAAAAA',parent_channel_id=cls.cfg['channel_id'],start=12,end=60),video='sample.mp4',thumbnail='cover.png',captions='sample.srt',schedule='2099-12-15T20:00:00+07:00',playlist='PL_fixture',metrics=dict(impressions=1000,views=60,ctr=.04,retention=.25,watch_minutes=20,subscribers_net=1),ypp=dict(public_uploads_90d=3,subs=500,public_hours_12m=3000,qualified_shorts_90d=0))
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_entrypoint(self):
        for name,obj in [('channel',self.cfg),('job',self.job)]:
            (self.p/(name+'.json')).write_text(json.dumps(obj))
        out=self.p/'e2e'
        r=subprocess.run([sys.executable,str(Path(__file__).with_name('growth.py')),'dry-run','--channel',str(self.p/'channel.json'),'--job',str(self.p/'job.json'),'--output',str(out)],capture_output=True,text=True,check=True)
        result=json.loads(r.stdout)
        self.assertEqual(result['mode'],'DRY_RUN')
        self.assertEqual(result['qa']['duration'],48)
        self.assertEqual(result['draft']['scheduled_utc'],'2099-12-15T13:00:00+00:00')
        self.assertEqual(result['draft']['initial_visibility'],'private')
        self.assertEqual(result['research'][0]['source'],'fixture-A')
        self.assertEqual(result['network_calls'],0)
        self.assertIsNone(result['video_id'])
        self.assertIn('30 giây',result['growth_heuristic'])
        self.assertTrue(result['ypp']['early_numeric_only'])
        book=load_workbook(out/'YOUTUBE-GROWTH-MASTER-MATRIX.xlsx')
        self.assertEqual(book['Videos']['D2'].value,self.job['title'])
        self.assertEqual(book['Videos']['R2'].value,.04)
        self.assertEqual(book['Channels']['A2'].value,self.cfg['channel_id'])
    def bad(self,key,val,why):
        j=copy.deepcopy(self.job)
        j[key]=val
        p=self.p/'should-not-exist'
        with self.assertRaisesRegex(ValueError,why): pipeline(self.cfg,j,self.p,p)
        self.assertFalse(p.exists())
    def test_wrong_channel(self): self.bad('channel_id','UC'+'B'*22,'Wrong channel')
    def test_wrong_parent(self): self.bad('cut',dict(self.job['cut'],parent_channel_id='UC'+'B'*22),'Short cut')
    def test_rights_hold(self): self.bad('rights_reviewed',False,'Rights')
    def test_disclosure(self): self.bad('synthetic_disclosure',None,'disclosure')
    def test_playlist(self): self.bad('playlist','other','Playlist')
    def test_schedule(self): self.bad('schedule','2099-01-01T11:00:00','zoned')
    def test_asset_traversal(self): self.bad('video','../outside.mp4','outside')
    def test_research_no_source(self): self.bad('research',[{'fit':3}],'Research')
    def test_missing_analytics(self): self.assertIn('Thiếu',analyze({'impressions':900}))
    def test_ypp_no_guarantee(self):
        self.assertTrue(ypp(self.job['ypp'])['studio_confirmation_required'])
        self.assertFalse(ypp(self.job['ypp'])['ads_numeric_only'])
    def test_cut_short(self):
        from growth import make_short, probe
        out=self.p/'cut.mp4'
        make_short(self.p/'sample.mp4',out,2,45)
        v=probe(out)
        self.assertAlmostEqual(float(v['format']['duration']),45,delta=.1)
        self.assertEqual(v['streams'][0]['height'],1280)
        with self.assertRaisesRegex(ValueError,'New MP4'):
            make_short(self.p/'sample.mp4',out,2,45)
    def test_english_hook(self):
        cfg=dict(self.cfg,language='en')
        job=dict(self.job,language='en',hook='Why do you lose 30 minutes before your first take?')
        r=pipeline(cfg,job,self.p,self.p/'english')
        self.assertIsInstance(r['hook_review']['score'],int)
        self.assertIn('CURIOSITY',r['hook_review']['parts'])
    def test_workbook_no_formula(self):
        from growth import make_matrix
        p=self.p/'formula.xlsx'
        make_matrix(p,[['=1+1']])
        self.assertEqual(load_workbook(p)['Videos']['A2'].data_type,'s')

if __name__=='__main__': unittest.main()
