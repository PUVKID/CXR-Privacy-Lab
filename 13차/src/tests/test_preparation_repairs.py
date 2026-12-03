import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from cxr13.core import OFFICIAL_FILES, atomic_json
from cxr13.levels import choose
from cxr13.materialize import check_ready

class TestPreparationRepairs(unittest.TestCase):
 def test_official_sha256_values_are_complete(self):
  self.assertTrue(all(len(v)==64 for v in OFFICIAL_FILES.values()))
 def test_each_calibration_row_keeps_its_own_target(self):
  with patch('cxr13.levels.distortion', side_effect=lambda samples,mode,value:float(value)/256):
   result=choose([],log=lambda *a:None)
  self.assertEqual(len(result),20)
  for i,row in enumerate(result,1):self.assertAlmostEqual(row['target_nmse'],i/20)
 def test_ready_rejects_another_strength_before_reuse(self):
  with tempfile.TemporaryDirectory() as tmp:
   folder=Path(tmp)
   atomic_json(folder/'READY.json',{'schema':13,'id':'blur_001','mode':'blur','strength':1.,'expected':{}})
   self.assertFalse(check_ready(folder,'blur',{},condition={'id':'blur_001','mode':'blur','strength':2.,'level':1}))
