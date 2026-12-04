from __future__ import annotations
import csv,hashlib,json,random,sys,tempfile,unittest
from pathlib import Path
import numpy as np
from PIL import Image

from cxr13.core import (conditions,stage_id,stage_file,rel,atomic_json,read_json,sha,
                         SCHEMA,digest_object)
from cxr13.levels import apply
from cxr13.datasets import PairDataset,RetrievalDataset,rnp,retrieval_mining_order
from cxr13.materialize import prepare_condition,check_ready
from cxr13.evaluate import bootstrap,verification_metrics


class TestResearchCore(unittest.TestCase):
 def test_41_conditions(self):
  sample=[{'level':i,'blur_sigma':i/2,'mosaic_tile':i+1,'calibration_gap_pct':0} for i in range(1,21)]
  result=conditions(sample)
  self.assertEqual(len(result),41)
  self.assertEqual(result[0]['id'],'original_000')
  self.assertEqual(result[1]['id'],'blur_001');self.assertEqual(result[2]['id'],'mosaic_001')
  self.assertEqual(result[-1]['id'],'mosaic_020')
  self.assertEqual(len({p['id'] for p in result}),41)
 def test_safe_path(self):
  for bad in ('../bad.png','A:/x.png','/etc/passwd','a/./x','a//b','C:\\Windows\\x'):
   with self.assertRaises(ValueError):rel(bad)
  self.assertEqual(rel('00000001_000.png'),Path('00000001_000.png'))
 def test_saved_image_name_collision(self):
  base=Path('dummy');a=stage_file(base,'NIH','abc.jpg','blur')
  b=stage_file(base,'NIH','abc.png','blur')
  self.assertNotEqual(a,b)
 def test_image_operators(self):
  im=Image.fromarray(np.random.RandomState(3).randint(0,256,(64,64),dtype=np.uint8))
  a=np.array(im)
  self.assertTrue(np.array_equal(a,np.array(apply(im,'original',0))))
  self.assertFalse(np.array_equal(a,np.array(apply(im,'blur',2))))
  self.assertFalse(np.array_equal(a,np.array(apply(im,'mosaic',4))))
  with self.assertRaises(ValueError):apply(im,'mosaic',1)
 def test_rnp_random_pairs(self):
  positives=[('00000001_1.png','00000001_2.png',1),('00000002_1.png','00000002_2.png',1)]
  names=[x for p in positives for x in p[:2]]
  a=rnp(positives,names,0);b=rnp(positives,names,1)
  self.assertEqual(len(a),4);self.assertEqual(sum(p[2]==1 for p in a),2)
  for p in a[2:]:self.assertNotEqual(p[0].split('_')[0],p[1].split('_')[0])
  self.assertEqual(a,rnp(positives,names,0))
 def test_mining_order(self):
  rows=[(f'{p:08d}_{i}.png',str(p)) for p in range(5) for i in range(16)]
  order=retrieval_mining_order(rows,0)
  self.assertEqual(set(order),set(range(len(rows))))
  self.assertEqual(order,retrieval_mining_order(rows,0))
 def test_verify_metrics_reverse_attack(self):
  m=verification_metrics([0,1,0,1],[.9,.1,.8,.2])
  self.assertEqual(m['auc'],0.0)
  self.assertNotIn('auc_resistance_score',m)
 def test_bootstrap_deterministic(self):
  y=[0,1]*80;p=[.2,.8]*80
  a=bootstrap(y,p,repeats=40,author=True,seed=3)
  self.assertEqual(a,bootstrap(y,p,repeats=40,author=True,seed=3))
  b=bootstrap(y,p,repeats=40,author=False,seed=3)
  self.assertEqual(b['mean'],1.)
  self.assertNotEqual(a['method'],b['method'])
 def test_materialized_transformed_data_and_reuse(self):
  with tempfile.TemporaryDirectory() as tmp:
   main=Path(tmp);proj=main/'research';root=main/'13차'
   names={'NIH_ChestXray14':['00000001_1.png','00000001_2.png'],
          'COVID19':['covid_1.jpg']}
   for dataset,files in names.items():
    raw=proj/'data'/dataset/'images';raw.mkdir(parents=True)
    for i,name in enumerate(files):
     pixels=np.arange(64*64,dtype=np.uint8).reshape((64,64)).copy()
     pixels=np.roll(pixels,i*12+3,axis=0)
     im=Image.fromarray(pixels,'L')
     im.save(raw/name)
   class DummyLog:
    def __call__(self,*args):pass
   protocol={'required':names,'names':{'train':['00000001_1.png']}}
   cond={'id':'blur_001','mode':'blur','level':1,'strength':3.0}
   # The production 4GiB disk reserve is intentionally required; local test has sufficient free disk.
   stage=prepare_condition(root,proj,protocol,cond,DummyLog())
   self.assertTrue(check_ready(stage,'blur',names))
   transformed=stage_file(stage,'NIH_ChestXray14','00000001_1.png','blur')
   with Image.open(transformed) as a,Image.open(proj/'data/NIH_ChestXray14/images/00000001_1.png') as b:
    self.assertFalse(np.array_equal(np.asarray(a.convert('RGB')),np.asarray(b.convert('RGB'))))
   self.assertTrue((root/'대표사진/blur_001/NIH_ChestXray14_before_after.png').exists())
   h=sha(transformed)
   again=prepare_condition(root,proj,protocol,cond,DummyLog())
   self.assertEqual(again,stage);self.assertEqual(sha(transformed),h)
   ds=PairDataset(stage,'blur',[('00000001_1.png','00000001_2.png',1)])
   a,b,label=ds[0]
   self.assertEqual(tuple(a.shape),(3,256,256))
   transformed.write_bytes(b'tampered')
   self.assertFalse(check_ready(stage,'blur',names))
   # Need remove stale ready marker and restore from shared read-only input.
   prepare_condition(root,proj,protocol,cond,DummyLog())
   self.assertTrue(check_ready(stage,'blur',names))
