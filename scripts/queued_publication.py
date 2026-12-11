"""Publish reviewed changes in allocated daily slots; no AI calls or empty commits."""
from __future__ import annotations
import argparse,base64,datetime as dt,hashlib,json,os,re,subprocess,urllib.request
from pathlib import Path,PurePosixPath

KST=dt.timezone(dt.timedelta(hours=9))
def sha(d):return hashlib.sha256(d).hexdigest()
def git(*args,input=None):return subprocess.check_output(['git',*args],input=input)
def safe_path(value):
 p=PurePosixPath(value)
 if not value or p.is_absolute() or '..'in p.parts or '\\'in value or ':'in value or value!=p.as_posix() or any(x.lower()=='.git'for x in p.parts):raise ValueError('Unsafe publication path')
 if value.startswith('.github/') or value.startswith('scripts/queued_publication') or value.startswith('tests/test_queued_publication'):raise ValueError('Payload cannot replace publication controls')
 return p
# A verified presentation prefix sits outside the reviewed source bytes.
READER_HEADERS = {
 "README.md": "93763332f1096dd15a98a751a731658d875cdb816452f7a0dc0327f0bc0f519b",
 "docs/REVISION_INDEX.md": "b9f91fc7e884c6ba05ddab59e312f29007b9a8e0983f796589c5f4e12855fb42",
 "docs/읽기안내/레벨1.md": "8ae9ac63e8b314c872eabb30e8477265ad70106350afbc31539bef71b01788f5",
 "docs/읽기안내/레벨2.md": "402f19ddd1427d2219a0518a21129a4199d70e3d7ed58216cb25bf9215c51940",
 "docs/읽기안내/레벨3.md": "7346454533ced637c223eb3671477e2cfb58959a2c813c21261f3e2dc06c0c8d",
 "docs/읽기안내/레벨4.md": "86728fc94da4d5233bd30e5790ff942f93bda7c993e06119ce858b23168c7208",
 "docs/읽기안내/레벨5.md": "69aedc67e9ae8c4de703b769cf3f1405bdbf69b78e6e0fc06f0cecc1618b6b9a",
 "en/README.md": "1c59fdfa6872a89b55eb8a99c1c6991d904d6cd7777fb04afb42b874c81e8b80",
 "en/docs/levels/level1.md": "c4920a05d9e94d1fecccfae7334b82650acf1bbd75b0c7a823a7aa69b65025c5",
 "en/docs/levels/level2.md": "ef130fbda64ad6a1f808931f3ac4c9d7f8369795568877e1907208d6639a0bf4",
 "en/docs/levels/level3.md": "4f261eb45b629b873e8bba1214f34377d974e4e83f8e03fd67c4b18fd91792d9",
 "en/docs/levels/level4.md": "28ef18e41def5353bd4e2321ade10189bd85b3ead590607ce25e099b3ebe8c5b",
 "en/docs/levels/level5.md": "74070e7651e98d2e043f5a753d917e20c609e846c612932b7ea8ec7731fd2b01"
}
def document_parts(name, data):
 if data is None or name not in READER_HEADERS:
  return b'', data
 marker = b'<!-- ky-reader:end -->\n\n'
 head, found, body = data.partition(marker)
 if found and sha(head + marker) == READER_HEADERS[name]:
  return head + marker, body
 return b'', data
def plan_files(root,payload):
 result=[];seen=set();total=0
 if not 0<len(payload['files'])<=1000:raise ValueError('Invalid payload file count')
 for row in payload['files']:
  name=row['path'];p=safe_path(name)
  if name in seen:raise ValueError('Duplicate payload path')
  seen.add(name);target=root.joinpath(*p.parts)
  if target.is_symlink() or any(x.is_symlink()for x in target.parents if x!=root.parent):raise ValueError('Symlink publication target')
  if not target.resolve().is_relative_to(root.resolve()):raise ValueError('Publication escaped repository')
  d=base64.b64decode(row['content_base64'],validate=True);total+=len(d)
  if len(d)>5*1024**2 or total>50*1024**2 or sha(d)!=row['sha256']:raise ValueError('Payload bytes mismatch or too large')
  header,body=document_parts(name,target.read_bytes() if target.is_file() else None)
  current=sha(body) if body is not None else None
  if current==row['sha256']:continue
  if current!=row['before_sha256']:raise ValueError('Concurrent change: '+name)
  result.append((target,header+d))
 return result
def due_entries(config,calendar,state,now):
 if not re.fullmatch(r'PUVKID/[A-Za-z0-9_.-]+',config['repository']):raise ValueError('Unapproved repository')
 if not isinstance(calendar['daily_limit'],int) or not 1<=calendar['daily_limit']<=10000:raise ValueError('Invalid observed daily target')
 ids=set();slots=set();lookup={}
 for x in calendar['entries']:
  key=(x['date'],x['slot'])
  if x['id']in ids or key in slots or not 1<=x['slot']<=calendar['daily_limit']:raise ValueError('Duplicate allocation or invalid slot')
  ids.add(x['id']);slots.add(key);lookup[x['id']]=x
 due=[]
 for x in config['entries']:
  if x['id']in state.get('published',{}):continue
  alloc=lookup.get(x['id'])
  if not alloc or alloc['repository']!=config['repository']or alloc['date']!=x['date']:raise ValueError('Allocation missing or changed')
  when=dt.datetime.fromisoformat(x['not_before'])
  if when.tzinfo is None or when.astimezone(KST).date().isoformat()!=x['date']:raise ValueError('Invalid date/time')
  today=now.astimezone(KST).date().isoformat()
  if x['date']<today:raise ValueError('Expired queue item needs a new daily slot: '+x['id'])
  if now>=when:due.append(x)
 return sorted(due,key=lambda x:lookup[x['id']]['slot'])[:calendar['daily_limit']]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
 root=Path.cwd().resolve();config=json.loads((root/'.github/publication-queue.json').read_bytes());statepath=root/'.github/publication-state.json';state=json.loads(statepath.read_bytes())if statepath.exists()else {'published':{}}
 req=urllib.request.Request('https://raw.githubusercontent.com/PUVKID/PUVKID/main/.github/publication-calendar.json',headers={'User-Agent':'PUVKID-reviewed-publication'})
 with urllib.request.urlopen(req,timeout=30)as r:calendar=json.load(r)
 now=dt.datetime.now(dt.timezone.utc);entries=due_entries(config,calendar,state,now)
 if not entries:print('No due reviewed changes; no commit.');return
 if os.environ.get('GITHUB_REPOSITORY')!=config['repository']:raise ValueError('Repository mismatch')
 if git('status','--porcelain=v1','-z'):raise ValueError('Checkout must be clean')
 for entry in entries:
  if not re.fullmatch('[0-9a-f]{40}',entry['payload_commit']):raise ValueError('Invalid immutable payload commit')
  git('fetch','--no-tags','origin',entry['payload_commit']);raw=git('show',entry['payload_commit']+':bundle.json')
  if sha(raw)!=entry['payload_sha256']:raise ValueError('Pinned payload mismatch')
  payload=json.loads(raw)
  if payload['id']!=entry['id']or payload['repository']!=config['repository']or not re.fullmatch('[0-9a-f]{64}',payload['independent_review_sha256']):raise ValueError('Reviewed payload mismatch')
  plan=plan_files(root,payload)
  if not plan:print('Changes already present; no empty or state-only commit:',entry['id']);continue
  if not args.apply:print('Validated due item without publishing:',entry['id'],len(plan));continue
  head=git('rev-parse','HEAD').decode().strip();remote=git('ls-remote','origin','refs/heads/main').decode().split()[0]
  if head!=remote:raise ValueError('Default branch changed before publication')
  for path,data in plan:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
  state['published'][entry['id']]={'published_at':now.isoformat(),'allocated_date':entry['date'],'payload_commit':entry['payload_commit'],'files':len(plan),'source_parent':head}
  statepath.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');paths=[str(p.relative_to(root))for p,d in plan]+['.github/publication-state.json'];git('add','--',*paths)
  if subprocess.run(['git','diff','--cached','--quiet']).returncode==0:raise ValueError('Refusing empty commit')
  git('-c','user.name=Kwak Yunsuk','-c','user.email=lukeyun@kyonggi.ac.kr','commit','-m',payload['message']);git('push','origin','HEAD:refs/heads/main')
  print('Published real reviewed changes:',entry['id'],len(plan))
if __name__=='__main__':main()
