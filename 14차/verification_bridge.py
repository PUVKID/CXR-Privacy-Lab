"""읽기 전용 대시보드의 완료 결과 확인. 학습·모델 로딩은 실행하지 않습니다."""
import json
from pathlib import Path
import sys


def main():
    request = json.loads(sys.stdin.buffer.read(1024 * 1024).decode('utf-8'))
    root = Path(request['root']).resolve()
    source = Path(__file__).resolve().parent.parent / '13차' / 'src'
    sys.path.insert(0, str(source))
    from cxr13.integrity import load_record, validate_condition_complete
    from cxr13.core import conditions, experiment_fingerprint
    calibration = load_record(root / 'work/calibration/levels.json')
    canonical = next(item for item in conditions(calibration['pairs']) if item['id'] == request['condition']['id'])
    if canonical != request['condition']:
        raise ValueError('현재 보정값과 요청한 조건이 다릅니다.')
    if experiment_fingerprint(root, calibration) != request['fingerprint']:
        raise ValueError('현재 소스·보정·실행 환경 지문이 다릅니다.')
    # 자바스크립트에서 사라진 원본 0.0의 숫자 표현도 13차 정의로 복원합니다.
    result = validate_condition_complete(root, canonical, request['fingerprint'])
    if result is None:
        raise ValueError('조건 전체 완료 기록이 없습니다.')
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
