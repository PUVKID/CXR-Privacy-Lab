import tempfile,unittest
from pathlib import Path
from cxr13.core import atomic_json
from cxr13.dashboard import render

class TestDashboardState(unittest.TestCase):
 def test_previous_condition_progress_is_not_current_progress(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   atomic_json(root/'work/queue/state.json',{'status':'running','current':'blur_001','conditions':[{'id':'blur_001','status':'training','phase':'verification'}]})
   atomic_json(root/'work/progress.json',{'condition':'original_000','phase':'verification','epoch':100,'epochs':100,'loss':.012345,'global_step':999})
   text,_,_=render(root,[],None)
   self.assertNotIn('epoch 100 / 100',text)
   self.assertNotIn('LOSS 0.012345',text)
