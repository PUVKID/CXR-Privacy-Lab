"""Standalone 13차 command router. No source import from any previous study round."""
from __future__ import annotations
import argparse,json,os,sys,traceback
from pathlib import Path
from cxr13.core import Log,validate_root


def main():
 p=argparse.ArgumentParser()
 p.add_argument('command',choices=('preflight','run','dashboard','report','selftest'))
 p.add_argument('--root',required=True,type=Path)
 p.add_argument('--workers',type=int,default=4)
 args=p.parse_args()
 root=validate_root(args.root)
 vendor=root/'vendor'
 if vendor.is_dir():sys.path.insert(0,str(vendor))
 project=root.parent/'연구 자료'
 if args.command=='preflight':
  from cxr13.pipeline import preflight
  preflight(root,project,Log(root))
 elif args.command=='run':
  from cxr13.pipeline import run
  run(root,project,workers=args.workers)
 elif args.command=='dashboard':
  from cxr13.dashboard import main as dashboard
  dashboard(root)
 elif args.command=='report':
  from cxr13.core import conditions,read_json,experiment_fingerprint
  from cxr13.report import write_reports
  levels=read_json(root/'work/calibration/levels.json')
  if not levels:raise RuntimeError('No calibration result yet')
  fingerprint=experiment_fingerprint(root,levels)
  state=read_json(root/'work/queue/state.json') or {}
  if state.get('fingerprint')!=fingerprint:raise RuntimeError('현재 코드·설정과 실행 상태가 달라 결과 내보내기를 거부했습니다')
  write_reports(root,conditions(levels['pairs']),Log(root),fingerprint=fingerprint)
 elif args.command=='selftest':
  import unittest
  # 새 회귀 검사도 포함하여 설치 전에 전체 로컬 검사 묶음을 확인합니다.
  suite=unittest.defaultTestLoader.discover(str(Path(__file__).parent/'tests'),pattern='test*.py',top_level_dir=str(Path(__file__).parent))
  result=unittest.TextTestRunner(verbosity=2).run(suite)
  if not result.wasSuccessful():raise SystemExit(1)

if __name__=='__main__':
 try:main()
 except KeyboardInterrupt as e:
  print('Interrupted safely:',e,flush=True);raise SystemExit(130)
 except Exception as e:
  print('CXR13 FAILED:',type(e).__name__,str(e),flush=True)
  traceback.print_exc();raise SystemExit(1)
