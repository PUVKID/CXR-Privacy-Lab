"""Only reads verified materialized stage images, never shared original data for learning."""
from __future__ import annotations
from collections import Counter
import hashlib, math, random
from pathlib import Path
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms
from .core import stage_file, read_json

MEAN=[.485,.456,.406];STD=[.229,.224,.225]


def assert_ready(folder,mode):
 info=read_json(folder/'READY.json')
 if not info or info.get('mode')!=mode:raise RuntimeError('Unverified transformed stage: '+str(folder))
 return info

class PairDataset(Dataset):
 def __init__(self,folder,mode,pairs,dataset='NIH_ChestXray14'):
  assert_ready(folder,mode)
  self.folder=folder;self.mode=mode;self.pairs=pairs;self.dataset=dataset
  self.transforms=transforms.Compose([transforms.Resize((256,256)),transforms.ToTensor(),transforms.Normalize(MEAN,STD)])
 def __len__(self):return len(self.pairs)
 def __getitem__(self,index):
  left,right,label=self.pairs[index]
  ims=[]
  for name in (left,right):
   path=stage_file(self.folder,self.dataset,name,self.mode)
   with Image.open(path) as opened:ims.append(self.transforms(opened.convert('RGB')))
  return ims[0],ims[1],torch.tensor(float(label),dtype=torch.float32)

class RetrievalDataset(Dataset):
 def __init__(self,folder,mode,rows,dataset='NIH_ChestXray14',augment=False,epoch=0):
  assert_ready(folder,mode)
  self.folder=folder;self.mode=mode;self.rows=rows;self.dataset=dataset;self.augment=augment;self.epoch=epoch
  self._visits={}
  ops=([transforms.ColorJitter(brightness=.4,saturation=0,contrast=.4,hue=0)] if augment else [])
  # Original NIH images are 1024x1024; no additional resize in retrieval.
  self.t=transforms.Compose(ops+[transforms.ToTensor(),transforms.Normalize(MEAN,STD)])
 def __len__(self):return len(self.rows)
 def __getitem__(self,index):
  # 학습 로더는 절대 표본 위치를 전달하여 작업자·재개 시점과 무관한 새 추출을 재현합니다.
  if isinstance(index,tuple):
   index,draw=index
  else:
   draw=self._visits.get(index,0);self._visits[index]=draw+1
  name,pid=self.rows[index];path=stage_file(self.folder,self.dataset,name,self.mode)
  with Image.open(path) as opened:
   im=opened.convert('RGB')
   if self.dataset=='NIH_ChestXray14' and im.size!=(1024,1024):
    raise ValueError('Official NIH retrieval images must be 1024x1024, got '+str(im.size)+' '+name)
   if self.dataset=='COVID19' and im.size!=(1024,1024):
    im=im.resize((1024,1024),Image.Resampling.BILINEAR)
   if self.augment:
    with torch.random.fork_rng(devices=[]):
     token=f'3:{self.epoch}:{index}:{draw}'.encode('ascii')
     seed=int.from_bytes(hashlib.blake2b(token,digest_size=8).digest(),'little')
     # CPU 난수열만 잠시 설정하며 전역/CUDA 난수열은 건드리지 않습니다.
     torch.random.default_generator.manual_seed(seed)
     x=self.t(im)
   else:x=self.t(im)
  return x,int(pid)


def rnp(official_pairs,names,epoch,seed=3):
 """Original RNP: retain all fixed positives, regenerate matched-count negatives each epoch."""
 positives=[p for p in official_pairs if p[2]==1]
 count=len(positives)
 if count==0:raise ValueError('No positive pairs')
 rng=random.Random(seed+epoch)
 names=tuple(names)
 negatives=[]
 while len(negatives)<count:
  a=rng.choice(names);b=rng.choice(names)
  if a.split('_',1)[0]!=b.split('_',1)[0]:negatives.append((a,b,0))
 return positives+rng.sample(negatives,len(negatives))


def retrieval_mining_order(rows,epoch,seed=3,block_size=8):
 """Independent port of the author's get_block/build_mining_list_32 heuristics."""
 if block_size!=8:raise ValueError('Only author block8 supported')
 rng=np.random.RandomState(seed+epoch)
 coin=random.Random(seed+epoch)
 available=np.arange(len(rows),dtype=np.int64)
 labels=np.asarray([int(pid) for _,pid in rows],dtype=np.int64)
 chosen=[];leftovers=[]
 def take(pid,num):
  nonlocal available,labels
  selected=rng.choice(available[labels==pid],int(num),replace=False)
  mask=~np.isin(available,selected)
  available,labels=available[mask],labels[mask]
  return selected.tolist()
 while len(available):
  current=int(rng.choice(labels)); count=int((labels==current).sum())
  block=[];ok=True
  if count%block_size==0:
   block.extend(take(current,block_size))
  else:
   if count>block_size:
    if count%block_size==1:block.extend(take(current,2))
    elif coin.random()<.5:block.extend(take(current,block_size))
    elif count%block_size==block_size-1:block.extend(take(current,count%block_size-2))
    else:block.extend(take(current,count%block_size))
   else:block.extend(take(current,count%block_size))
   remaining=block_size-len(block)
   while remaining:
    ids,counts=np.unique(labels,return_counts=True)
    mods=counts%block_size
    choices=ids[(mods>1)&(((remaining-mods)>1)|((remaining-mods)==0))]
    if not len(choices):
     choices=ids[mods==block_size-1]
     if not len(choices):ok=False
     else:block.extend(take(int(rng.choice(choices)),remaining))
     break
    current=int(rng.choice(choices))
    block.extend(take(current,int(mods[ids==current][0])))
    remaining=block_size-len(block)
  (chosen if ok else leftovers).extend(block)
 order=chosen+leftovers
 if len(order)!=len(rows) or len(set(order))!=len(rows):raise RuntimeError('Mining order not a permutation')
 return order
