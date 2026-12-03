"""torch 부모와 FAISS의 OpenMP 런타임을 로컬 프로세스 경계로 분리합니다."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil
import uuid


def validate_result(distances, indices, query_count, k, database_count):
    import numpy as np
    if (distances.shape != (query_count, k) or indices.shape != (query_count, k) or
        distances.dtype != np.float32 or indices.dtype != np.int64 or
        not np.isfinite(distances).all() or (distances < 0).any() or
        (indices < 0).any() or (indices >= database_count).any()):
        raise ValueError('FAISS 자식 결과 형상·자료형·유한값·인덱스 오류')


def _preserve_error(folder, root):
    source = folder / 'stderr.log'
    dest = root / 'work/faiss_오류'
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / (uuid.uuid4().hex + '.log')
    shutil.copyfile(source, target)
    with target.open('rb') as errors:
        errors.seek(0, 2); size = errors.tell(); errors.seek(max(0, size - 65536))
        detail = errors.read(65536).decode('utf-8', 'replace')
    return '원문 ' + str(target) + ' / 원문 바이트 ' + str(size) + ' / 마지막 최대65536바이트\n' + detail


def flat_l2_search(database, queries, k, root=None, timeout=600):
    import numpy as np
    database = np.asarray(database, dtype=np.float32)
    queries = np.asarray(queries, dtype=np.float32)
    if (isinstance(k, bool) or not isinstance(k, int) or k < 1 or
        database.ndim != 2 or queries.ndim != 2 or database.shape[1] != queries.shape[1] or
        database.shape[0] < k or database.shape[1] < 1 or
        not np.isfinite(database).all() or not np.isfinite(queries).all()):
        raise ValueError('FAISS 검색 입력 형상·유한값·이웃 수 오류')
    root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    work = root / 'work/faiss_local'
    work.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if env.get('KMP_DUPLICATE_LIB_OK', '').lower() in ('1', 'true', 'yes'):
        raise RuntimeError('중복 OpenMP 허용 우회 설정으로 FAISS를 실행하지 않습니다.')
    # 현재 고정 의존성 경로와 프로젝트 vendor를 전달하지만 torch는 자식에서 import하지 않습니다.
    paths = [str(root / 'vendor'), *[str(Path(p).resolve()) for p in sys.path if p]]
    env['PYTHONPATH'] = os.pathsep.join(dict.fromkeys(paths))
    with tempfile.TemporaryDirectory(prefix='검색-', dir=work) as directory:
        folder = Path(directory)
        np.save(folder / 'database.npy', database, allow_pickle=False)
        np.save(folder / 'queries.npy', queries, allow_pickle=False)
        # Windows venv redirector를 거치지 않아 timeout이 실제 단일 작업자 PID를 종료하게 합니다.
        interpreter = getattr(sys, '_base_executable', None) or sys.executable
        command = [interpreter, '-B', '-X', 'utf8', str(Path(__file__).with_name('faiss_worker.py')),
                   '--directory', str(folder), '--k', str(k)]
        try:
            with (folder / 'stderr.log').open('wb') as errors:
                result = subprocess.run(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=errors, timeout=timeout, check=False)
        except subprocess.TimeoutExpired as error:
            detail = _preserve_error(folder, root)
            raise RuntimeError('FAISS 로컬 자식 시간 초과; 자식 종료 후 결과를 거절합니다.\n' + detail) from error
        if result.returncode != 0:
            detail = _preserve_error(folder, root)
            raise RuntimeError('FAISS 로컬 자식 실패 exit=' + str(result.returncode) + '\n' + detail)
        metadata = json.loads((folder / 'metadata.json').read_bytes().decode('utf-8', 'strict'))
        if (metadata.get('version') != '1.9.0.post1' or metadata.get('torch_loaded') is not False or
            metadata.get('algorithm') != 'IndexFlatL2' or metadata.get('device') != 'CPU'):
            raise ValueError('FAISS 자식 버전·독립 실행 근거 불일치')
        with np.load(folder / 'result.npz', allow_pickle=False) as data:
            if set(data.files) != {'distances', 'indices'}:
                raise ValueError('FAISS 자식 출력 키 불일치')
            distances, indices = data['distances'], data['indices']
        validate_result(distances, indices, len(queries), k, len(database))
        return distances, indices, metadata['version']
