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
"""Format the prose around code blocks without editing the code or link targets."""
import posixpath
import re
from urllib.parse import quote

def _label(value):
    return re.sub(r'\s+', ' ',re.sub(r'<[^>]*>|[*_\x60]','',re.sub(r'!?\[([^]]*)\]\([^)]*\)',r'\1',value))).strip()

def _cells(line):
    if not line.startswith('|') or not line.rstrip().endswith('|'):
        return []
    return [c.strip() for c in re.split(r'(?<!\\)\|',line.rstrip()[1:-1])]

def _column(header, cells, first):
    vals=[_label(c) for c in cells if c.strip() not in ('','–','—','-')]
    if not vals:return ':---'
    if re.fullmatch(r'(?i)(차수|단계|구분|레벨|순서|번호|항목 번호|revision|version|round|step|level|index|no\.?|순번|단위|unit|상태|status)',_label(header)) and max(map(len,vals))<=32:
        return ':---:'
    if sum(bool(re.fullmatch(r'[+\-−~<>≈≥≤]?\s*[\d.,]+(?:\s*(?:±|~|–|/|×)\s*[\d.,]+)?\s*(?:%|개|건|회|장|행|s|ms|px|초|MB|KB|GB|GiB|°C)?',v)) for v in vals)>=len(vals)*.75:
        return '---:'
    if max(map(len,vals))<=12 and (first or any('](' in c for c in cells)):
        return ':---:'
    return ':---'

def _table(rows):
    columns=list(zip(*rows))
    aligns=[_column(col[0],col[2:],i==0) for i,col in enumerate(columns)]
    result=[]
    for i,row in enumerate(rows):
        if i==1:row=aligns
        if i>=2:
            row=list(row)
            x=row[0]
            if 0<len(_label(x))<=45 and not any(ch in x for ch in ('*','<','>','\x60','![')) and aligns[0]!='---:':
                row[0]='**'+x+'**'
            for j,c in enumerate(row):
                if len(c)>100 and not re.search(r'[\[\]<>\x60*]|https?://',c):
                    row[j]=re.sub(r'(?<=[.!?。]) +(?=[가-힣A-Z])','<br>',c,count=1)
        result.append('| '+' | '.join(row)+' |')
    return result

def _html_table(match):
    table=match.group()
    if '<table' in table[7:] or 'rowspan=' in table or 'colspan=' in table:return table
    def tr(m):
        count=0
        def cell(c):
            nonlocal count
            count+=1
            tag,attrs,text=c.groups()
            attrs=re.sub(r'\s+align=(["\x27])\w+\1','',attrs)
            if tag=='th':align='center'
            elif count==1 and len(_label(text))<48:
                align='center'
                if '<strong' not in text and '<img' not in text and text.strip():text='<strong>'+text+'</strong>'
            elif re.fullmatch(r'\d+([.,]\d+)?%?',_label(text)):align='right'
            else:
                align='left'
                if '<br>' in text and '<strong' not in text and '<a ' not in text and len(text.split('<br>')[0])<34:
                    a,b=text.split('<br>',1);text='<strong>'+a+'</strong><br>'+b
            return '<'+tag+attrs+' align="'+align+'">'+text+'</'+tag+'>'
        return re.sub(r'<(td|th)([^>]*)>(.*?)</\1>',cell,m.group(),flags=re.S)
    return re.sub(r'<tr\b[^>]*>.*?</tr>',tr,table,flags=re.S)

def _prose(line,lead):
    if not line or len(line)>4800 or not re.match(r'^[가-힣A-Za-z0-9“‘]',line) or re.search(r'[<>\[\]\x60\\]|https?://|  $',line):
        return line
    sentences=re.split(r'(?<=[.!?。]) +(?=[가-힣A-Z“‘])',line)
    if len(sentences)==1:return line
    if lead and 15<=len(sentences[0])<=145 and '*' not in sentences[0] and not re.search(r'\b(?:e\.g|i\.e|Fig|Mr|Dr)\.$',sentences[0]):
        sentences[0]='**'+sentences[0]+'**'
    if len(line)<105 and not lead:return line
    parts=[sentences[0]]
    for sent in sentences[1:]:
        if len(parts[-1])>88 or (lead and len(parts)==1) or len(parts[-1])+len(sent)>170:parts.append(sent)
        else:parts[-1]+=' '+sent
    return '\n\n'.join(parts)

def layout_document(name, data):
    src=data.decode('utf-8-sig')
    if '<!-- ky-reader:end -->' in src:
        front,body=src.split('<!-- ky-reader:end -->',1)
        return (front+'<!-- ky-reader:end -->\n\n').encode()+layout_document(name,body.lstrip('\r\n').encode())
    src=re.sub(r'<!-- language-choice:start -->([\s\S]*?)<!-- language-choice:end -->',lambda m:m[1] if '|' in m[1] else m[0],src)
    lines=src.split('\n');out=[];i=0;lead=True;section=0
    art=quote(posixpath.relpath('assets/ky/section.svg',posixpath.dirname(name) or '.'),safe='/.-_')
    while i<len(lines):
        line=lines[i];s=line.strip()
        fence=re.match(r'^\s*(\x60{3,}|~{3,})',line)
        if fence:
            mark=fence[1];end=i+1
            while end<len(lines) and not re.fullmatch(re.escape(mark[0])+'{'+str(len(mark))+r',}\s*',lines[end].lstrip()):end+=1
            out.extend(lines[i:end+1]);i=end+1;continue
        if s.startswith(('<!--','<pre','<code','<script','<style','<svg')):
            stop='-->' if s.startswith('<!--') else '</'+re.match(r'<(\w+)',s)[1]+'>'
            while i<len(lines):
                out.append(lines[i]);i+=1
                if stop in lines[i-1]:break
            continue
        if s.startswith('<table'):
            end=i
            while end<len(lines) and '</table>' not in lines[end]:end+=1
            block='\n'.join(lines[i:end+1])
            out.append(re.sub(r'<table\b.*?</table>',_html_table,block,flags=re.S));i=end+1;continue
        if line.startswith('|') and i+1<len(lines):
            head=_cells(line);sep=_cells(lines[i+1])
            if head and len(head)==len(sep) and all(re.fullmatch(r':?-+:?',x) for x in sep):
                rows=[head,sep];end=i+2
                while end<len(lines) and lines[end].startswith('|'):
                    r=_cells(lines[end])
                    if len(r)!=len(head):break
                    rows.append(r);end+=1
                if len(rows)>2 and (end==len(lines) or not lines[end].startswith('|')):
                    if out and out[-1].strip():out.append('')
                    out.extend(_table(rows));i=end
                    if end<len(lines) and lines[end].strip():out.append('')
                    lead=False;continue
        if line.startswith('## '):
            section+=1;lead=True
            if out and out[-1].strip():out.append('')
            out.extend(['<img src="'+art+'" width="46" height="5" alt=""/>','',line])
            if i+1<len(lines) and lines[i+1].strip():out.append('')
        elif line.startswith(('# ','### ','#### ')):
            lead=True
            if out and out[-1].strip():out.append('')
            out.append(line)
            if i+1<len(lines) and lines[i+1].strip():out.append('')
        elif re.fullmatch(r'<summary>[^<>]+</summary>',s):
            out.append(line.replace('<summary>','<summary><strong>').replace('</summary>','</strong></summary>'))
        elif re.fullmatch(r'!\[[^\]]*\]\([^)]+\)',line):
            out.extend(['<div align="center">','',line,'','</div>',''])
        elif re.match(r'^(?:[-*] |\d+\. )[^:\[\]\x60*<>]{2,26}: ',line):
            out.append(re.sub(r'^([-*] |\d+\. )([^:]+): ',r'\1**\2**: ',line))
        elif i==0 or not lines[i-1].strip():
            out.append(_prose(line,lead))
            if re.match(r'^[가-힣A-Za-z0-9*]',s):lead=False
        else:out.append(line)
        i+=1
    if not section:
        for j,x in enumerate(out):
            if x.startswith('# '):
                out[j+1:j+1]=['','<img src="'+art+'" width="46" height="5" alt=""/>',''];break
    if len(out)>4 and re.fullmatch(r'# (?:전체 비교|전체 변경 비교|Full comparison) · [\d /]+',out[0].strip()) and re.search(r'(?m)^\x60{3,}diff\s*$',src):
        added=sum(l.startswith('+') and not l.startswith('+++ ') for l in lines)
        removed=sum(l.startswith('-') and not l.startswith('--- ') for l in lines)
        chunks=sum(l.startswith('@@ ') for l in lines)
        english=name.startswith('en/')
        labels='| Added lines | Removed lines | Diff hunks |' if english else '| 추가된 줄 | 삭제된 줄 | 변경 구간 |'
        out[4:4]=[labels,'| ---: | ---: | ---: |',f'| **+{added:,}** | **−{removed:,}** | {chunks:,} |','']
    return '\n'.join(out).encode('utf8')


# Only exact reviewed pairs are valid for the transition between editions.
READER_EDITIONS = {
 "README.md": {
  "84d8f652cd777a437b4b793b986c52442a5f138eac0db925de913bdde1a4cf9f": "5f6cd069e244243a526a67e8f3816dfdce4b1f3562b038835e3dce078bc5959c",
  "949dd9e039e8513a8562d5296fb6acb50157962ee37d6d5bc6cbf517fd36fbe8": "022fb9e57b63c5c7d346de3c5f3031e07aba6a55ba2210e13b83c6f43270af5e"
 },
 "docs/REVISION_INDEX.md": {
  "eb7dde3107bfc6581246a6dd873df493d78258195483d9d409afdbdc6c11a5f9": "2809868875e7d7a104a883daab014f62d7eee40abaf5849a393c5b0f9018c6fc",
  "6dcc1b66f46074ee09b7423a5e3f020b63a5bcd3ca5fb6cfce1321c40c37e5d1": "c8875c1729bcfa3392763a78aa5adf0d68c2acf5bf1355757004b65f9c1465d2"
 },
 "docs/읽기안내/레벨1.md": {
  "5568bb81aeea53352d07ae1dbfc767d0be3e9800eb46ffe7fd0951c5faa805ba": "92155f224688f9354342938a7c893390f8ed2cbffef08592b3004a3fbf8d9844",
  "2a6a50f9ac8b0e2237b4d68595a6aae382e681a211cc9917ae88ed0c450eb73e": "35294129b1633db808aee84b776e9b8900cd20a68bcebc8b0fc6387a6762fbaf"
 },
 "docs/읽기안내/레벨2.md": {
  "eb383a90ed22c3c83c06a416ed72dbc870a3b4525d6a992d3b38345e4104dad4": "edaa726c61f769fdae24082f2c584b17dc0361e765d6d3285a70764599a0323e",
  "4300cbf204643ccb88dc2d771e68a40723590fde054dd7f2abad42f6715d0650": "a735aa91606c7f8e8513a7c06633f616ba98c9fb935ce9f936a6c3c9248b6898"
 },
 "docs/읽기안내/레벨3.md": {
  "08ae087453bf78b7582fe139540a6242729b8bd92159f95bac5a268c798a8331": "0e1de6c288e661508c9ca90fc17dd5782f07e98ce79c6c11cb35e26fc3a3ee97",
  "2c2361ce8a8174bc047343659a5724eb28df4910f63b11eb3d243652467b607d": "c8eac08be1b3f8bd0e5b4fdef92057ed8884a2ef6f70a5bac6978909c74d0059"
 },
 "docs/읽기안내/레벨4.md": {
  "e6a0a42a1e021242c687d283ab906926921814cbf14da86135bfe647013f01d0": "c123b29a64b569080492c5bc3679ca139845e434203305ca674f7ac6c5d1b2e5",
  "644e9c262c4cd503f16c810e7ddc5c647d0aa4f3439e40c19d2ef214ea5e5fe8": "55a5bf31df513453fe7a1639e5231e4e24d411bc0e0ed48df71ff4f5415f1fec"
 },
 "docs/읽기안내/레벨5.md": {
  "245e88d688cc80b3242f9a7ca4a400988b597ccc66365aedf80e67d10235e358": "9b793063a0a6c91ae2e55179c16b1a8de051402f349af684e72a163961c54290",
  "1b14b78ef7f2383e1215e8f5cf0ac6a39ee15b1bbc736427f8b7e9553adc5360": "2396611d30efb54f01ab6fd61c4465cdc3184507d5caa8f9a6569ce8a20038f3"
 },
 "en/README.md": {
  "23ab7c53f8e14895497119f16ceafb0c7680c86e81d927d835a26e01276683f1": "a563b2f7be515aca0e7a107bbcfe4f436621de2ab63855c36003286b84372881",
  "6facaecd2484cf4bdf17853720a0eec70099ea37d1d493ad99d0ff8a213e1427": "3c334159b9b3e486b45440d47d07246bfe48f7f5d9adf01eb7769b44cddb5bd1"
 },
 "en/docs/levels/level1.md": {
  "ca0ac7c043aa4269e3ae3758d71bcf463e1fe537b697a024db0d07869e761e23": "7d549ad9d556492a6337f428ae82e0cb27e251ec6829888633375ed8b0a73119",
  "a6489ec8c4506c52d3e2d99cfa31cce09e96ca9fda86a4df515a5ac841d06290": "014f0bc0a913472b1c93800cb2a362072820be1ddd193d81444fc3db7a9d347f"
 },
 "en/docs/levels/level2.md": {
  "b4fac27ca0cdf3882b6dcbad5edeef0a475fc25ffa0a8c0f99d0283db8e40dc6": "de660153b87eb0dc40b26c1ecb806e37a96b6901461f396548ef8f3df2b82098",
  "0bd445c425439a183a876dbc736d0a2147c531456b078e0fbbe737364ec9c932": "1f3f5ad2a17381c51d0ca566b3d07d480b9d411537e14531126ea38c1e71eb1b"
 },
 "en/docs/levels/level3.md": {
  "4c03b6f9d54210328b1db85fbf94694c91744b2b10489e4151db8d38ae5ce115": "61d805dfcf5899200db07a793f1b4da7987468d4b44c2289f17f1b24bd6fdd4c",
  "f630ccf18685cb12eb86e548535a30da6926d691cb65ddaed1380f4e744693b8": "d0e563e3a9f9919e2a7b22e71d1dfff68ed51bca14312361ec9bd6dabf8e64ac"
 },
 "en/docs/levels/level4.md": {
  "80d9275de83c87b85ee652781074a97dc447c1ead9cf1e7a94bc0148ba98396d": "9c5432eba1af819989b77ff7eaaf3d438cbd7fff354c538e80df085a0366d4d1",
  "6a6edcf92a34d7b096fe6c83d2fe41e75dddbe34687db82526c2577329a895b3": "6ef0aaa5fadfc07c970c5e6ce2b08ad2e6797873d7c77a8edb93862a3bedd09f"
 },
 "en/docs/levels/level5.md": {
  "753d1c0d7498246145b1be215c8134e6aa0b5ff4d1579585c9acd9e05dd67887": "d5fc50527b7076e0a9117939a07c1b3574ff1167803c1bb2338b0af23dc55d39",
  "8d39292839e15f570096d90a82906191697ef5265c9291a71ca5886dfeadb9e3": "15b48b5ee22b5811b4a9af5ea51050b6091fd9ddc070ff8fe0e4ef7345ee46f3"
 }
}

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
  if header:
   current=READER_EDITIONS.get(name,{}).get(current,current)
  if current==row['sha256']:continue
  if current!=row['before_sha256']:raise ValueError('Concurrent change: '+name)
  if header and name in READER_EDITIONS:
   formatted=layout_document(name,d)
   if READER_EDITIONS[name].get(sha(formatted))==row['sha256']:
    d=formatted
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
