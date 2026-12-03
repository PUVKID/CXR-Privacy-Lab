"""40 paired image operators, level-wise distortion matching on NIH train only."""
from __future__ import annotations
import hashlib, json, math, random, uuid, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from .core import atomic_json, read_json, sha, require_running, digest_object, conditions


def apply(image, mode, strength):
 if mode=='original':return image.copy()
 if mode=='blur':
  if not float(strength)>0:raise ValueError('Nonidentity blur must be positive')
  return image.filter(ImageFilter.GaussianBlur(radius=float(strength)))
 if mode=='mosaic':
  tile=int(strength)
  if tile<2:raise ValueError('Mosaic tile must be >=2')
  w,h=image.size
  return image.resize((max(1,(w+tile-1)//tile),max(1,(h+tile-1)//tile)),Image.Resampling.BOX).resize((w,h),Image.Resampling.NEAREST)
 raise ValueError('Unknown transform mode: '+str(mode))


def samples(paths):
 out=[]
 for path in paths:
  with Image.open(path) as f: im=f.convert('L').copy()
  src=np.asarray(im,dtype=np.float32)
  out.append((im,src,max(1.0,float(src.var()))))
 return out


def distortion(prepared,mode,strength):
 vals=[]
 for image,src,variance in prepared:
  result=np.asarray(apply(image,mode,strength),dtype=np.float32)
  vals.append(float(((result-src)**2).mean()/variance))
 return float(np.mean(vals))


def choose(prepared,n=20,log=print):
 if n!=20:raise ValueError('20 level design')
 # The operator is defined at original pixel resolution. Never calibrate downsample proxies.
 candidates=[];last=-1.
 for tile in range(2,257):
  sev=distortion(prepared,'mosaic',tile)
  if sev>last+1e-7:candidates.append((tile,sev));last=sev
  if tile%32==0:log('모자이크 강도 탐색',tile,'/256')
 blur_limit=distortion(prepared,'blur',256.)
 candidates=[p for p in candidates if p[1]<blur_limit+1e-7]
 if len(candidates)<20:raise ValueError('No 20 increasing matched mosaic severities in common range')
 maxdist=candidates[-1][1]
 points=[];last_index=-1
 for i in range(20):
  left=last_index+1;right=len(candidates)-(20-i)
  target=maxdist*(i+1)/20
  at=min(range(left,right+1), key=lambda j:abs(candidates[j][1]-target))
  points.append((*candidates[at],target));last_index=at
 result=[];last_sigma=0.
 for level,(tile,mse,target) in enumerate(points,1):
  low,high=last_sigma,256.
  for _ in range(22):
   mid=(low+high)/2
   if distortion(prepared,'blur',mid)<mse:low=mid
   else:high=mid
  sigma=round((low+high)/2,5)
  if sigma<=last_sigma:raise ValueError('Duplicate blur sigma; no strict monotonic levels')
  bmse=distortion(prepared,'blur',sigma)
  gap=100*abs(bmse-mse)/max(mse,1e-8)
  if gap>2:raise ValueError('Level mismatch > 2pct '+str(level))
  result.append({'level':level,'blur_sigma':sigma,'mosaic_tile':tile,'blur_nmse':bmse,
                 'mosaic_nmse':mse,'calibration_gap_pct':gap,'target_nmse':target})
  last_sigma=sigma
  log(f'단계 {level:02d}/20  블러 σ={sigma:.5f} 모자이크 블록={tile} nMSE 차이={gap:.2f}%')
 return result


def calibrate(root,project,training_names,log,train_count=32,holdout_count=48):
 path=root/'work/calibration/levels.json'
 audit=path.with_name('holdout_audit.json');seal=path.with_name('calibration_complete.json')
 training_root=project/'data/NIH_ChestXray14/images'
 if len(training_names)<train_count+holdout_count:raise ValueError('Not enough train NIH examples')
 selected=random.Random(3).sample(training_names,train_count+holdout_count)
 binding={'names_sha256':digest_object(list(training_names)),
          'selected_sources':{name:sha(training_root/name) for name in selected},
          'training_samples':train_count,'holdout_samples':holdout_count}
 if seal.exists():
  record=read_json(seal)
  if (record.get('schema')!=13 or record.get('source_binding')!=binding or
      not path.is_file() or not audit.is_file() or record.get('levels_sha256')!=sha(path) or
      record.get('holdout_sha256')!=sha(audit)):
   raise ValueError('보정 원본·강도·독립 확인 기록의 완료 봉인이 다릅니다')
  data=read_json(path)
  if data.get('schema')!=13 or data.get('source_binding')!=binding:raise ValueError('보정 계약이 다릅니다')
  conditions(data['pairs'])
  return data
 if path.exists() or audit.exists():
  # 완료 봉인이 없는 정상 중단 자료만 보존한 뒤 새로 보정합니다.
  data=read_json(path) if path.exists() else None
  if not data or data.get('schema')!=13 or data.get('source_binding')!=binding:
   raise ValueError('출처를 확인할 수 없는 미완료 보정을 덮어쓰지 않습니다')
  archive=path.parent/'중단된 보정'/uuid.uuid4().hex
  archive.mkdir(parents=True)
  for old in (path,audit):
   if old.exists():
    saved=archive/old.name;shutil.copyfile(old,saved)
    if sha(old)!=sha(saved):raise RuntimeError('중단된 보정 원문 보존 실패')
  # 기존 파일을 삭제하지 않고 원문 보존 뒤 원자적 새 파일 교체를 허용합니다.
 train_samples=samples([training_root/n for n in selected[:train_count]])
 holdout_samples=samples([training_root/n for n in selected[train_count:]])
 log('원본 영상 해상도에서 보정 시작',train_count,'훈련,',holdout_count,'독립 검증')
 result=choose(train_samples,log=log)
 holdout=[]
 for row in result:
  require_running(root)
  blur_mse=distortion(holdout_samples,'blur',row['blur_sigma'])
  mosaic_mse=distortion(holdout_samples,'mosaic',row['mosaic_tile'])
  gap=100*abs(blur_mse-mosaic_mse)/max(mosaic_mse,1e-8)
  holdout.append({'level':row['level'],'blur_nmse':blur_mse,'mosaic_nmse':mosaic_mse,'gap_pct':gap})
 data={'schema':13,'source_binding':binding,'pairs':result,'training_samples':train_count,'holdout_samples':holdout_count,
       'training_names_sha256':hashlib.sha256('\n'.join(selected[:train_count]).encode()).hexdigest(),
       'holdout_names_sha256':hashlib.sha256('\n'.join(selected[train_count:]).encode()).hexdigest(),
       'calibration_target':'mean per-image MSE / variance at actual image pixel resolution',
       'interpretation':'Matched distortion on calibration training images; NOT equal privacy guarantee'}
 atomic_json(path,data)
 atomic_json(audit,{'schema':13,'source_binding_sha256':digest_object(binding),'levels':holdout,'max_gap_pct':max(x['gap_pct'] for x in holdout),
      'interpretation':'Independent NIH training-split holdout; matching calibrated set does not imply equivalent privacy or holdout error'})
 atomic_json(seal,{'schema':13,'source_binding':binding,'levels_sha256':sha(path),'holdout_sha256':sha(audit)})
 return data
