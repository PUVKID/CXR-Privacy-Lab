"""작은 합성 파일로 실제 ZIP 수집 경계를 검사합니다."""
import tempfile,unittest,json,zipfile
from pathlib import Path
from 자료수집 import create_bundle,safe_state,review_allowed

class BundleTests(unittest.TestCase):
 def test_review_contains_logs_and_reports_but_not_images_weights_or_secrets(self):
  with tempfile.TemporaryDirectory() as d:
   b=Path(d);root=b/'실험';root.mkdir()
   for name in ['기록.jsonl','설정.json','보고서.md','실행.ps1','영상.png','last.pt','.env','secret_key.txt']:
    (root/name).write_bytes(b'example')
   out=b/'검토.zip';create_bundle([('실험',root)],out,'review',{'상태.json':'{}'})
   with zipfile.ZipFile(out) as z:
    names=set(z.namelist())
    for n in ['기록.jsonl','설정.json','보고서.md','실행.ps1']:self.assertIn('실험/'+n,names)
    for n in ['영상.png','last.pt','.env','secret_key.txt']:self.assertNotIn('실험/'+n,names)
    self.assertIsNone(z.testzip())
 def test_full_contains_binary_and_unique_source_prefixes(self):
  with tempfile.TemporaryDirectory() as d:
   b=Path(d);a=b/'C';a.mkdir();e=b/'E';e.mkdir()
   (a/'last.pt').write_bytes(bytes(range(256))*100);(e/'last.pt').write_bytes(b'old checkpoint')
   out=b/'전체.zip';create_bundle([('C',a),('E',e)],out,'full',{})
   with zipfile.ZipFile(out) as z:
    self.assertEqual(z.read('C/last.pt'),(a/'last.pt').read_bytes())
    self.assertEqual(z.read('E/last.pt'),b'old checkpoint')
 def test_missing_root_is_reported_not_claimed_complete(self):
  with tempfile.TemporaryDirectory() as d:
   b=Path(d);out=b/'누락.zip';create_bundle([('없는곳',b/'missing')],out,'review',{})
   with zipfile.ZipFile(out) as z:
    summary=json.loads(z.read('수집요약.json'));self.assertFalse(summary['complete'])
    self.assertEqual(len(json.loads(z.read('누락_오류.json'))),1)
 def test_snapshot_has_no_control_token(self):
  self.assertEqual(safe_state({'token':'private','gpu':{'token':'also private','utilization':99}}),{'gpu':{'utilization':99}})
 def test_runtime_packages_not_added_to_review(self):
  self.assertFalse(review_allowed('C/실행 환경/Lib/site-packages/thing.py'))
  self.assertFalse(review_allowed('C/work/성능검수/입력캐시/file.json'))
  self.assertTrue(review_allowed('C/15차/work/runs/history.jsonl'))

if __name__=='__main__':unittest.main()
