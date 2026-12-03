"""torch를 불러오지 않는 독립 FAISS FlatL2 작업자입니다."""
from pathlib import Path
import argparse
import json
import os
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory', required=True)
    parser.add_argument('--k', required=True, type=int)
    args = parser.parse_args()
    if 'torch' in sys.modules:
        raise RuntimeError('FAISS 작업자는 torch를 불러오지 않습니다.')
    import numpy as np
    import faiss
    from importlib.metadata import version
    actual_version = version('faiss-cpu')
    if actual_version != '1.9.0.post1':
        raise RuntimeError('고정 FAISS CPU 1.9.0.post1이 필요합니다.')
    folder = Path(args.directory)
    database = np.load(folder / 'database.npy', allow_pickle=False)
    queries = np.load(folder / 'queries.npy', allow_pickle=False)
    if (database.dtype != np.float32 or queries.dtype != np.float32 or
        database.ndim != 2 or queries.ndim != 2 or database.shape[1] != queries.shape[1] or
        database.shape[0] < args.k or args.k < 1 or database.shape[1] < 1 or
        not np.isfinite(database).all() or not np.isfinite(queries).all()):
        raise ValueError('FAISS 입력 형상·자료형·유한값이 잘못됐습니다.')
    index = faiss.IndexFlatL2(database.shape[1])
    index.add(np.ascontiguousarray(database))
    distances, indices = index.search(np.ascontiguousarray(queries), args.k)
    np.savez(folder / 'result.tmp.npz', distances=distances, indices=indices)
    os.replace(folder / 'result.tmp.npz', folder / 'result.npz')
    (folder / 'metadata.json').write_text(json.dumps({
        'version': actual_version, 'torch_loaded': 'torch' in sys.modules,
        'algorithm': 'IndexFlatL2', 'device': 'CPU'}), encoding='utf-8')


if __name__ == '__main__':
    main()
