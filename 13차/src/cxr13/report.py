"""Source-backed csv, curves, representative-image gallery, privacy/utility comparison."""
from __future__ import annotations
import csv, html, json, math
from pathlib import Path
from .core import read_json, atomic_json, sha
from .integrity import checked_file, condition_folder, load_record, validate_condition_complete


def _read_jsonl(path):
 text=checked_file(path).read_bytes().decode('utf-8','strict')
 parts=text.split('\n')
 if parts[-1]=='':parts.pop()
 records=[json.loads(part) for part in parts]
 for row in records:
  if not isinstance(row,dict):raise ValueError('학습 이력 행이 객체가 아닙니다.')
  for key in ('epoch','loss','validation_loss','validation_map_at_r'):
   value=row.get(key)
   if key in ('epoch','loss') or value is not None:
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
     raise ValueError('학습 이력 필수값·유한값 오류: '+key)
 return records


def collect_confirmed(root,conditions,fingerprint=None):
 # 대상 전체를 먼저 검증하여 뒤쪽 조건의 손상 때문에 부분 보고서가 생기지 않게 합니다.
 root=Path(root)
 if fingerprint is None:fingerprint=load_record(root/'work/queue/state.json').get('fingerprint')
 if not isinstance(fingerprint,str) or not fingerprint:raise ValueError('현재 지문 없이 보고서를 만들 수 없습니다.')
 confirmed=[];ids=set()
 for condition in conditions:
  cid=condition['id'];model=condition_folder(root,condition)
  if cid in ids:raise ValueError('보고서 조건 ID 중복')
  ids.add(cid)
  if not (model/'condition_complete.json').exists():
   if (model/'evaluation_results.json').exists() or (model/'evaluation_complete.json').exists():
    raise ValueError('조건 전체 완료 seal 없는 평가 수출을 거절합니다: '+cid)
   continue
  ev=validate_condition_complete(root,condition,fingerprint)
  histories={}
  for phase in ('verification','retrieval_phase1','retrieval_phase2'):
   seal=load_record(model/phase/'complete.json');history=model/phase/'history.jsonl'
   if not seal.get('history_sha256') or seal['history_sha256']!=sha(checked_file(history)):
    raise ValueError('완료 단계 학습 이력 SHA 불일치: '+cid+'/'+phase)
   histories[phase]=_read_jsonl(history)
  confirmed.append((condition,ev,histories))
 return confirmed


def write_reports(root,conditions,log=None,fingerprint=None):
 root=Path(root);confirmed=collect_confirmed(root,conditions,fingerprint)
 # Headless plotting; never creates hypothetical or interpolated measurements.
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 dest=root/'결과그래프';dest.mkdir(parents=True,exist_ok=True)
 folder=root/'개별그래프';folder.mkdir(parents=True,exist_ok=True)
 all_rows=[];custom_rows=[];table=[]
 for c,ev,histories in confirmed:
  cid=c['id'];model=root/'work/runs'/cid
  for dataset in ('NIH','COVID19'):
   ver=ev.get(dataset,{}).get('verification',{});ret=ev.get(dataset,{}).get('retrieval',{})
   if not ver or not ret:continue
   row={'condition':cid,'mode':c['mode'],'level':c['level'],'strength':c['strength'],
     'dataset':dataset,'verification_auc':ver['auc'],'verification_accuracy':ver['accuracy'],
     'verification_precision':ver['precision'],'verification_recall':ver['recall'],
     'verification_specificity':ver['specificity'],'verification_f1':ver['f1'],
     'auc_ci_author_low':ver['bootstrap_author']['low'],'auc_ci_author_high':ver['bootstrap_author']['high'],
     'auc_ci_corrected_low':ver['bootstrap_corrected']['low'],'auc_ci_corrected_high':ver['bootstrap_corrected']['high'],
     'n_pairs':ver['n_pairs'],'search_precision_at_1':ret['precision_at_1'],
     'search_map_at_r':ret['map_at_r'],'search_r_precision':ret['r_precision'],
     'eligible_queries':ret['eligible_queries'],'self_exclusion':ret['source'],
     'top_distance_tie_queries':ret['tied_top_distance_queries'],
     'calibration_gap_pct':c.get('calibration',{}).get('calibration_gap_pct')}
   all_rows.append(row)
   custom=ret['custom_attack_failure'];auxiliary=ret['author_first_skip_auxiliary']
   custom_rows.append({'condition':cid,'mode':c['mode'],'level':c['level'],'strength':c['strength'],'dataset':dataset,
    'primary_precision_at_1':ret['precision_at_1'],**custom,
    'author_first_skip_auxiliary_P1':auxiliary['precision_at_1'],
    'author_first_skip_auxiliary_map_at_r':auxiliary['map_at_r'],
    'author_first_skip_auxiliary_r_precision':auxiliary['r_precision'],'auxiliary_policy':auxiliary['policy']})
  # Per-condition epoch curves (training/validation loss + retrieval mAP@R).
  stage=folder/cid;stage.mkdir(parents=True,exist_ok=True)
  fig,axes=plt.subplots(1,2,figsize=(13,4))
  for task,name in [('verification','Patient verification loss'),('retrieval_phase1','Retrieval head'),('retrieval_phase2','Retrieval full')]:
   records=histories[task]
   if not records:continue
   epochs=[v['epoch'] for v in records]
   ys=[v['loss'] for v in records]
   axes[0].plot(epochs,ys,label=name+' training')
   values=[v.get('validation_loss') for v in records]
   if all(v is not None for v in values):axes[0].plot(epochs,values,label=name+' validation')
   maps=[v.get('validation_map_at_r') for v in records]
   if all(v is not None for v in maps):axes[1].plot(epochs,maps,label=name)
  axes[0].set(xlabel='Epoch',ylabel='Loss',title=f'{cid} training loss')
  axes[1].set(xlabel='Epoch',ylabel='mAP@R',title=f'{cid} retrieval validation')
  for ax in axes:ax.grid(alpha=.25);ax.legend(loc='best') if ax.get_legend_handles_labels()[0] else None
  fig.tight_layout();fig.savefig(stage/'learning_curves.png',dpi=180)
  fig.savefig(stage/'learning_curves.svg');plt.close(fig)
  table.append(cid)
 if all_rows:
  out=dest/'CXR13_실제측정_전체결과.csv'
  with out.open('w',encoding='utf-8-sig',newline='') as f:
   wr=csv.DictWriter(f,fieldnames=list(all_rows[0]));wr.writeheader();wr.writerows(all_rows)
 if custom_rows:
  with (dest/'CXR13_사용자정의_공격실패율.csv').open('w',encoding='utf-8-sig',newline='') as f:
   wr=csv.DictWriter(f,fieldnames=list(custom_rows[0]));wr.writeheader();wr.writerows(custom_rows)
 for dataset in ('NIH','COVID19'):
  subset=[r for r in all_rows if r['dataset']==dataset]
  if not subset:continue
  fig,axes=plt.subplots(2,2,figsize=(13,9))
  for mode in ('blur','mosaic'):
   data=sorted([v for v in subset if v['mode']==mode],key=lambda v:v['level'])
   if not data:continue
   x=[v['level'] for v in data]
   for ax,key,title in zip(axes.ravel(),['verification_auc','search_precision_at_1','search_r_precision','search_map_at_r'],
       ['Verification AUC','Search precision@1','Search R-Precision','Search mAP@R']):
    ax.plot(x,[v[key] for v in data],marker='o',markersize=3,label=mode)
    ax.set(title=title,xlabel='Measured paired severity level')
    ax.grid(alpha=.25)
  original=next((r for r in subset if r['mode']=='original'),None)
  if original:
   for ax,key in zip(axes.ravel(),['verification_auc','search_precision_at_1','search_r_precision','search_map_at_r']):
    ax.axhline(original[key],linestyle='--',label='original')
  for ax in axes.ravel():
   if ax.get_legend_handles_labels()[0]:ax.legend()
  fig.suptitle(dataset+' | completed results only')
  fig.tight_layout();fig.savefig(dest/(dataset+'_41조건_실측.png'),dpi=180)
  fig.savefig(dest/(dataset+'_41조건_실측.svg'));plt.close(fig)
  fig,ax=plt.subplots(figsize=(8,4))
  for mode in ('original','blur','mosaic'):
   values=sorted([r for r in custom_rows if r['dataset']==dataset and r['mode']==mode],key=lambda r:r['level'])
   if values:ax.plot([r['level'] for r in values],[r['attack_failure_at_1_pct'] for r in values],marker='o',label=mode)
  ax.set(xlabel='Measured paired severity level',ylabel='Attack failure (%)',title=dataset+' custom attack failure; not anonymity')
  if ax.get_legend_handles_labels()[0]:ax.legend()
  fig.tight_layout();fig.savefig(dest/(dataset+'_사용자정의_공격실패율.png'),dpi=180);plt.close(fig)
 # Local gallery with every actually finished representative figure, never display an uncompleted score.
 markup=['<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>CXR13 Results</title>',
         '<style>body{font-family:Arial,\"Malgun Gothic\",sans-serif;max-width:1150px;margin:auto;padding:25px;background:#f7f9fd;color:#1c2736}article{background:white;border:1px solid #dce2ee;border-radius:12px;padding:14px;margin:16px 0}img{width:100%;max-width:920px;object-fit:contain}a{color:#1758be}</style></head><body>',
         '<h1>CXR13 환자 재식별 연구 결과</h1><p>조건 전체 완료 seal로 검증한 결과만 표시합니다. 사용자 정의 공격 실패율은 별도 CSV이며 공식 주지표·익명성 보증이 아닙니다.</p>']
 for c,ev,_ in confirmed:
  cid=c['id']
  im=root/'대표사진'/cid
  if not im.exists():continue
  markup.append(f'<article><h2>{html.escape(cid)}</h2>')
  if ev.get('completed'):
   for dataset in ('NIH','COVID19'):
    v=ev[dataset]['verification'];r=ev[dataset]['retrieval']
    markup.append(f'<p>{dataset} | AUC 원값 {v["auc"]!r} | P@1 원값 {r["precision_at_1"]!r} | mAP@R 원값 {r["map_at_r"]!r} | R-Precision 원값 {r["r_precision"]!r}</p>')
  else:markup.append('<p>평가 미완료 · 수치 미표시</p>')
  for data in ('NIH_ChestXray14','COVID19'):
   filename=im/(data+'_before_after.png')
   if filename.is_file():
    checked_file(filename)
    uri=filename.relative_to(root).as_posix()
    markup.append(f'<p>{html.escape(data)}</p><img alt="Original versus transformed" src="../{html.escape(uri)}">')
  markup.append('</article>')
 markup.append('</body></html>')
 gallery=root/'결과조회/사진_결과_갤러리.html';gallery.parent.mkdir(parents=True,exist_ok=True)
 gallery.write_text('\n'.join(markup),encoding='utf-8')
 if log:log('실측 보고서 갱신',len(all_rows),'rows',dest,'gallery',gallery)
 return len(all_rows)
