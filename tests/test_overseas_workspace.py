"""Clean overseas workspace tests; no upstream fixtures or paid services."""
import os, tempfile, unittest
os.environ['JIANZHOU_DATA_DIR']=tempfile.mkdtemp(prefix='overseas-tests-')
os.environ['JIANZHOU_DEMO']='1'
os.environ['JIANZHOU_PORTFOLIO_EMPTY']='1'
from fastapi.testclient import TestClient
from app.main import app
from app.db import execute, query_one

class OverseasTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.context=TestClient(app);cls.client=cls.context.__enter__()
 @classmethod
 def tearDownClass(cls):cls.context.__exit__(None,None,None)
 def test_01_empty_initial_workspace(self):
  for path in ['/api/accounts','/api/benchmarks','/api/radar/signals','/api/creation/projects','/api/localization/versions','/api/growth/timeline','/api/overseas/channels']:
   r=self.client.get(path);self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['data'],[],path)
  boot=self.client.get('/api/localization/bootstrap').json()['data'];self.assertEqual(boot['brand']['name'],'');self.assertEqual(boot['source'],'')
  self.assertEqual(query_one('SELECT COUNT(*) c FROM interview_sessions')['c'],0)
  self.assertEqual(query_one('SELECT COUNT(*) c FROM usage_ledger')['c'],0)
 def test_02_catalog_is_overseas(self):
  r=self.client.get('/api/datasource/status');self.assertEqual(r.status_code,200)
  ids={x['id'] for x in r.json()['data']['platforms']};self.assertEqual(ids,{'instagram','tiktok','facebook','youtube'})
 def test_03_add_ig_account_without_fake_metrics(self):
  r=self.client.post('/api/accounts',json={'platform':'instagram','link':'https://www.instagram.com/my_test_brand/','display_name':'My Test Brand','source_mode':'manual'})
  self.assertEqual(r.status_code,200,r.text);a=r.json()['data']['account'];self.assertFalse(a['followers_available']);self.assertEqual(a['bound_provider'],'manual')
  self.assertEqual(query_one('SELECT COUNT(*) c FROM account_snapshots')['c'],0)
 def test_04_domestic_and_unconfigured_collection_rejected(self):
  self.assertEqual(self.client.post('/api/accounts',json={'platform':'douyin','link':'test','source_mode':'manual'}).status_code,400)
  self.assertEqual(self.client.post('/api/accounts',json={'platform':'instagram','link':'test','source_mode':'provider'}).status_code,400)
  self.assertEqual(self.client.post('/api/accounts',json={'platform':'tiktok','link':'https://www.tiktok.com/@test','source_mode':'provider'}).status_code,400)
 def test_05_add_competitor_manual_no_generated_works(self):
  r=self.client.post('/api/benchmarks',json={'platform':'instagram','link':'https://www.instagram.com/competitor_test/','source_mode':'manual'})
  self.assertEqual(r.status_code,202,r.text);bid=r.json()['data']['bm_id']
  r=self.client.get('/api/benchmarks/'+bid);self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['data']['works'],[])
 def test_06_own_brand_and_overseas_channels(self):
  brand={'name':'My Brand','product':'背包','positioning':'日常通勤','facts':['20L 容量'],'voice':['简洁'],'banned_words':['百分百'],'boundaries':'不虚构保证','audience':'通勤用户'}
  self.assertEqual(self.client.put('/api/localization/brand',json=brand).status_code,200)
  r=self.client.post('/api/localization/generate',json={'expected_mode':'demo','source':'背包拥有20L容量。','markets':['my'],'languages':{'my':'en'},'platform':'Instagram图文','audience':'通勤用户'})
  self.assertEqual(r.status_code,200,r.text);v=r.json()['data']['versions'][0];self.assertNotIn('杯',v['result']['content'])
  pid=v['links']['project_id'];r=self.client.post('/api/overseas/channels',json={'project_id':pid,'channel':'instagram','title':'IG背包内容','content':v['result']['content'],'planned_at':'2026-12-08T10:00'})
  self.assertEqual(r.status_code,200,r.text);did=r.json()['data']['id']
  r=self.client.post('/api/overseas/channels/'+did+'/published',json={'url':'https://www.instagram.com/p/test123/','published_at':'2026-12-08T10:00'})
  self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(self.client.get('/api/overseas/channels').json()['data'][0]['status'],'PUBLISHED')
 def test_07_no_wechat_view_in_main_shell(self):
  html=self.client.get('/').text;self.assertIn('/assets/js/overseas.js',html);self.assertNotIn('/legacy#',html)
  from app.providers import get_llm_provider
  with self.assertRaises(Exception):get_llm_provider().analyze('自己的资料','自己的字幕')

 def test_08_audio_never_returns_upstream_fake_transcript(self):
  from app.providers import get_stt_provider
  with self.assertRaises(Exception):get_stt_provider().transcribe(b'fake audio')

if __name__=='__main__':unittest.main(verbosity=2)
