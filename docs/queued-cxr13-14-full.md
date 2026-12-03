# Full configuration comparison

Baseline: `982ad676af3a12931a099d0e47287a39b742bef0`. This file itself is excluded.

~~~~~diff
diff --git a/.github/publication-queue.json b/.github/publication-queue.json
new file mode 100644
index 0000000..a6d6f7e
--- /dev/null
+++ b/.github/publication-queue.json
@@ -0,0 +1,13 @@
+{
+  "schema_version": 1,
+  "repository": "PUVKID/CXR-Privacy-Lab",
+  "entries": [
+    {
+      "id": "cxr13-14-source-and-viewer",
+      "date": "2026-12-04",
+      "not_before": "2026-12-04T09:00:00+09:00",
+      "payload_commit": "c0326bc652cd28a975c79b843152d07e4e99b2a2",
+      "payload_sha256": "1817c0736b2397d763107c14ee78196cb415f4827da94228f31a1eaad23d4496"
+    }
+  ]
+}
\ No newline at end of file
diff --git a/.github/workflows/queued-publication.yml b/.github/workflows/queued-publication.yml
new file mode 100644
index 0000000..7799b99
--- /dev/null
+++ b/.github/workflows/queued-publication.yml
@@ -0,0 +1,40 @@
+name: Publish reviewed daily queue
+on:
+  schedule:
+    - cron: '0 0,1 * * *'
+  workflow_dispatch:
+  push:
+    paths:
+      - '.github/workflows/queued-publication.yml'
+      - 'scripts/queued_publication.py'
+      - 'tests/test_queued_publication.py'
+permissions:
+  contents: read
+concurrency:
+  group: reviewed-daily-publication
+  cancel-in-progress: false
+jobs:
+  test:
+    runs-on: ubuntu-latest
+    timeout-minutes: 5
+    steps:
+      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
+        with:
+          persist-credentials: false
+      - run: python3 -B -m unittest discover -s tests -p test_queued_publication.py -v
+  publish:
+    if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'
+    needs: test
+    runs-on: ubuntu-latest
+    timeout-minutes: 15
+    permissions:
+      contents: write
+    steps:
+      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
+        with:
+          ref: main
+      - name: Apply only due reviewed changes
+        env:
+          GIT_COMMITTER_NAME: github-actions[bot]
+          GIT_COMMITTER_EMAIL: 41898282+github-actions[bot]@users.noreply.github.com
+        run: python3 -B scripts/queued_publication.py --apply
diff --git a/docs/queued-cxr13-14.md b/docs/queued-cxr13-14.md
new file mode 100644
index 0000000..3237844
--- /dev/null
+++ b/docs/queued-cxr13-14.md
@@ -0,0 +1,15 @@
+# CXR 13·14차 예약 / Source and viewer publication queue
+
+| 항목 / Item | 내용 / Detail |
+|---|---|
+| 배정 / Allocation | 2026-12-04 · slot 2 |
+| 일정 / Schedule | 한국 시간09:00, 실패 시10:00 / KST09:00; retry10:00 |
+| 연구 / Research | 41조건 독립 학습 저장 소스와 조회 전용 화면 / Saved41-condition source and read-only viewer |
+| 검사 / Checks | 소스·CPU 범위와 현재 Node 조회 검사 / Source/CPU scope and current Node viewer checks |
+| 한계 / Limits | 신규 GPU 전체 학습·의료영상 성능 검증 아님 / Not newly completed full-GPU or medical-image performance |
+| 제외 / Excluded | 의료영상·원목록·가중치·사적 운영 기록 / Medical images, source lists, weights and private operations |
+
+[한국어](https://github.com/PUVKID/CXR-Privacy-Lab/blob/review/13-14-publication-v2/README.md) · [English](https://github.com/PUVKID/CXR-Privacy-Lab/blob/review/13-14-publication-v2/en/README.md) · [설정 비교 / Configuration diff](queued-cxr13-14-full.md)
+
+원문 해시가 같은 경우에만 게시합니다. 예약 등록과 예정일 실제 main 게시는 다릅니다. 가장 진한 기여 색상을 보장하지 않습니다.
+Publication requires matching preimages. Registration is distinct from scheduled main publication; contribution color is not guaranteed.
diff --git a/scripts/queued_publication.py b/scripts/queued_publication.py
new file mode 100644
index 0000000..63ee671
--- /dev/null
+++ b/scripts/queued_publication.py
@@ -0,0 +1,75 @@
+"""Publish reviewed changes in allocated daily slots; no AI calls or empty commits."""
+from __future__ import annotations
+import argparse,base64,datetime as dt,hashlib,json,os,re,subprocess,urllib.request
+from pathlib import Path,PurePosixPath
+
+KST=dt.timezone(dt.timedelta(hours=9))
+def sha(d):return hashlib.sha256(d).hexdigest()
+def git(*args,input=None):return subprocess.check_output(['git',*args],input=input)
+def safe_path(value):
+ p=PurePosixPath(value)
+ if not value or p.is_absolute() or '..'in p.parts or '\\'in value or ':'in value or value!=p.as_posix() or any(x.lower()=='.git'for x in p.parts):raise ValueError('Unsafe publication path')
+ if value.startswith('.github/') or value.startswith('scripts/queued_publication') or value.startswith('tests/test_queued_publication'):raise ValueError('Payload cannot replace publication controls')
+ return p
+def plan_files(root,payload):
+ result=[];seen=set();total=0
+ if not 0<len(payload['files'])<=1000:raise ValueError('Invalid payload file count')
+ for row in payload['files']:
+  name=row['path'];p=safe_path(name)
+  if name in seen:raise ValueError('Duplicate payload path')
+  seen.add(name);target=root.joinpath(*p.parts)
+  if target.is_symlink() or any(x.is_symlink()for x in target.parents if x!=root.parent):raise ValueError('Symlink publication target')
+  if not target.resolve().is_relative_to(root.resolve()):raise ValueError('Publication escaped repository')
+  d=base64.b64decode(row['content_base64'],validate=True);total+=len(d)
+  if len(d)>5*1024**2 or total>50*1024**2 or sha(d)!=row['sha256']:raise ValueError('Payload bytes mismatch or too large')
+  current=sha(target.read_bytes())if target.is_file()else None
+  if current==row['sha256']:continue
+  if current!=row['before_sha256']:raise ValueError('Concurrent change: '+name)
+  result.append((target,d))
+ return result
+def due_entries(config,calendar,state,now):
+ if not re.fullmatch(r'PUVKID/[A-Za-z0-9_.-]+',config['repository']):raise ValueError('Unapproved repository')
+ if not isinstance(calendar['daily_limit'],int) or not 1<=calendar['daily_limit']<=10000:raise ValueError('Invalid observed daily target')
+ ids=set();slots=set();lookup={}
+ for x in calendar['entries']:
+  key=(x['date'],x['slot'])
+  if x['id']in ids or key in slots or not 1<=x['slot']<=calendar['daily_limit']:raise ValueError('Duplicate allocation or invalid slot')
+  ids.add(x['id']);slots.add(key);lookup[x['id']]=x
+ due=[]
+ for x in config['entries']:
+  if x['id']in state.get('published',{}):continue
+  alloc=lookup.get(x['id'])
+  if not alloc or alloc['repository']!=config['repository']or alloc['date']!=x['date']:raise ValueError('Allocation missing or changed')
+  when=dt.datetime.fromisoformat(x['not_before'])
+  if when.tzinfo is None or when.astimezone(KST).date().isoformat()!=x['date']:raise ValueError('Invalid date/time')
+  today=now.astimezone(KST).date().isoformat()
+  if x['date']<today:raise ValueError('Expired queue item needs a new daily slot: '+x['id'])
+  if now>=when:due.append(x)
+ return sorted(due,key=lambda x:lookup[x['id']]['slot'])[:calendar['daily_limit']]
+def main():
+ parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
+ root=Path.cwd().resolve();config=json.loads((root/'.github/publication-queue.json').read_bytes());statepath=root/'.github/publication-state.json';state=json.loads(statepath.read_bytes())if statepath.exists()else {'published':{}}
+ req=urllib.request.Request('https://raw.githubusercontent.com/PUVKID/PUVKID/main/.github/publication-calendar.json',headers={'User-Agent':'PUVKID-reviewed-publication'})
+ with urllib.request.urlopen(req,timeout=30)as r:calendar=json.load(r)
+ now=dt.datetime.now(dt.timezone.utc);entries=due_entries(config,calendar,state,now)
+ if not entries:print('No due reviewed changes; no commit.');return
+ if os.environ.get('GITHUB_REPOSITORY')!=config['repository']:raise ValueError('Repository mismatch')
+ if git('status','--porcelain=v1','-z'):raise ValueError('Checkout must be clean')
+ for entry in entries:
+  if not re.fullmatch('[0-9a-f]{40}',entry['payload_commit']):raise ValueError('Invalid immutable payload commit')
+  git('fetch','--no-tags','origin',entry['payload_commit']);raw=git('show',entry['payload_commit']+':bundle.json')
+  if sha(raw)!=entry['payload_sha256']:raise ValueError('Pinned payload mismatch')
+  payload=json.loads(raw)
+  if payload['id']!=entry['id']or payload['repository']!=config['repository']or not re.fullmatch('[0-9a-f]{64}',payload['independent_review_sha256']):raise ValueError('Reviewed payload mismatch')
+  plan=plan_files(root,payload)
+  if not plan:print('Changes already present; no empty or state-only commit:',entry['id']);continue
+  if not args.apply:print('Validated due item without publishing:',entry['id'],len(plan));continue
+  head=git('rev-parse','HEAD').decode().strip();remote=git('ls-remote','origin','refs/heads/main').decode().split()[0]
+  if head!=remote:raise ValueError('Default branch changed before publication')
+  for path,data in plan:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
+  state['published'][entry['id']]={'published_at':now.isoformat(),'allocated_date':entry['date'],'payload_commit':entry['payload_commit'],'files':len(plan),'source_parent':head}
+  statepath.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');paths=[str(p.relative_to(root))for p,d in plan]+['.github/publication-state.json'];git('add','--',*paths)
+  if subprocess.run(['git','diff','--cached','--quiet']).returncode==0:raise ValueError('Refusing empty commit')
+  git('-c','user.name=Kwak Yunsuk','-c','user.email=lukeyun@kyonggi.ac.kr','commit','-m',payload['message']);git('push','origin','HEAD:refs/heads/main')
+  print('Published real reviewed changes:',entry['id'],len(plan))
+if __name__=='__main__':main()
diff --git a/tests/test_queued_publication.py b/tests/test_queued_publication.py
new file mode 100644
index 0000000..9a1a924
--- /dev/null
+++ b/tests/test_queued_publication.py
@@ -0,0 +1,53 @@
+import base64,copy,datetime as dt,hashlib,importlib.util,json,tempfile,unittest
+from pathlib import Path
+ROOT=Path(__file__).resolve().parents[1]
+spec=importlib.util.spec_from_file_location('queued',ROOT/'scripts/queued_publication.py');q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)
+class QueueTests(unittest.TestCase):
+ def setUp(self):
+  self.config={'repository':'PUVKID/ETF-Project','entries':[{'id':'etf-resume','date':'2026-12-03','not_before':'2026-12-03T09:00:00+09:00'}]};self.calendar={'daily_limit':10,'entries':[{'id':'etf-resume','date':'2026-12-03','slot':1,'repository':'PUVKID/ETF-Project'}]};self.now=dt.datetime.fromisoformat('2026-12-03T09:00:00+09:00')
+ def due(self,now=None,state=None):return q.due_entries(self.config,self.calendar,state or {'published':{}},now or self.now)
+ def test_before_date_waits(self):self.assertEqual(self.due(self.now-dt.timedelta(seconds=1)),[])
+ def test_due_exact_time(self):self.assertEqual(len(self.due()),1)
+ def test_retry_is_idempotent(self):self.assertEqual(self.due(state={'published':{'etf-resume':{}}}),[])
+ def test_completed_yesterday_does_not_block(self):self.assertEqual(self.due(self.now+dt.timedelta(days=1),{'published':{'etf-resume':{}}}),[])
+ def test_expired_changes_require_reallocation(self):
+  with self.assertRaises(ValueError):self.due(self.now+dt.timedelta(days=1))
+ def test_reject_duplicate_slots(self):
+  self.calendar['entries'].append({**self.calendar['entries'][0],'id':'other'})
+  with self.assertRaises(ValueError):self.due()
+ def test_reject_slot_eleven(self):
+  self.calendar['entries'][0]['slot']=11
+  with self.assertRaises(ValueError):self.due()
+ def test_reject_repository_mismatch(self):
+  self.calendar['entries'][0]['repository']='PUVKID/other'
+  with self.assertRaises(ValueError):self.due()
+ def test_ten_real_slots_maximum(self):
+  self.config['entries']=[{**self.config['entries'][0],'id':'item'+str(n)}for n in range(10)];self.calendar['entries']=[{'id':'item'+str(n),'date':'2026-12-03','slot':n+1,'repository':'PUVKID/ETF-Project'}for n in range(10)];self.assertEqual(len(self.due()),10)
+ def test_observed_target_is_not_fixed_at_ten(self):
+  self.calendar['daily_limit']=138;self.calendar['entries'][0]['slot']=138;self.assertEqual(len(self.due()),1)
+ def file_payload(self,before=b'old',after=b'new'):
+  return {'files':[{'path':'docs/change.md','before_sha256':q.sha(before)if before is not None else None,'sha256':q.sha(after),'content_base64':base64.b64encode(after).decode()}]}
+ def test_changed_file_plan(self):
+  with tempfile.TemporaryDirectory()as d:
+   root=Path(d);(root/'docs').mkdir();(root/'docs/change.md').write_bytes(b'old');plan=q.plan_files(root,self.file_payload());self.assertEqual(plan[0][1],b'new');self.assertEqual((root/'docs/change.md').read_bytes(),b'old')
+ def test_new_file_plan(self):
+  with tempfile.TemporaryDirectory()as d:self.assertEqual(len(q.plan_files(Path(d),self.file_payload(None))),1)
+ def test_already_present_has_no_commit_material(self):
+  with tempfile.TemporaryDirectory()as d:
+   root=Path(d);(root/'docs').mkdir();(root/'docs/change.md').write_bytes(b'new');self.assertEqual(q.plan_files(root,self.file_payload()),[])
+ def test_concurrent_change_is_preserved(self):
+  with tempfile.TemporaryDirectory()as d:
+   root=Path(d);(root/'docs').mkdir();(root/'docs/change.md').write_bytes(b'other')
+   with self.assertRaises(ValueError):q.plan_files(root,self.file_payload())
+   self.assertEqual((root/'docs/change.md').read_bytes(),b'other')
+ def test_payload_integrity(self):
+  p=self.file_payload(None);p['files'][0]['content_base64']=base64.b64encode(b'wrong').decode()
+  with tempfile.TemporaryDirectory()as d:
+   with self.assertRaises(ValueError):q.plan_files(Path(d),p)
+ def test_forbidden_paths(self):
+  for x in ['../outside','/outside','a/../../outside','.git/config','.github/workflows/anything.yml','a\\b','C:/outside','scripts/queued_publication.py']:
+   with self.subTest(x=x),self.assertRaises(ValueError):q.safe_path(x)
+ def test_timezone_required(self):
+  self.config['entries'][0]['not_before']='2026-12-03T09:00:00'
+  with self.assertRaises(ValueError):self.due()
+if __name__=='__main__':unittest.main()
~~~~~
