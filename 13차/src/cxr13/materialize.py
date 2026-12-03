"""Write every transformed file into a dedicated condition directory BEFORE training.
Never load study images from prior-round folders or overwrite source data.
"""
from __future__ import annotations
import hashlib, json, os, shutil, sqlite3, uuid
from pathlib import Path
from PIL import Image, ImageDraw
from .core import atomic_json, read_json, rel, sha, stage_file, require_running, digest_object
from .levels import apply


def inventory_db(path):
 path.parent.mkdir(parents=True,exist_ok=True)
 db=sqlite3.connect(path,timeout=60)
 db.execute('PRAGMA synchronous=FULL')
 db.execute('CREATE TABLE IF NOT EXISTS files (dataset TEXT NOT NULL, name TEXT NOT NULL, size INTEGER NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(dataset,name))')
 return db


def check_ready(folder, mode, expected, *, exhaustive=True, condition=None):
 marker=read_json(folder/'READY.json')
 if not marker or marker.get('schema')!=13 or marker.get('mode')!=mode:return False
 # 같은 번호라도 강도·변환 설정이 다른 캐시는 재사용하지 않습니다.
 if condition is not None:
  if marker.get('id')!=condition['id'] or marker.get('strength')!=condition['strength']:return False
  if marker.get('condition_sha256')!=digest_object(condition):return False
 if marker.get('expected')!={k:len(v) for k,v in expected.items()}:return False
 db_path=folder/'work/file_manifest.sqlite3'
 if not db_path.is_file() or marker.get('db_sha256')!=sha(db_path):return False
 db=inventory_db(db_path)
 try:
  for dataset,names in expected.items():
   rows=db.execute('SELECT name,size,digest FROM files WHERE dataset=?',(dataset,)).fetchall()
   if len(rows)!=len(names) or {r[0] for r in rows}!=set(names):return False
   for name,size,expected_sha in rows:
    path=stage_file(folder,dataset,name,mode)
    if not path.is_file() or path.stat().st_size!=size:return False
    if exhaustive and sha(path)!=expected_sha:return False
  return True
 finally:db.close()


def save_image(src,dst,mode,strength):
 dst.parent.mkdir(parents=True,exist_ok=True)
 tag=uuid.uuid4().hex
 temp_input=dst.with_name(dst.name+'.'+tag+'.rawcopy')
 temp_output=dst.with_name(dst.name+'.'+tag+'.tmp')
 try:
  shutil.copyfile(src,temp_input)  # literal copy-before-transform; source is never modified.
  if mode=='original':
   os.replace(temp_input,dst)
  else:
   with Image.open(temp_input) as im:
    out=apply(im.convert('RGB'),mode,strength)
    out.save(temp_output,format='PNG',compress_level=3)
   os.replace(temp_output,dst)
 finally:
  temp_input.unlink(missing_ok=True);temp_output.unlink(missing_ok=True)


def representatives(root,folder,condition,protocol,project,log):
 rep=root/'대표사진'/condition['id']
 rep.mkdir(parents=True,exist_ok=True)
 mapping={
   'NIH_ChestXray14':protocol['names']['train'][0],
   'COVID19':protocol['required']['COVID19'][0]
 }
 for dataset,name in mapping.items():
  src=project/'data'/dataset/'images'/rel(name)
  dst=stage_file(folder,dataset,name,condition['mode'])
  if not dst.exists():raise FileNotFoundError('Representative transformed image missing: '+str(dst))
  with Image.open(src) as a,Image.open(dst) as b:
   left=a.convert('RGB').resize((512,512))
   right=b.convert('RGB').resize((512,512))
  out=Image.new('RGB',(1024,555),'white')
  out.paste(left,(0,43));out.paste(right,(512,43))
  draw=ImageDraw.Draw(out)
  draw.text((10,10),'ORIGINAL',fill=(0,0,0))
  draw.text((522,10),f"{condition['id']}  value={condition['strength']}",fill=(0,0,0))
  save=rep/(dataset+'_before_after.png')
  out.save(save)
  left.save(rep/(dataset+'_original.png'))
  right.save(rep/(dataset+'_transformed.png'))
  atomic_json(rep/(dataset+'_description.json'),{'condition':condition,'dataset':dataset,
      'image_name':name,'source':'shared original research images (read only)',
      'transformed':str(dst),'condition_operator_applied':condition['mode']!='original'})
  log('대표 사진 저장',save)


def prepare_condition(root,project,protocol,condition,log):
 cid=condition['id'];mode=condition['mode'];strength=condition['strength']
 folder=root/'학습데이터'/cid
 folder.mkdir(parents=True,exist_ok=True)
 wanted=protocol['required']
 if check_ready(folder,mode,wanted,exhaustive=True,condition=condition):
  log('기존 단계 실제 이미지 전체 해시 확인 및 건너뛰기',cid)
  return folder
 # Rebuild or resume in place. Refuse an unrecognized foreign marker.
 marker=read_json(folder/'READY.json')
 if marker and (marker.get('mode')!=mode or marker.get('strength')!=strength or marker.get('condition_sha256')!=digest_object(condition)):
  raise RuntimeError('Stage has mismatched existing transformation; refusing overwrite')
 (folder/'READY.json').unlink(missing_ok=True)
 # Conservative per-condition free space check. Never deletes completed conditions.
 existing_bytes=sum(p.stat().st_size for p in folder.rglob('*.png')) if folder.exists() else 0
 raw_bytes=0
 for dataset,names in wanted.items():
  base=project/'data'/dataset/'images'
  raw_bytes+=sum((base/rel(name)).stat().st_size for name in names)
 free=shutil.disk_usage(str(root)).free
 estimated_remaining=max(0,int(raw_bytes*1.5)-existing_bytes)
 if free < 4*1024**3+estimated_remaining:
  raise RuntimeError('Insufficient free E: capacity to materialize stage '+cid+
      '; keep all older results, add storage or free space manually')
 dbpath=folder/'work/file_manifest.sqlite3'
 db=inventory_db(dbpath)
 counter=0;changed=0
 try:
  for dataset,names in wanted.items():
   rawroot=project/'data'/dataset/'images'
   for name in names:
    if counter%100==0:require_running(root,cid)
    src=rawroot/rel(name);dst=stage_file(folder,dataset,name,mode)
    dbrow=db.execute('SELECT size,digest FROM files WHERE dataset=? AND name=?',(dataset,name)).fetchone()
    if not (dbrow and dst.is_file() and dst.stat().st_size==dbrow[0] and sha(dst)==dbrow[1]):
     save_image(src,dst,mode,strength)
     value=sha(dst)
     db.execute('INSERT OR REPLACE INTO files(dataset,name,size,digest) VALUES(?,?,?,?)',
                (dataset,name,dst.stat().st_size,value));changed+=1
    counter+=1
    if counter%250==0:
     db.commit()
     atomic_json(root/'work/progress.json',{'condition':cid,'phase':'materializing','done':counter,
                 'total':sum(len(v) for v in wanted.values()),'last_image':name})
     log(cid,'원본 복사 후 변형 저장',counter,'/',sum(len(v) for v in wanted.values()),'새로 처리',changed)
  db.commit()
 finally:db.close()
 # SHA the entire image corpus once at the end, including files reused from partial runs.
 if not check_manifest_files(folder,mode,wanted):
  raise RuntimeError('Stage final data integrity verification failed: '+cid)
 db_sha=sha(dbpath)
 atomic_json(folder/'READY.json',{'schema':13,'id':cid,'mode':mode,'strength':strength,'condition_sha256':digest_object(condition),
    'expected':{k:len(v) for k,v in wanted.items()},'db_sha256':db_sha,
    'source':'NIH + COVID19 shared image directories, copied and transformed independently'})
 representatives(root,folder,condition,protocol,project,log)
 return folder


def check_manifest_files(folder,mode,wanted):
 db=inventory_db(folder/'work/file_manifest.sqlite3')
 try:
  for dataset,names in wanted.items():
   rows=db.execute('SELECT name,size,digest FROM files WHERE dataset=?',(dataset,)).fetchall()
   if len(rows)!=len(names) or set(x[0] for x in rows)!=set(names):return False
   for name,size,digest in rows:
    path=stage_file(folder,dataset,name,mode)
    if not path.is_file() or path.stat().st_size!=size or sha(path)!=digest:return False
  return True
 finally:db.close()
