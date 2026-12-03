import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import torch
from torch import nn
from cxr13.pipeline import preflight

class TestPreflightRepairs(unittest.TestCase):
 def test_preflight_runs_real_cbm_backward_with_grad_enabled(self):
  class Verification(nn.Module):
   def __init__(self,*a,**kw):super().__init__()
   def forward(self,a,b):return torch.zeros(len(a))
  class Retrieval(nn.Module):
   def __init__(self,*a,**kw):super().__init__()
   def forward(self,a):return torch.ones(len(a),128)
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)/'13차';(root/'src').mkdir(parents=True)
   (root/'src/dummy.py').write_text('# 합성 사전검사 자료',encoding='utf-8')
   weights=root/'fake-weight.pth';weights.write_bytes(b'CPU-only-fixture')
   protocol={'official_fingerprint':{}}
   with patch('cxr13.pipeline.validate_root',return_value=root),patch('cxr13.pipeline._import_deps',return_value={'fixture':'CPU'}),patch('cxr13.pipeline.init_imagenet',return_value=weights),patch('cxr13.protocol.download_official',return_value=root),patch('cxr13.protocol.load',return_value=protocol),patch('cxr13.model.VerificationNet',Verification),patch('cxr13.model.RetrievalNet',Retrieval):
    result=preflight(root,root.parent/'연구 자료',lambda *a:None)
   self.assertEqual(result,(protocol,weights))
   self.assertTrue((root/'work/preflight.json').is_file())
