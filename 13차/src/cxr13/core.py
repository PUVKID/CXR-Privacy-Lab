"""Immutable study contract, safe paths, logging, and state integrity."""
from __future__ import annotations
import csv, hashlib, json, os, random, re, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

AUTHOR = '880168f564afa07936a8d8fb3b868b140ab937d9'
AUTHOR_URL = 'https://raw.githubusercontent.com/kaipackhaeuser/CXR-Patient-ReID/' + AUTHOR + '/'
IMAGENET_URL = 'https://download.pytorch.org/models/resnet50-19c8e357.pth'
IMAGENET_SHA256 = '19c8e3572231adff6824a2da93fd67b5986919a2e65f8b6007eab4edee220097'
ROOT_NAME = '13차'
SCHEMA = 13001
SEED = 3
BATCH = 32
VERIFICATION_EPOCHS = 100
RETRIEVAL_PHASE1_EPOCHS = 30
RETRIEVAL_PHASE2_EPOCHS = 50
NIH_TRAIN = 75708
NIH_VAL = 10816
NIH_TEST = 25596

# SHA256 values of manifests from the original author's fixed commit.
OFFICIAL_FILES = {
 'PatientVerification/train_val_list.txt':'61fbe896321c1c1c8b75f3e4f3a08e4fef6486d95ef8a667c31d4d60dca6cb81',
 'PatientVerification/test_list.txt':'38ca5ef7f756092946f57c1a59faca882ed589a1ab1f72590b45dc06c6d5e1cc',
 'PatientVerification/image_pairs/pairs_training.txt':'58d2083346f545d2101e3b0cab6fc28c6671fa89f9de148a50fed241da4fa68d',
 'PatientVerification/image_pairs/pairs_validation.txt':'e22535919654ed1b17d600e91bfca2642b732d70779f64204d2ab0c3134b1049',
 'PatientVerification/image_pairs/pairs_testing.txt':'74da57c146cd8f4b183be8057201059bc990cdaeb15b9db712d359b4b4aa6310',
 'PatientVerification/image_pairs/pairs_testing_covid19.txt':'0daf9bd09e27a4c1ded08c89be6afd613364294dc3a289b691e0601b2dc81f55',
 'PatientRetrieval/csv_files/train.csv':'75d5e9d337187cd8dbc962303d42469f741ace47a46e9b0bc63ba748ea5708b7',
 'PatientRetrieval/csv_files/validation.csv':'16dfad3c6c3128b3c8f8388ffab4ea02121ba1a7b72d26bca72be361449a0541',
 'PatientRetrieval/csv_files/validation_single_files.csv':'5de86add746a61d580fe1dcaf1a8b0922bff319d204ca9c529852042cdf2ea3b',
 'PatientRetrieval/csv_files/test.csv':'a24e78afe49b71466999ad844a5d4b059c3ff20bcc0a43d46c33fe788d21718d',
 'PatientRetrieval/csv_files/test_single_files.csv':'606f539d7f1f1543cbe982f363fcc6743a468d795b4f4937cc5490969f84f452',
 'PatientRetrieval/csv_files/covid_data.csv':'7b4eeb1f8bbd8aa98946138069d886f634d0fef2f5deb2b2392fa5d7c25b1a7f',
}


def utc(): return datetime.now(timezone.utc).isoformat()

def sha(path:Path)->str:
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
 return h.hexdigest()

def digest_object(value)->str:
 return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()

def atomic_bytes(path:Path,contents:bytes):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
 try:
  with tmp.open('xb') as f:
   f.write(contents);f.flush();os.fsync(f.fileno())
  os.replace(tmp,path)
 finally:
  tmp.unlink(missing_ok=True)

def atomic_json(path,value):
 atomic_bytes(Path(path),(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8'))

def read_json(path, default=None):
 p=Path(path)
 if not p.is_file():return default
 return json.loads(p.read_text(encoding='utf-8-sig'))

def rel(name:str)->Path:
 """Reject paths that could escape stage directory on Windows and POSIX."""
 name=str(name).replace('\\','/')
 p=PurePosixPath(name)
 if p.is_absolute() or not name or ':' in name or any(seg in ('','..','.') for seg in name.split('/')):
  raise ValueError('Unsafe manifest filename: '+repr(name))
 return Path(*p.parts)

def stage_file(stage:Path, dataset:str, name:str, mode:str):
 p=rel(name)
 return stage/dataset/(str(p)+('.png' if mode!='original' else ''))

def stage_id(mode,level=0):
 if mode=='original':return 'original_000'
 if mode not in ('blur','mosaic') or not 1<=level<=20:raise ValueError('mode/level')
 return '%s_%03d'%(mode,level)

def conditions(levels):
 if len(levels)!=20:raise ValueError('Requires 20 paired levels')
 result=[{'id':'original_000','mode':'original','level':0,'strength':0.0}]
 for row in levels:
  lv=row['level']
  result.extend([{'id':stage_id('blur',lv),'mode':'blur','level':lv,'strength':row['blur_sigma'],'calibration':row},
                 {'id':stage_id('mosaic',lv),'mode':'mosaic','level':lv,'strength':row['mosaic_tile'],'calibration':row}])
 if len(result)!=41 or len({p['id'] for p in result})!=41:raise AssertionError('Condition plan invalid')
 return result

def code_fingerprint(root):
 base=root/'src'
 files=sorted(base.rglob('*.py'))
 if not files:raise FileNotFoundError('No program source')
 return digest_object({str(p.relative_to(base)).replace('\\','/'):sha(p) for p in files})

def experiment_fingerprint(root,levels):
 return digest_object({'author':AUTHOR,'schema':SCHEMA,'source':code_fingerprint(root),
                       'manifests':OFFICIAL_FILES,'levels':levels,'seed':SEED,
                       'batch_size':BATCH,'verification_epochs':VERIFICATION_EPOCHS,
                       'retrieval_epochs':[RETRIEVAL_PHASE1_EPOCHS,RETRIEVAL_PHASE2_EPOCHS],
                       'runtime':(read_json(root/'work/preflight.json') or {}).get('env')})

def validate_root(root):
 root=Path(root).resolve()
 if root.name != ROOT_NAME or root.parent.name!='흉부 엑스레이 환자 재식별 실험':
  raise ValueError('Only E:\\2026\\흉부 엑스레이 환자 재식별 실험\\13차 is supported')
 if os.name=='nt' and root!=Path('E:/2026/흉부 엑스레이 환자 재식별 실험/13차').resolve():
  raise ValueError('13차 실행 위치는 E:/2026/흉부 엑스레이 환자 재식별 실험/13차로 고정됩니다')
 return root

def should_stop(root,cond=None):
 if (root/'work/STOP_REQUESTED').is_file():return True
 if cond and (root/'work/runs'/cond/'STOP_REQUESTED').is_file():return True
 return False

def require_running(root,cond=None):
 if should_stop(root,cond):raise KeyboardInterrupt('CXR13 cooperative stop requested')

class Log:
 def __init__(self,root):
  self.path=root/'work/logs/pipeline.log';self.path.parent.mkdir(parents=True,exist_ok=True)
 def __call__(self,*items):
  line=f'[{utc()}] '+ ' '.join(map(str,items))
  print(line,flush=True)
  with self.path.open('a',encoding='utf-8') as f:f.write(line+'\n')


def init_run_state(root, plan, fingerprint):
 path=root/'work/queue/state.json'
 existing=read_json(path)
 if existing:
  if existing.get('schema')!=SCHEMA or existing.get('fingerprint')!=fingerprint:
   raise RuntimeError('Existing 13차 state has different code/config; refusing to overwrite')
  ids=[r['id'] for r in existing['conditions']]
  if ids!=[r['id'] for r in plan]:raise RuntimeError('Existing experiment plan differs')
  return existing
 state={'schema':SCHEMA,'created':utc(),'fingerprint':fingerprint,'status':'ready',
        'current':None,'conditions':[{**c,'status':'pending','error':None} for c in plan]}
 atomic_json(path,state);return state


def update_state(root,state):
 state['updated']=utc();atomic_json(root/'work/queue/state.json',state)
