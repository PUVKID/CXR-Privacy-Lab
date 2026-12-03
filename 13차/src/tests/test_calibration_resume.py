import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from cxr13.levels import calibrate
from cxr13.core import read_json

class TestCalibrationResume(unittest.TestCase):
 def setup_case(self,tmp):
  root=Path(tmp)/'13차';project=Path(tmp)/'연구 자료'
  images=project/'data/NIH_ChestXray14/images';images.mkdir(parents=True)
  names=[f'{i:08d}_0.png' for i in range(80)]
  for i,name in enumerate(names):Image.new('L',(8,8),i).save(images/name)
  pairs=[{'level':i,'blur_sigma':float(i),'mosaic_tile':i+1,'target_nmse':i/20} for i in range(1,21)]
  return root,project,names,pairs
 def test_missing_holdout_never_reuses_unsealed_calibration(self):
  with tempfile.TemporaryDirectory() as tmp:
   root,project,names,pairs=self.setup_case(tmp)
   with patch('cxr13.levels.choose',return_value=pairs),patch('cxr13.levels.distortion',return_value=.1):calibrate(root,project,names,lambda *a:None)
   (root/'work/calibration/holdout_audit.json').unlink()
   with self.assertRaises((ValueError,RuntimeError,FileNotFoundError)):
    calibrate(root,project,names,lambda *a:None)
 def test_cached_calibration_rejects_changed_sample_source(self):
  with tempfile.TemporaryDirectory() as tmp:
   root,project,names,pairs=self.setup_case(tmp)
   with patch('cxr13.levels.choose',return_value=pairs),patch('cxr13.levels.distortion',return_value=.1):calibrate(root,project,names,lambda *a:None)
   for name in names:Image.new('L',(8,8),255).save(project/'data/NIH_ChestXray14/images'/name)
   with self.assertRaises((ValueError,RuntimeError)):calibrate(root,project,names,lambda *a:None)

 def test_interrupted_unsealed_calibration_is_preserved_then_completed(self):
  with tempfile.TemporaryDirectory() as tmp:
   root,project,names,pairs=self.setup_case(tmp)
   with patch('cxr13.levels.choose',return_value=pairs),patch('cxr13.levels.distortion',return_value=.1):calibrate(root,project,names,lambda *a:None)
   folder=root/'work/calibration';original=(folder/'levels.json').read_bytes()
   (folder/'calibration_complete.json').unlink();(folder/'holdout_audit.json').unlink()
   with patch('cxr13.levels.choose',return_value=pairs),patch('cxr13.levels.distortion',return_value=.1):calibrate(root,project,names,lambda *a:None)
   self.assertTrue((folder/'calibration_complete.json').is_file())
   preserved=list((folder/'중단된 보정').glob('*/levels.json'))
   self.assertEqual(len(preserved),1);self.assertEqual(preserved[0].read_bytes(),original)
