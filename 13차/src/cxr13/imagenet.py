"""공식 ImageNet 단일 파일을 검증하여 안전한 Tensor 저장 형식으로 변환합니다.

10차에서 검토한 제한적 변환 방식을 이 독립 패키지 안에 이식했습니다.
이전 차수의 코드나 CXR 가중치를 실행 중 가져오지 않습니다.
"""
from collections import OrderedDict
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import torch
from torchvision.models import resnet50
from .core import atomic_bytes, atomic_json, read_json, sha

SOURCE_URL = 'https://download.pytorch.org/models/resnet50-19c8e357.pth'
SOURCE_SHA256 = '19c8e3572231adff6824a2da93fd67b5986919a2e65f8b6007eab4edee220097'
SOURCE_BYTES = 102502400


def validate_legacy_bytes(blob):
    if len(blob) != SOURCE_BYTES or hashlib.sha256(blob).hexdigest() != SOURCE_SHA256:
        raise ValueError('허용된 공식 ImageNet 파일의 전체 SHA256·크기와 다릅니다.')


@lru_cache(maxsize=1)
def _expected_spec():
    # 구조 검사 때문에 CPU 난수열이나 실제 가중치 메모리를 소비하지 않습니다.
    with torch.device('meta'):
        state = resnet50(weights=None).state_dict()
    return {name: (value.shape, value.dtype) for name, value in state.items()}


def validate_state(state):
    if not isinstance(state, (dict, OrderedDict)):
        raise ValueError('ImageNet 결과가 state_dict가 아닙니다.')
    expected = _expected_spec()
    without_counters = {name for name in expected if not name.endswith('num_batches_tracked')}
    if set(state) not in (set(expected), without_counters):
        raise ValueError('공식 ResNet-50 키 집합이 다릅니다.')
    for name, value in state.items():
        if type(value) is not torch.Tensor or value.device.type != 'cpu':
            raise ValueError('안전한 일반 CPU Tensor만 허용합니다: ' + name)
        shape, dtype = expected[name]
        if value.shape != shape or value.dtype != dtype or not torch.isfinite(value).all():
            raise ValueError('ImageNet tensor의 형상·자료형·유한성 검사 실패: ' + name)


def convert_legacy_bytes(blob):
    """전체 해시가 고정된 바이트만 별도 작업자의 임시 핸들에서 읽습니다."""
    validate_legacy_bytes(blob)
    if __name__ != '__main__':
        raise RuntimeError('legacy 역직렬화는 전용 subprocess에서만 허용합니다.')
    work = Path(__file__).resolve().parents[2] / 'work/imagenet_conversion'
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='worker-', dir=work) as directory:
        previous = tempfile.tempdir
        tempfile.tempdir = directory
        try:
            with tempfile.TemporaryFile(mode='w+b', dir=directory) as handle:
                handle.write(blob)
                handle.flush()
                handle.seek(0)
                validate_legacy_bytes(handle.read())
                handle.seek(0)
                original = torch.load(handle, map_location='cpu', weights_only=False)
        finally:
            tempfile.tempdir = previous
    if not isinstance(original, (dict, OrderedDict)):
        raise ValueError('공식 legacy 파일의 반환 형식이 다릅니다.')
    state = OrderedDict()
    for name, value in original.items():
        if type(value) not in (torch.Tensor, torch.nn.Parameter) or value.device.type != 'cpu':
            raise ValueError('허용하지 않은 legacy Tensor 하위 자료형입니다.')
        state[name] = value.detach().cpu()
    validate_state(state)
    stream = io.BytesIO()
    torch.save(state, stream)
    safe = stream.getvalue()
    restored = torch.load(io.BytesIO(safe), map_location='cpu', weights_only=True)
    validate_state(restored)
    if (list(original) != list(state) or list(state) != list(restored)
            or not all(torch.equal(original[k], state[k]) and torch.equal(state[k], restored[k])
                       for k in state)):
        raise ValueError('저장 표현 변환 전후의 모든 tensor가 같지 않습니다.')
    return safe, {'source_url': SOURCE_URL, 'source_sha256': SOURCE_SHA256,
        'source_bytes': SOURCE_BYTES, 'converted_sha256': hashlib.sha256(safe).hexdigest(),
        'converted_bytes': len(safe), 'all_tensors_equal': True,
        'keys_shapes_dtypes_finite_checked': True,
        'conversion': '고정 공식 파일의 Parameter 표현만 일반 CPU Tensor로 변환'}


def safe_imagenet_weights(raw_path: Path) -> Path:
    """공식 원파일 또는 그 원파일에 결합된 안전 캐시 경로를 받습니다."""
    source = Path(raw_path)
    if source.name.endswith('.safe.pt'):
        source = source.with_name(source.name[:-len('.safe.pt')] + '.pth')
    if source.suffix != '.pth':
        raise ValueError('공식 ImageNet .pth 원파일 경로가 필요합니다.')
    # 안전 캐시가 있어도 원파일을 보존하고 전체 해시를 확인합니다.
    if not source.is_file() or source.stat().st_size != SOURCE_BYTES or sha(source) != SOURCE_SHA256:
        raise ValueError('공식 ImageNet 원파일의 전체 SHA256·크기가 다릅니다.')
    safe = source.with_name(source.stem + '.safe.pt')
    receipt = source.with_name(source.stem + '.safe.json')
    if safe.exists() or receipt.exists():
        record = read_json(receipt)
        if (not safe.is_file() or not isinstance(record, dict)
                or record.get('source_url') != SOURCE_URL
                or record.get('source_sha256') != SOURCE_SHA256
                or record.get('source_bytes') != SOURCE_BYTES
                or record.get('all_tensors_equal') is not True
                or record.get('keys_shapes_dtypes_finite_checked') is not True
                or record.get('converted_bytes') != safe.stat().st_size
                or record.get('converted_sha256') != sha(safe)):
            raise ValueError('ImageNet 안전 캐시의 출처·무결성 검사가 실패했습니다.')
    else:
        blob = source.read_bytes()
        validate_legacy_bytes(blob)
        argv = [sys.executable, '-B', '-X', 'utf8', '-m', 'cxr13.imagenet']
        result = subprocess.run(argv, input=blob, capture_output=True, timeout=180,
            cwd=Path(__file__).resolve().parents[1], check=False)
        if result.returncode:
            raise RuntimeError('고정 ImageNet 변환 작업자 실패: ' +
                result.stderr[-5000:].decode('utf-8', 'replace'))
        marker = b'IMAGENET_CONVERSION_PROVENANCE '
        records = [json.loads(line[len(marker):]) for line in result.stderr.split(b'\n')
                   if line.startswith(marker)]
        if len(records) != 1:
            raise ValueError('ImageNet 변환 작업자의 단일 영수증이 없습니다.')
        record = records[0]
        if (record.get('source_url') != SOURCE_URL
                or record.get('source_sha256') != SOURCE_SHA256
                or record.get('source_bytes') != SOURCE_BYTES
                or record.get('all_tensors_equal') is not True
                or record.get('converted_bytes') != len(result.stdout)
                or record.get('converted_sha256') != hashlib.sha256(result.stdout).hexdigest()):
            raise ValueError('ImageNet 변환 출력과 고정 출처 영수증이 다릅니다.')
        validate_state(torch.load(io.BytesIO(result.stdout), map_location='cpu', weights_only=True))
        atomic_bytes(safe, result.stdout)
        atomic_json(receipt, record)
    validate_state(torch.load(safe, map_location='cpu', weights_only=True))
    return safe


if __name__ == '__main__':
    if len(sys.argv) != 1:
        raise SystemExit('고정 변환 작업자는 임의 경로나 옵션을 받지 않습니다.')
    torch.set_num_threads(2)
    payload, record = convert_legacy_bytes(sys.stdin.buffer.read(SOURCE_BYTES + 1))
    sys.stderr.write('IMAGENET_CONVERSION_PROVENANCE ' + json.dumps(record) + '\n')
    sys.stderr.flush()
    sys.stdout.buffer.write(payload)
    sys.stdout.buffer.flush()
