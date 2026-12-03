"""Premium-style Korean PowerShell terminal readout. Q closes viewer ONLY."""
from __future__ import annotations
import json,os,subprocess,sys,time,math
from datetime import datetime,timedelta,timezone
from pathlib import Path
from .core import read_json,atomic_json

KST=timezone(timedelta(hours=9))

def fmt(v,pct=False):
 if v is None:return '--'
 try:
  value=float(v)
  if not math.isfinite(value):return '--'
  return (f'{value*100:.1f}%' if pct else f'{value:.6g}')
 except (ValueError,TypeError):return '--'


def bar(done,total,width=55):
 completed=min(width,int(width*max(0,done)/max(1,total)))
 return '█'*completed+'░'*(width-completed)

def gpu_info():
 try:
  s=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu',
                             '--format=csv,noheader,nounits'],timeout=5,stderr=subprocess.DEVNULL)
  return [c.strip() for c in s.decode('utf-8','replace').splitlines()[0].split(',')]
 except Exception:return []

def render(root,stats,last):
 state=read_json(root/'work/queue/state.json') or {}
 items=state.get('conditions',[])
 rows={x['id']:x for x in items}
 completed=sum(v.get('status')=='completed' for v in items)
 active=state.get('current')
 if not active:
  active=next((c['id'] for c in items if c.get('status') in ('training','evaluating','materializing','failed')),None)
 current=rows.get(active) if active else None
 p=read_json(root/'work/progress.json') or {}
 expected_phase=('materializing' if current and current.get('status')=='materializing' else (current or {}).get('phase'))
 # 다른 조건·단계 또는 종료된 실행의 마지막 수치를 현재 학습으로 표시하지 않습니다.
 if state.get('status')!='running' or p.get('condition')!=active or p.get('phase')!=expected_phase:p={} 
 lines=[];add=lines.append
 def divider():add('─'*102)
 add('╔'+'═'*102+'╗')
 add('║   C X R 1 3  ·  독립 재식별 연구 실시간 PowerShell 대시보드'.ljust(102)+'║')
 add('╚'+'═'*102+'╝')
 add('  '+datetime.now(KST).strftime('%Y-%m-%d %H:%M:%S KST')+
     '  | NIH 학습·검증 + COVID-19 외부시험  |  다른 차수 모델/소스 미사용')
 divider()
 add(' 01  전체:  '+bar(completed,41,55)+'  '+str(completed)+'/41 완료')
 counts={s:sum(x.get('status')==s for x in items) for s in ('pending','materializing','training','evaluating','completed','failed')}
 add('     '+ '  '.join(f'{k}: {v}' for k,v in counts.items()))
 divider()
 add(' 02  현재 실험  '+str(active or '없음')+'  / 전체 상태 '+str(state.get('status','미실행')))
 add('     저장된 관측 기록입니다. 이 화면은 학습 프로세스 생존을 증명하지 않습니다.')
 add('     현재 단계 '+str(p.get('phase','--'))+'  |  epoch '+str(p.get('epoch','--'))+' / '+str(p.get('epochs','--'))+
     '  |  step '+str(p.get('step',p.get('done','--')))+' / '+str(p.get('steps',p.get('total','--'))))
 add('     '+bar(p.get('step',p.get('done',0)) or 0,p.get('steps',p.get('total',0)) or 1,70))
 add('     LOSS '+fmt(p.get('loss'))+'   LR '+fmt(p.get('learning_rate'))+'   전체 스텝 '+str(p.get('global_step','--')))
 if last is not None and p.get('global_step') is not None and last[0]==active:
  dt=time.monotonic()-last[2]
  inc=p['global_step']-last[1]
  if dt>0 and inc>0:add(f'     최근 {dt:.1f}초 관측 처리량: {inc/dt:.3f} 배치/초')
 divider()
 add(' 03  원본 논문 평가: AUC / Accuracy / FAISS P@1 / mAP@R / R-Precision')
 if active:
  ev=read_json(root/'work/runs'/active/'evaluation_results.json') or {}
  for name in ('NIH','COVID19'):
   v=ev.get(name,{}).get('verification',{});r=ev.get(name,{}).get('retrieval',{});custom=r.get('custom_attack_failure',{})
   add(f'     {name:<7} AUC {fmt(v.get("auc"))} / ACC {fmt(v.get("accuracy"),True)}'
       f' | Search P@1 {fmt(r.get("precision_at_1"),True)} / mAP@R {fmt(r.get("map_at_r"))}')
   add(f'             1순위 공격 실패율 {fmt(custom.get("attack_failure_at_1_pct"))}점'
       f' | chance 보정 {fmt(custom.get("chance_adjusted_attack_failure_at_1_pct"))}점'
       f' | 해당 공격 실패율 · 익명성 보증 아님')
 divider()
 add(' 04  블러 vs 모자이크 각 20단계 · 원영상 변형 완료 후 학습')
 add('     단계  블러 σ      타일 크기     보정 nMSE차이%  블러 상태    모자이크 상태  NIH P@1(블러/모자이크)')
 levels=(read_json(root/'work/calibration/levels.json') or {}).get('pairs',[])
 for level in levels:
  n=level['level'];bi=f'blur_{n:03d}';mi=f'mosaic_{n:03d}'
  b=rows.get(bi,{});m=rows.get(mi,{})
  def p1(cid):return (read_json(root/'work/runs'/cid/'evaluation_results.json') or {}).get('NIH',{}).get('retrieval',{}).get('precision_at_1')
  add(f'     {n:02d}   {level["blur_sigma"]:8.4f}   {level["mosaic_tile"]:11d}       {level["calibration_gap_pct"]:6.2f}    '
      f'{b.get("status","대기")[:10]:10s}  {m.get("status","대기")[:10]:10s}    {fmt(p1(bi))}/{fmt(p1(mi))}')
 divider()
 if stats:
  add(f' 05  RTX4090 실제 GPU: 이용 {stats[0]}%  VRAM {stats[1]}/{stats[2]} MiB  온도 {stats[3]}°C')
 else:add(' 05  GPU 계측 대기/실패')
 add(' 06  산출물: 학습데이터/조건별 · 대표사진/조건별 · 개별그래프/조건별 · 결과그래프/ · 결과조회/')
 divider()
 add(' [P] 현재 단계 체크포인트 중단 요청  [R] 자체 결과에서 재개  [Q] 화면만 종료')
 add(' ※ 저장된 성능만 표시. 백분율은 소수 첫째 자리 반올림입니다. 공격 실패율은 비식별화 보증이 아닙니다.')
 return '\n'.join(lines),(active,p.get('global_step',0),time.monotonic()),state


def _manager_live(root):
 if os.name!='nt':return False
 cmd=("@(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
      "Where-Object {$_.CommandLine -like '*13차*run13.py*run*'} | "
      "Select-Object -ExpandProperty ProcessId) | ConvertTo-Json -Compress")
 try:
  out=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],timeout=12)
  return bool(out.strip() and out.strip()!=b'[]' and out.strip()!=b'null')
 except Exception:raise RuntimeError('Cannot verify existing 13차 manager; refuse resume')


def do_resume(root,state):
 if _manager_live(root):return '학습 관리자가 이미 실행 중입니다.'
 if state.get('status') not in ('stopped','failed','ready'):
  return '중지/실패/준비 상태만 재개할 수 있습니다.'
 errors=[str(v.get('error','')).lower() for v in state.get('conditions',[]) if v.get('status')=='failed']
 if any(any(t in err for t in ('outofmemory','out of memory','nan','floatingpointerror')) for err in errors):
  return 'GPU OOM/NaN 원인을 수정하지 않아 재개를 막았습니다.'
 (root/'work/STOP_REQUESTED').unlink(missing_ok=True)
 for m in (root/'work/runs').glob('*/STOP_REQUESTED') if (root/'work/runs').exists() else []:
  m.unlink(missing_ok=True)
 program=root/'src/run13.py'
 logs=root/'work/logs';logs.mkdir(parents=True,exist_ok=True)
 f=(logs/'manager_resume.log').open('ab')
 try:
  p=subprocess.Popen([sys.executable,'-B','-X','utf8','-u',str(program),'run','--root',str(root)],
      cwd=root,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
      creationflags=(subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0))
 finally:f.close()
 return f'13차 관리자를 PID {p.pid}로 재개 요청했습니다.'


def main(root):
 if os.name=='nt':
  os.system('')
  try:import msvcrt
  except ImportError:msvcrt=None
 else:msvcrt=None
 prev=None;info=[];last_gpu=0;message=''
 while True:
  if time.monotonic()-last_gpu>3:
   info=gpu_info();last_gpu=time.monotonic()
  view,prev,state=render(root,info,prev)
  print('\033[H\033[2J'+view+'\n'+(message or ''),flush=True)
  message=''
  start=time.monotonic()
  while time.monotonic()-start<2:
   if msvcrt and msvcrt.kbhit():
    key=msvcrt.getwch().lower()
    if key=='q':return
    if key=='p':
     (root/'work/STOP_REQUESTED').parent.mkdir(parents=True,exist_ok=True)
     (root/'work/STOP_REQUESTED').touch(exist_ok=True)
     message='다음 배치에서 저장 후 중단을 요청했습니다.'
    if key=='r':
     try:message=do_resume(root,state)
     except Exception as e:message='재개 거부: '+str(e)
    break
   time.sleep(.1)
