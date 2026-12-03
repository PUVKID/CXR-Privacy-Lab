"""CXR13 owner process. One manager; stage materialization before training; resume verified work."""
from __future__ import annotations
import contextlib, json, os, sys, time, urllib.request
from pathlib import Path
from .core import (AUTHOR,IMAGENET_URL,IMAGENET_SHA256,SCHEMA,atomic_json,code_fingerprint,conditions,
   experiment_fingerprint,init_run_state,update_state,read_json,require_running,sha,Log,validate_root)


@contextlib.contextmanager
def exclusive_manager(root):
 lock=root/'work/manager.lock';lock.parent.mkdir(parents=True,exist_ok=True)
 with lock.open('a+b') as f:
  f.seek(0);f.write(b'0');f.flush()
  try:
   if os.name=='nt':
    import msvcrt
    f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
   else:
    import fcntl
    fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
  except OSError as e:raise RuntimeError('Another CXR13 manager is running') from e
  try:yield
  finally:
   if os.name=='nt':
    f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
   else:fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def _import_deps(root):
 vendor=root/'vendor'
 if str(vendor) not in sys.path:sys.path.insert(0,str(vendor))
 import torch,torchvision,sklearn,PIL,numpy,matplotlib
 import pytorch_metric_learning
 from importlib.metadata import version
 v=version('pytorch-metric-learning')
 if v!='0.9.94':raise RuntimeError('Exact original PML 0.9.94 required, got '+v)
 if version('faiss-cpu')!='1.9.0.post1':raise RuntimeError('FAISS CPU 고정 버전 1.9.0.post1이 필요합니다')
 if not torch.cuda.is_available():raise RuntimeError('NVIDIA CUDA must be available; no CPU full-training fallback')
 return {'torch':torch.__version__,'torchvision':torchvision.__version__,
   'pml':v,'faiss':version('faiss-cpu'),'numpy':numpy.__version__,
   'pillow':PIL.__version__,'python':sys.version.split()[0]}


def init_imagenet(root,log):
 """공식 ImageNet V1 가중치를 13차에 독립 다운로드하고 전체 해시로 확인합니다."""
 target=root/'work/initialization/resnet50_imagenet_v1.pth'
 from .imagenet import safe_imagenet_weights
 if target.is_file():
  if sha(target)==IMAGENET_SHA256:return safe_imagenet_weights(target)
  raise ValueError('Stored ImageNet weight hash mismatch')
 target.parent.mkdir(parents=True,exist_ok=True)
 tmp=target.with_suffix('.download')
 log('ImageNet ResNet-50 V1 독립 다운로드 시작 (과거 차수 가중치 복사 없음)')
 with urllib.request.urlopen(IMAGENET_URL,timeout=180) as resp,tmp.open('wb') as f:
  while True:
   data=resp.read(2*1024*1024)
   if not data:break
   f.write(data)
 if sha(tmp)!=IMAGENET_SHA256:
  tmp.unlink(missing_ok=True)
  raise ValueError('공식 ImageNet 전체 SHA-256 불일치')
 os.replace(tmp,target)
 return safe_imagenet_weights(target)


def preflight(root,project,log,with_download=True):
 from .protocol import download_official,load
 root=validate_root(root)
 if project.resolve()!=(root.parent/'연구 자료').resolve():
  raise ValueError('Only shared original image data root is permitted')
 env=_import_deps(root)
 weights=init_imagenet(root,log) if with_download else root/'work/initialization/resnet50_imagenet_v1.pth'
 official=download_official(root,log) if with_download else root/'work/official'
 protocol=load(official,project,check_images=True,log=log)
 # 기존 학습을 중단하지 않고 모델·고정 PML·FAISS 연산을 사전 확인합니다.
 import torch, numpy as np
 from .faiss_local import flat_l2_search
 from .model import VerificationNet,RetrievalNet
 from pytorch_metric_learning import losses
 torch.set_num_threads(min(4,torch.get_num_threads()))
 with torch.no_grad():
  small=torch.randn(2,3,64,64)
  ver=VerificationNet(weights,checkpointing=False).eval()
  v=ver(small,small)
  if v.shape!=(2,) or not torch.isfinite(v).all():raise RuntimeError('Verification model CPU smoke fail')
  del ver
  ret=RetrievalNet(weights,checkpointing=False).eval()
  e=ret(small)
  if e.shape!=(2,128) or not torch.isfinite(e).all():raise RuntimeError('Retrieval model CPU smoke fail')
  del ret
 # 순전파 검사를 마친 뒤 기울기를 켜고 CBM 역전파를 검사합니다.
 with torch.enable_grad():
  x=torch.randn(4,128,requires_grad=True);y=torch.tensor([0,0,1,1])
  mem=losses.CrossBatchMemory(losses.ContrastiveLoss(),embedding_size=128,memory_size=128)
  value=mem(x,y)
  if not torch.isfinite(value):raise RuntimeError('CBM 손실이 유한하지 않습니다')
  value.backward()
  if x.grad is None or not torch.isfinite(x.grad).all():raise RuntimeError('CBM 역전파 검사 실패')
 _,neighbors,_=flat_l2_search(np.array([[0,0],[1,1]],dtype=np.float32),np.array([[0,0]],dtype=np.float32),2,root=root)
 if neighbors.shape!=(1,2) or int(neighbors[0,0])!=0:raise RuntimeError('FAISS CPU 검사 실패')
 log('원저자 모델 순전파 + PML 0.9.94 CBM + FAISS CPU 검사 통과')
 log('독립 13차 사전검사 통과',env,'ImageNet SHA',sha(weights))
 atomic_json(root/'work/preflight.json',{'schema':SCHEMA,'env':env,'weights_sha256':sha(weights),
     'code_sha256':code_fingerprint(root),'source':'official fixed GitHub commit '+AUTHOR,
     'original_dataset':str(project),'manifests':protocol['official_fingerprint']})
 return protocol,weights


def condition_completed(root,condition,fingerprint,required=None):
 from .integrity import validate_condition_complete
 from .materialize import check_ready
 rec=validate_condition_complete(root,condition,fingerprint)
 if rec is None:return False
 if required is not None and not check_ready(root/'학습데이터'/condition['id'],condition['mode'],required,exhaustive=True,condition=condition):
  raise RuntimeError('완료 조건의 실제 영상이 변경됐습니다: '+condition['id'])
 return True


def run(root,project,workers=4):
 from .levels import calibrate
 from .materialize import prepare_condition
 from .train import train_phase
 from .evaluate import evaluate
 from .report import write_reports
 root=validate_root(root);log=Log(root)
 with exclusive_manager(root):
  protocol,weights=preflight(root,project,log,with_download=True)
  require_running(root)
  calibration=calibrate(root,project,protocol['names']['train'],log)
  plan=conditions(calibration['pairs'])
  fingerprint=experiment_fingerprint(root,calibration)
  state=init_run_state(root,plan,fingerprint)
  state['status']='running';update_state(root,state)
  try:
   for idx,condition in enumerate(plan):
    cid=condition['id'];row=state['conditions'][idx]
    if condition_completed(root,condition,fingerprint,required=protocol['required']):
     row['status']='completed';row['error']=None;update_state(root,state)
     log('완료 조건 검증 후 건너뛰기',cid)
     continue
    require_running(root,cid)
    state['current']=cid;row['status']='materializing';row['error']=None;update_state(root,state)
    log('13차 완전 독립 조건 시작',idx+1,'/41',cid,condition['strength'])
    stage=prepare_condition(root,project,protocol,condition,log)
    for phase in ('verification','retrieval_phase1','retrieval_phase2'):
     row['status']='training';row['phase']=phase;update_state(root,state)
     train_phase(root,stage,condition,protocol,weights,phase,workers,log,fingerprint)
    row['status']='evaluating';row['phase']='evaluation';update_state(root,state)
    evaluate(root,stage,condition,protocol,weights,fingerprint,workers,log)
    complete={'schema':SCHEMA,'completed':True,'fingerprint':fingerprint,'id':cid,
       'stage_ready_sha256':sha(stage/'READY.json'),
       'weights':{p:sha(root/'work/runs'/cid/p/'selected_weights.pth')
                  for p in ('verification','retrieval_phase1','retrieval_phase2')},
       'evaluation_sha256':sha(root/'work/runs'/cid/'evaluation_results.json')}
    atomic_json(root/'work/runs'/cid/'condition_complete.json',complete)
    row['status']='completed';row['phase']='complete';row['error']=None;update_state(root,state)
    log('완료, 체크포인트/평가 무결성 검증',cid)
    write_reports(root,plan,log,fingerprint=fingerprint)
   state['current']=None;state['status']='completed';update_state(root,state)
   write_reports(root,plan,log,fingerprint=fingerprint)
   log('전체 41조건 완료 - 이미 끝난 실험은 재실행 시 건너뜁니다')
  except KeyboardInterrupt as ex:
   log('안전 중단',ex)
   state['status']='stopped';update_state(root,state)
   raise
  except Exception as ex:
   state['status']='failed'
   if state.get('current'):
    row=next((r for r in state['conditions'] if r['id']==state['current']),None)
    if row:row['status']='failed';row['error']=type(ex).__name__+': '+str(ex)
   update_state(root,state)
   log('중단된 오류',type(ex).__name__,str(ex))
   raise
