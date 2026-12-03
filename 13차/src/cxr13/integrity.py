"""조건·단계·가중치·평가·최종 완료 기록을 같은 실행 계약으로 검증합니다."""
from __future__ import annotations
import json
import math
import re
import stat
from pathlib import Path
from .core import SCHEMA, digest_object, sha

PHASES = ('verification', 'retrieval_phase1', 'retrieval_phase2')
DATASETS = ('NIH', 'COVID19')


def checked_file(path):
    path = Path(path)
    for parent in (path, *path.parents):
        info = parent.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
            raise ValueError('연결 경로는 평가 근거로 사용하지 않습니다: ' + str(path))
    if not path.is_file():
        raise ValueError('평가 근거가 일반 파일이 아닙니다: ' + str(path))
    return path


def load_record(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('JSON 중복 키를 거절합니다: ' + key)
            result[key] = value
        return result
    text = checked_file(path).read_bytes().decode('utf-8-sig', 'strict')
    value = json.loads(text, object_pairs_hook=unique,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError('비유한 JSON 값')))
    if not isinstance(value, dict):
        raise ValueError('평가 기록은 JSON 객체여야 합니다.')
    return value


def condition_folder(root, condition):
    cid = condition.get('id')
    if not isinstance(cid, str) or not re.fullmatch(r'(original|blur|mosaic)_\d{3}', cid):
        raise ValueError('허용된 조건 ID가 아닙니다.')
    return Path(root) / 'work/runs' / cid


def phase_bindings(root, condition, fingerprint):
    folder = condition_folder(root, condition)
    weights, seals = {}, {}
    for phase in PHASES:
        marker = folder / phase / 'complete.json'
        record = load_record(marker)
        weight = checked_file(folder / phase / 'selected_weights.pth')
        actual = sha(weight)
        if (weight.stat().st_size == 0 or record.get('schema') != SCHEMA or record.get('condition') != condition['id'] or
            record.get('phase') != phase or record.get('fingerprint') != fingerprint or
            record.get('completed') is not True or record.get('weight_sha256') != actual):
            raise ValueError('단계 완료·조건·가중치 결합이 다릅니다: ' + phase)
        if digest_object(record.get('condition_definition')) != digest_object(condition):
            raise ValueError('단계 전체 조건 정의가 다릅니다: ' + phase)
        initial = checked_file(Path(root) / 'work/initialization/resnet50_imagenet_v1.safe.pt')
        if record.get('imagenet_sha256') != sha(initial):
            raise ValueError('단계 ImageNet 초기화 SHA가 다릅니다: ' + phase)
        if record.get('stage_ready_sha256') != sha(checked_file(Path(root) / '학습데이터' / condition['id'] / 'READY.json')):
            raise ValueError('단계 준비 완료 SHA가 다릅니다: ' + phase)
        if record.get('history_sha256') != sha(checked_file(folder / phase / 'history.jsonl')):
            raise ValueError('단계 이력 SHA가 다릅니다: ' + phase)
        previous = weights.get('retrieval_phase1') if phase == 'retrieval_phase2' else None
        if record.get('previous_phase_sha256') != previous:
            raise ValueError('이전 단계 가중치 결합이 다릅니다: ' + phase)
        weights[phase], seals[phase] = actual, sha(marker)
    return weights, seals


def evaluation_binding(root, condition, fingerprint):
    weights, seals = phase_bindings(root, condition, fingerprint)
    return {'schema': SCHEMA, 'id': condition['id'], 'condition': condition,
            'fingerprint': fingerprint, 'weights': weights, 'phase_seals': seals}


def check_binding(value, binding):
    for key, expected in binding.items():
        if key not in value or digest_object(value[key]) != digest_object(expected):
            raise ValueError('평가 바인딩이 다릅니다: ' + key)


def _number(record, key, lower=None, upper=None):
    value = record.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('미측정·비유한 평가값: ' + key)
    if lower is not None and value < lower or upper is not None and value > upper:
        raise ValueError('평가값 범위를 벗어났습니다: ' + key)
    return value


def validate_metrics(value, weights, allow_partial=False):
    observed = 0
    for dataset in DATASETS:
        tasks = value.get(dataset)
        if not isinstance(tasks, dict):
            raise ValueError('데이터셋 평가가 없습니다: ' + dataset)
        if set(tasks) - {'verification', 'retrieval'}:
            raise ValueError('알 수 없는 평가 과제입니다: ' + dataset)
        for task, phase in (('verification', 'verification'), ('retrieval', 'retrieval_phase2')):
            if allow_partial and task not in tasks:
                continue
            row = tasks.get(task)
            if not isinstance(row, dict) or row.get('weight_sha256') != weights[phase]:
                raise ValueError('과제·모델 SHA 결합이 다릅니다: ' + dataset + '/' + task)
            observed += 1
            keys = ('auc', 'accuracy', 'precision', 'recall', 'specificity', 'f1') if task == 'verification' else ('precision_at_1', 'map_at_r', 'r_precision')
            for key in keys:
                _number(row, key, 0, 1)
            if task == 'verification':
                _number(row, 'n_pairs', 1)
                for name in ('bootstrap_author', 'bootstrap_corrected'):
                    ci = row.get(name)
                    if not isinstance(ci, dict) or _number(ci, 'low', 0, 1) > _number(ci, 'high', 0, 1):
                        raise ValueError('AUC 신뢰구간이 잘못됐습니다.')
            else:
                _number(row, 'eligible_queries', 1)
                if row.get('source') != 'exact_source_index_excluded_FAISS_flatL2':
                    raise ValueError('검색 주지표의 자기 인덱스 제외 정책이 다릅니다.')
                custom = row.get('custom_attack_failure')
                if not isinstance(custom, dict) or custom.get('definition') != '100*(1-primary_precision_at_1)':
                    raise ValueError('사용자 정의 공격 실패율이 주지표와 결합되지 않았습니다.')
                failure = _number(custom, 'attack_failure_at_1_pct', 0, 100)
                if not math.isclose(failure, 100 * (1 - row['precision_at_1']), rel_tol=1e-12, abs_tol=1e-12):
                    raise ValueError('공격 실패율과 주 P@1이 일치하지 않습니다.')
                _number(custom, 'chance_adjusted_attack_failure_at_1_pct', 0, 100)
                if not isinstance(custom.get('warning'), str) or not custom['warning']:
                    raise ValueError('사용자 정의 지표 해석 한계가 없습니다.')
                auxiliary = row.get('author_first_skip_auxiliary')
                if not isinstance(auxiliary, dict) or not auxiliary.get('policy'):
                    raise ValueError('저자 보조 비교 정책이 없습니다.')
                for key in ('precision_at_1', 'map_at_r', 'r_precision'):
                    _number(auxiliary, key, 0, 1)
                _number(row, 'tied_top_distance_queries', 0)
    if not observed:
        raise ValueError('관측된 평가 과제가 없습니다.')


def validate_evaluation(root, condition, fingerprint, require_condition_complete=False):
    folder = condition_folder(root, condition)
    binding = evaluation_binding(root, condition, fingerprint)
    result_path = folder / 'evaluation_results.json'
    result = load_record(result_path)
    seal = load_record(folder / 'evaluation_complete.json')
    check_binding(result, binding)
    check_binding(seal, binding)
    if result.get('completed') is not True or seal.get('completed') is not True:
        raise ValueError('미완료 평가를 완료 결과로 사용할 수 없습니다.')
    if seal.get('result_sha256') != sha(result_path):
        raise ValueError('평가 원문과 완료 seal SHA가 다릅니다.')
    validate_metrics(result, binding['weights'])
    if require_condition_complete:
        if validate_condition_complete(root, condition, fingerprint, evaluation=result) is None:
            raise ValueError('조건 전체 완료 근거가 없습니다.')
    return result


def validate_condition_complete(root, condition, fingerprint, evaluation=None):
    folder = condition_folder(root, condition)
    path = folder / 'condition_complete.json'
    if not path.exists():
        return None
    record = load_record(path)
    binding = evaluation_binding(root, condition, fingerprint)
    if (record.get('schema') != SCHEMA or record.get('completed') is not True or
        record.get('id') != condition['id'] or record.get('fingerprint') != fingerprint or
        record.get('weights') != binding['weights']):
        raise ValueError('조건 완료 바인딩이 다릅니다.')
    ready = checked_file(Path(root) / '학습데이터' / condition['id'] / 'READY.json')
    if record.get('stage_ready_sha256') != sha(ready):
        raise ValueError('조건 준비 완료 SHA가 다릅니다.')
    if record.get('evaluation_sha256') != sha(checked_file(folder / 'evaluation_results.json')):
        raise ValueError('조건 완료와 평가 SHA가 다릅니다.')
    if evaluation is None:
        evaluation = validate_evaluation(root, condition, fingerprint)
    return evaluation
