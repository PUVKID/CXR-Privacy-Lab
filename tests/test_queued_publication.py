import base64,copy,datetime as dt,hashlib,importlib.util,json,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('queued',ROOT/'scripts/queued_publication.py');q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)
class QueueTests(unittest.TestCase):
 def setUp(self):
  self.config={'repository':'PUVKID/ETF-Project','entries':[{'id':'etf-resume','date':'2026-12-03','not_before':'2026-12-03T09:00:00+09:00'}]};self.calendar={'daily_limit':10,'entries':[{'id':'etf-resume','date':'2026-12-03','slot':1,'repository':'PUVKID/ETF-Project'}]};self.now=dt.datetime.fromisoformat('2026-12-03T09:00:00+09:00')
 def due(self,now=None,state=None):return q.due_entries(self.config,self.calendar,state or {'published':{}},now or self.now)
 def test_before_date_waits(self):self.assertEqual(self.due(self.now-dt.timedelta(seconds=1)),[])
 def test_due_exact_time(self):self.assertEqual(len(self.due()),1)
 def test_retry_is_idempotent(self):self.assertEqual(self.due(state={'published':{'etf-resume':{}}}),[])
 def test_completed_yesterday_does_not_block(self):self.assertEqual(self.due(self.now+dt.timedelta(days=1),{'published':{'etf-resume':{}}}),[])
 def test_expired_changes_require_reallocation(self):
  with self.assertRaises(ValueError):self.due(self.now+dt.timedelta(days=1))
 def test_reject_duplicate_slots(self):
  self.calendar['entries'].append({**self.calendar['entries'][0],'id':'other'})
  with self.assertRaises(ValueError):self.due()
 def test_reject_slot_eleven(self):
  self.calendar['entries'][0]['slot']=11
  with self.assertRaises(ValueError):self.due()
 def test_reject_repository_mismatch(self):
  self.calendar['entries'][0]['repository']='PUVKID/other'
  with self.assertRaises(ValueError):self.due()
 def test_ten_real_slots_maximum(self):
  self.config['entries']=[{**self.config['entries'][0],'id':'item'+str(n)}for n in range(10)];self.calendar['entries']=[{'id':'item'+str(n),'date':'2026-12-03','slot':n+1,'repository':'PUVKID/ETF-Project'}for n in range(10)];self.assertEqual(len(self.due()),10)
 def test_observed_target_is_not_fixed_at_ten(self):
  self.calendar['daily_limit']=138;self.calendar['entries'][0]['slot']=138;self.assertEqual(len(self.due()),1)
 def file_payload(self,before=b'old',after=b'new'):
  return {'files':[{'path':'docs/change.md','before_sha256':q.sha(before)if before is not None else None,'sha256':q.sha(after),'content_base64':base64.b64encode(after).decode()}]}
 def test_changed_file_plan(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);(root/'docs').mkdir();(root/'docs/change.md').write_bytes(b'old');plan=q.plan_files(root,self.file_payload());self.assertEqual(plan[0][1],b'new');self.assertEqual((root/'docs/change.md').read_bytes(),b'old')
 def test_new_file_plan(self):
  with tempfile.TemporaryDirectory()as d:self.assertEqual(len(q.plan_files(Path(d),self.file_payload(None))),1)
 def test_already_present_has_no_commit_material(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);(root/'docs').mkdir();(root/'docs/change.md').write_bytes(b'new');self.assertEqual(q.plan_files(root,self.file_payload()),[])
 def test_concurrent_change_is_preserved(self):
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);(root/'docs').mkdir();(root/'docs/change.md').write_bytes(b'other')
   with self.assertRaises(ValueError):q.plan_files(root,self.file_payload())
   self.assertEqual((root/'docs/change.md').read_bytes(),b'other')
 def test_payload_integrity(self):
  p=self.file_payload(None);p['files'][0]['content_base64']=base64.b64encode(b'wrong').decode()
  with tempfile.TemporaryDirectory()as d:
   with self.assertRaises(ValueError):q.plan_files(Path(d),p)
 def test_forbidden_paths(self):
  for x in ['../outside','/outside','a/../../outside','.git/config','.github/workflows/anything.yml','a\\b','C:/outside','scripts/queued_publication.py']:
   with self.subTest(x=x),self.assertRaises(ValueError):q.safe_path(x)
 def test_timezone_required(self):
  self.config['entries'][0]['not_before']='2026-12-03T09:00:00'
  with self.assertRaises(ValueError):self.due()
if __name__=='__main__':unittest.main()
