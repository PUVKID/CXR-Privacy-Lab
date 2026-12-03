"""Source-verified original Packhäuser official NIH/COVID lists, no old experiment input."""
from __future__ import annotations
import csv, hashlib, shutil, time, urllib.request
from pathlib import Path
from .core import AUTHOR_URL, OFFICIAL_FILES, NIH_TRAIN, NIH_VAL, NIH_TEST, rel, sha


def download_official(root, log):
 folder=root/'work/official'
 for relative,expected in OFFICIAL_FILES.items():
  path=folder/rel(relative)
  if path.is_file() and sha(path)==expected:continue
  path.parent.mkdir(parents=True,exist_ok=True)
  tmp=path.with_suffix(path.suffix+'.download')
  url=AUTHOR_URL+relative
  log('공식 공개 목록 내려받기',relative)
  for retry in range(3):
   try:
    req=urllib.request.Request(url,headers={'User-Agent':'CXR13-Research-Replication/1.0'})
    with urllib.request.urlopen(req,timeout=120) as resp, tmp.open('wb') as fout:
     size=0
     while True:
      data=resp.read(2*1024*1024)
      if not data:break
      size+=len(data)
      if size>150*1024*1024:raise RuntimeError('Unexpected oversized official manifest')
      fout.write(data)
    if sha(tmp)!=expected:raise ValueError('공식 소스 SHA256 불일치: '+relative)
    tmp.replace(path)
    break
   except Exception:
    tmp.unlink(missing_ok=True)
    if retry==2:raise
    time.sleep(2*(retry+1))
 return folder


def pairs(path, expected=None):
 result=[]
 with path.open(encoding='utf-8-sig') as f:
  for num,line in enumerate(f,1):
   cols=line.split()
   if not cols:continue
   if len(cols)!=3 or cols[2] not in ('0','0.0','1','1.0'):
    raise ValueError(f'{path.name} row {num} malformed')
   rel(cols[0]);rel(cols[1]);result.append((cols[0],cols[1],int(float(cols[2]))))
 if expected is not None and len(result)!=expected:
  raise ValueError(f'{path.name}: {len(result)} != expected {expected}')
 return result


def csv_rows(*paths):
 result=[]
 for path in paths:
  with path.open(encoding='utf-8-sig',newline='') as f:
   for row in csv.DictReader(f):
    filename=str(row.get('Image Index') or '').strip()
    who=str(row.get('Patient ID') or '').strip()
    if filename and who:
     rel(filename);result.append((filename,str(int(who))))
 if not result or len(set(k for k,_ in result))!=len(result):
  raise ValueError('Empty or duplicate-name CSV manifest')
 return result


def who(file):
 return str(int(Path(file).name.split('_')[0]))


def load(official,project,check_images=True,log=None):
 p=official/'PatientVerification';r=official/'PatientRetrieval/csv_files'
 tv=(p/'train_val_list.txt').read_text(encoding='utf-8-sig').split()
 te=(p/'test_list.txt').read_text(encoding='utf-8-sig').split()
 if len(tv)!=NIH_TRAIN+NIH_VAL or len(te)!=NIH_TEST:raise ValueError('NIH verification split size mismatch')
 names={'train':tv[:NIH_TRAIN],'validation':tv[NIH_TRAIN:],'test':te}
 ids={phase:{who(v) for v in rows} for phase,rows in names.items()}
 if ids['train']&ids['validation'] or ids['train']&ids['test'] or ids['validation']&ids['test']:
  raise ValueError('Patient overlap across verification partitions')
 ver={
  'train':pairs(p/'image_pairs/pairs_training.txt',792294),
  'validation':pairs(p/'image_pairs/pairs_validation.txt',50000),
  'test':pairs(p/'image_pairs/pairs_testing.txt',100000),
  'covid_test':pairs(p/'image_pairs/pairs_testing_covid19.txt',1548),
 }
 for phase in ('train','validation','test'):
  allowed=set(names[phase])
  for a,b,label in ver[phase]:
   if a not in allowed or b not in allowed:raise ValueError(phase+' pair outside partition')
   if a==b or (who(a)==who(b))!=bool(label):raise ValueError('Pair label error '+phase)
 ret={
  'train':csv_rows(r/'train.csv'),
  'validation':csv_rows(r/'validation.csv',r/'validation_single_files.csv'),
  'test':csv_rows(r/'test.csv',r/'test_single_files.csv'),
  'covid_test':csv_rows(r/'covid_data.csv'),
 }
 for phase in ('train','validation','test'):
  for fname,label in ret[phase]:
   if who(fname)!=label:raise ValueError('Retrieval label/image mismatch')
  if len({fname for fname,_ in ret[phase]})!=len(ret[phase]):raise ValueError('Duplicate retrieval file')
 nr={k:{v for v,_ in rows} for k,rows in ret.items()}
 for a,b in [('train','validation'),('train','test'),('validation','test')]:
  if {who(f) for f in nr[a]} & {who(f) for f in nr[b]}:
   raise ValueError('Retrieval patient overlap '+a+' '+b)
 required={'NIH_ChestXray14':sorted(set(sum((rows for rows in names.values()),[])) |
          set(f for part in ('train','validation','test') for f,_ in ret[part])),
          'COVID19':sorted({file for a,b,_ in ver['covid_test'] for file in (a,b)} |
                            {f for f,_ in ret['covid_test']})}
 if check_images:
  for dataset,items in required.items():
   img_root=project/'data'/dataset/'images'
   if not img_root.is_dir():raise FileNotFoundError('Dataset directory missing: '+str(img_root))
   missing=[]
   for name in items:
    if not (img_root/rel(name)).is_file():
     missing.append(name)
     if len(missing)==10:break
   if missing:raise FileNotFoundError('Dataset '+dataset+' missing files: '+str(missing))
 if log:
  log('공식 분할 검증', {k:len(v) for k,v in names.items()},'검증쌍', {k:len(v) for k,v in ver.items()},
      '검색', {k:len(v) for k,v in ret.items()},'원본영상', {k:len(v) for k,v in required.items()})
 return {'names':names,'verification':ver,'retrieval':ret,'required':required,
         'official_fingerprint':{name:sha(official/rel(name)) for name in OFFICIAL_FILES}}
