"""의료 자료·CUDA 없이 평가 및 보고서 결합과 자기 인덱스 제외를 검사합니다."""
import copy
import csv
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cxr13 import evaluate, report
from cxr13.core import SCHEMA, atomic_json, sha
from cxr13.integrity import PHASES, evaluation_binding, validate_evaluation, validate_condition_complete


class EvaluationRepairs(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.condition = {'id': 'blur_001', 'mode': 'blur', 'level': 1, 'strength': 2.0}
        self.fp = 'a' * 64
        self.folder = self.root / 'work/runs/blur_001'
        ready = self.root / '학습데이터/blur_001/READY.json'
        atomic_json(ready, {'synthetic': True})
        initial = self.root / 'work/initialization/resnet50_imagenet_v1.safe.pt'
        initial.parent.mkdir(parents=True)
        initial.write_bytes(b'synthetic safe initialization')
        for phase in PHASES:
            base = self.folder / phase
            base.mkdir(parents=True)
            (base / 'selected_weights.pth').write_bytes(('synthetic-' + phase).encode())
            (base / 'history.jsonl').write_text('{"epoch":1,"loss":0.75,"validation_loss":0.8}\n', encoding='utf-8')
            atomic_json(base / 'complete.json', {
                'schema': SCHEMA, 'condition': self.condition['id'], 'phase': phase, 'fingerprint': self.fp,
                'condition_definition': self.condition, 'completed': True,
                'weight_sha256': sha(base / 'selected_weights.pth'),
                'stage_ready_sha256': sha(ready), 'history_sha256': sha(base / 'history.jsonl'),
                'imagenet_sha256': sha(initial),
                'previous_phase_sha256': sha(self.folder / 'retrieval_phase1/selected_weights.pth') if phase == 'retrieval_phase2' else None})
        binding = evaluation_binding(self.root, self.condition, self.fp)
        self.result = {**binding, 'completed': True}
        for dataset in ('NIH', 'COVID19'):
            self.result[dataset] = {
                'verification': {**dict.fromkeys(('auc', 'accuracy', 'precision', 'recall', 'specificity', 'f1'), 0.625),
                    'n_pairs': 8, 'weight_sha256': binding['weights']['verification'],
                    'bootstrap_author': {'low': 0.25, 'high': 1.0},
                    'bootstrap_corrected': {'low': 0.3, 'high': 0.9}},
                'retrieval': {'precision_at_1': 0.25, 'map_at_r': 0.25, 'r_precision': 0.25,
                    'eligible_queries': 4, 'tied_top_distance_queries': 3,
                    'source': 'exact_source_index_excluded_FAISS_flatL2',
                    'weight_sha256': binding['weights']['retrieval_phase2'],
                    'custom_attack_failure': {'attack_failure_at_1_pct': 75.0,
                        'chance_adjusted_attack_failure_at_1_pct': 100.0,
                        'definition': '100*(1-primary_precision_at_1)', 'warning': '익명성 보장이 아닙니다.'},
                    'author_first_skip_auxiliary': {'precision_at_1': 0.75, 'map_at_r': 0.75,
                        'r_precision': 0.75, 'policy': '저자 최근접 하나 제외 보조 비교'}}}
        self.seal_result()

    def seal_result(self):
        atomic_json(self.folder / 'evaluation_results.json', self.result)
        binding = evaluation_binding(self.root, self.condition, self.fp)
        atomic_json(self.folder / 'evaluation_complete.json', {
            **binding, 'completed': True, 'result_sha256': sha(self.folder / 'evaluation_results.json')})
        atomic_json(self.folder / 'condition_complete.json', {
            'schema': SCHEMA, 'completed': True, 'id': self.condition['id'], 'fingerprint': self.fp,
            'weights': binding['weights'],
            'stage_ready_sha256': sha(self.root / '학습데이터/blur_001/READY.json'),
            'evaluation_sha256': sha(self.folder / 'evaluation_results.json')})

    def test_valid_cache_before_any_model_import_and_batch_binding(self):
        self.assertEqual(evaluate.BATCH, 32)
        self.assertIn('BATCH', evaluate._verification.__code__.co_names)
        with patch.dict(sys.modules, {'torch': None}):
            actual = evaluate.evaluate(self.root, None, self.condition, None, None, self.fp, 0, lambda *args: None)
        self.assertEqual(actual, self.result)
        self.assertEqual(len(report.collect_confirmed(self.root, [self.condition], self.fp)), 1)

    def test_actual_verification_constructs_loader_with_fixed_batch(self):
        class LoaderReached(Exception): pass
        captured = {}
        def loader(dataset, **kwargs):
            captured.update(kwargs)
            raise LoaderReached()
        data = types.ModuleType('torch.utils.data');data.DataLoader = loader
        modules = {'numpy': types.ModuleType('numpy'), 'torch': types.ModuleType('torch'),
                   'torch.utils.data': data}
        with patch.dict(sys.modules, modules), patch.object(evaluate, 'EvalVerificationDataset', lambda *args: object()):
            with self.assertRaises(LoaderReached):
                evaluate._verification(self.root, self.condition, None, None,
                    [('synthetic_a', 'synthetic_b', 1)], 'NIH', 0, None)
        self.assertEqual(captured['batch_size'], 32)
        self.assertEqual(captured['num_workers'], 0)

    def test_repair_delta_retrieval_loader_fixed_batch(self):
        class LoaderReached(Exception): pass
        captured = {}
        def loader(dataset, **kwargs):
            captured.update(kwargs)
            raise LoaderReached()
        data = types.ModuleType('torch.utils.data');data.DataLoader = loader
        datasets = types.ModuleType('cxr13.datasets');datasets.RetrievalDataset = lambda *args, **kwargs: object()
        with patch.dict(sys.modules, {'numpy': types.ModuleType('numpy'), 'torch': types.ModuleType('torch'),
                'torch.utils.data': data, 'cxr13.datasets': datasets}):
            with self.assertRaises(LoaderReached):
                evaluate._retrieval(self.root, self.condition, None, None, [], 'NIH', 0, None)
        self.assertEqual(captured['batch_size'], 32)
        self.assertFalse(captured['shuffle'])

    def test_repair_delta_valid_partial_and_npz_preserved_before_restart(self):
        (self.folder / 'evaluation_complete.json').unlink()
        (self.folder / 'condition_complete.json').unlink()
        self.result['completed'] = False
        self.result['NIH'].pop('retrieval')
        self.result['COVID19'] = {}
        atomic_json(self.folder / 'evaluation_results.json', self.result)
        npz = self.folder / 'NIH_ChestXray14_verification_predictions.npz'
        npz.write_bytes(b'synthetic interrupted prediction bytes')
        expected = {p.name: p.read_bytes() for p in (self.folder / 'evaluation_results.json', npz)}
        archive = evaluate.preserve_partial_evaluation(self.root, self.condition, self.fp)
        for name, original in expected.items():
            self.assertEqual((archive / name).read_bytes(), original)
            self.assertFalse((self.folder / name).exists())
        self.assertEqual(len(json.loads((archive / '보존_근거.json').read_text(encoding='utf-8'))['files']), 2)

    def test_repair_delta_wrong_partial_and_schema_never_archived_or_removed(self):
        (self.folder / 'evaluation_complete.json').unlink()
        self.result['completed'] = False
        self.result['id'] = 'original_000'
        atomic_json(self.folder / 'evaluation_results.json', self.result)
        original = (self.folder / 'evaluation_results.json').read_bytes()
        with self.assertRaises(ValueError):
            evaluate.preserve_partial_evaluation(self.root, self.condition, self.fp)
        self.assertEqual((self.folder / 'evaluation_results.json').read_bytes(), original)
        self.assertFalse((self.folder / '중단평가_보존').exists())
        self.result['id'] = self.condition['id']
        atomic_json(self.folder / 'evaluation_results.json', self.result)
        marker = self.folder / 'verification/complete.json'
        seal = json.loads(marker.read_text(encoding='utf-8'));seal['schema'] = 12001
        atomic_json(marker, seal)
        with self.assertRaises(ValueError):
            evaluate.preserve_partial_evaluation(self.root, self.condition, self.fp)
        self.assertTrue((self.folder / 'evaluation_results.json').exists())

    def test_wrong_condition_incomplete_and_empty_seal_rejected(self):
        for mutation in ('wrong_condition', 'incomplete', 'empty_seal'):
            with self.subTest(mutation=mutation):
                if mutation == 'wrong_condition':
                    self.result['id'] = 'original_000'
                    self.seal_result()
                elif mutation == 'incomplete':
                    self.result['id'] = self.condition['id']
                    self.result['completed'] = False
                    self.seal_result()
                else:
                    atomic_json(self.folder / 'evaluation_complete.json', {})
                before = (self.folder / 'evaluation_results.json').read_bytes()
                with self.assertRaises(ValueError):
                    evaluate.evaluate(self.root, None, self.condition, None, None, self.fp, 0, lambda *args: None)
                self.assertEqual((self.folder / 'evaluation_results.json').read_bytes(), before)

    def test_partial_unsealed_result_preserved(self):
        (self.folder / 'evaluation_complete.json').unlink()
        before = (self.folder / 'evaluation_results.json').read_bytes()
        with self.assertRaises(RuntimeError):
            evaluate.evaluate(self.root, None, self.condition, None, None, self.fp, 0, lambda *args: None)
        self.assertEqual((self.folder / 'evaluation_results.json').read_bytes(), before)

    def test_every_phase_weight_and_phase_seal_required(self):
        for phase in PHASES:
            path = self.folder / phase / 'selected_weights.pth'
            original = path.read_bytes()
            path.write_bytes(original + b'tamper')
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                validate_evaluation(self.root, self.condition, self.fp)
            path.write_bytes(original)
        marker = self.folder / 'retrieval_phase1/complete.json'
        marker.unlink()
        with self.assertRaises(FileNotFoundError):
            validate_evaluation(self.root, self.condition, self.fp)

    def test_finite_same_shape_metric_tamper_requires_result_sha(self):
        self.result['NIH']['verification']['auc'] = 0.12345
        atomic_json(self.folder / 'evaluation_results.json', self.result)
        with self.assertRaises(ValueError):
            report.write_reports(self.root, [self.condition], fingerprint=self.fp)
        self.assertFalse((self.root / '결과그래프').exists())

    def test_missing_condition_complete_and_wrong_stage_rejected(self):
        path = self.folder / 'condition_complete.json'
        saved = path.read_bytes()
        path.unlink()
        with self.assertRaises(ValueError):
            report.collect_confirmed(self.root, [self.condition], self.fp)
        path.write_bytes(saved)
        atomic_json(self.root / '학습데이터/blur_001/READY.json', {'different': True})
        with self.assertRaises(ValueError):
            validate_condition_complete(self.root, self.condition, self.fp)

    def test_history_tamper_and_resealed_malformed_record_rejected(self):
        path = self.folder / 'verification/history.jsonl'
        path.write_bytes(b'{"epoch":2,"loss":0.4}\n')
        with self.assertRaises(ValueError):
            report.collect_confirmed(self.root, [self.condition], self.fp)
        path.write_bytes(b'{"epoch":1,"loss":NaN}\n')
        marker = self.folder / 'verification/complete.json'
        record = json.loads(marker.read_text(encoding='utf-8'))
        record['history_sha256'] = sha(path)
        atomic_json(marker, record)
        self.result.update(evaluation_binding(self.root, self.condition, self.fp))
        self.seal_result()
        with self.assertRaises(ValueError):
            report.collect_confirmed(self.root, [self.condition], self.fp)

    def test_wrong_privacy_primary_relation_rejected(self):
        self.result['NIH']['retrieval']['custom_attack_failure']['attack_failure_at_1_pct'] = 25.0
        self.seal_result()
        with self.assertRaises(ValueError):
            validate_evaluation(self.root, self.condition, self.fp)

    def test_official_and_custom_csv_are_separate(self):
        class Axis:
            def __getattr__(self, name):
                return (lambda *args, **kwargs: ([], [])) if name == 'get_legend_handles_labels' else (lambda *args, **kwargs: None)
        class Axes(list):
            def ravel(self): return self
        class Figure:
            def tight_layout(self): pass
            def suptitle(self, *args): pass
            def savefig(self, path, **kwargs): Path(path).write_bytes(b'synthetic plot stub')
        def subplots(*args, **kwargs):
            return Figure(), Axes(Axis() for _ in range(args[0] * args[1])) if args else Axis()
        mpl = types.ModuleType('matplotlib');mpl.use = lambda *args: None
        plt = types.ModuleType('matplotlib.pyplot');plt.subplots = subplots;plt.close = lambda *args: None
        with patch.dict(sys.modules, {'matplotlib': mpl, 'matplotlib.pyplot': plt}):
            self.assertEqual(report.write_reports(self.root, [self.condition], fingerprint=self.fp), 2)
        with (self.root / '결과그래프/CXR13_실제측정_전체결과.csv').open(encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(float(rows[0]['search_precision_at_1']), 0.25)
        self.assertFalse(any('privacy' in key or 'attack_failure' in key for key in rows[0]))
        with (self.root / '결과그래프/CXR13_사용자정의_공격실패율.csv').open(encoding='utf-8-sig') as f:
            custom = list(csv.DictReader(f))
        self.assertEqual(float(custom[0]['attack_failure_at_1_pct']), 75.0)
        self.assertEqual(float(custom[0]['author_first_skip_auxiliary_P1']), 0.75)


class RetrievalRepairs(unittest.TestCase):
    def test_actual_cpu_faiss_self_index_primary_and_failure_relation(self):
        import numpy as np
        import torch
        from cxr13.faiss_local import flat_l2_search
        self.assertIn('torch', sys.modules)
        self.assertNotIn('faiss', sys.modules)
        vectors = np.asarray([[1, 0], [1, 0], [1, 0], [0, 1]], dtype=np.float32)
        labels = np.asarray(['A', 'B', 'B', 'A'])
        observed = {}
        def search(*args, **kwargs):
            answer = flat_l2_search(*args, **kwargs)
            observed['raw'] = answer[1]
            return answer
        with patch('cxr13.faiss_local.flat_l2_search', side_effect=search):
            result = evaluate.retrieval_metrics(vectors, labels)
        raw = observed['raw']
        expected = sum(labels[next(j for j in row if j != i)] == labels[i] for i, row in enumerate(raw)) / 4
        auxiliary = sum(labels[row[1]] == labels[i] for i, row in enumerate(raw)) / 4
        self.assertEqual(result['precision_at_1'], expected)
        self.assertEqual(result['author_first_skip_auxiliary']['precision_at_1'], auxiliary)
        self.assertNotEqual(expected, auxiliary)
        self.assertEqual(result['custom_attack_failure']['attack_failure_at_1_pct'], 100 * (1 - expected))
        self.assertFalse(result['faiss_gpu'])
        self.assertEqual(result['faiss_version'], '1.9.0.post1')
        self.assertNotIn('faiss', sys.modules)
        with self.assertRaises(ValueError):
            evaluate.retrieval_metrics(np.zeros((2, 2)), ['A', 'A'])

    def test_faiss_subprocess_failure_and_timeout_rejected(self):
        import numpy as np
        import subprocess
        from cxr13.faiss_local import flat_l2_search
        with tempfile.TemporaryDirectory() as directory:
            for fault in ('failure', 'timeout'):
                with self.subTest(fault=fault):
                    def failed_worker(*args, **kwargs):
                        kwargs['stderr'].write(b'synthetic native error\xff\n')
                        if fault == 'timeout':raise subprocess.TimeoutExpired(['synthetic'], 1)
                        return types.SimpleNamespace(returncode=7)
                    with patch('cxr13.faiss_local.subprocess.run', side_effect=failed_worker) as run:
                        with self.assertRaises(RuntimeError):
                            flat_l2_search(np.eye(2, dtype=np.float32), np.eye(2, dtype=np.float32), 1,
                                           root=Path(directory), timeout=1)
                    self.assertEqual(run.call_count, 1)
                    self.assertEqual(list((Path(directory) / 'work/faiss_local').iterdir()), [])
                    errors = list((Path(directory) / 'work/faiss_오류').glob('*.log'))
                    self.assertTrue(errors)
                    self.assertTrue(all(p.read_bytes() == b'synthetic native error\xff\n' for p in errors))

    def test_faiss_subprocess_shape_nonfinite_and_index_rejected(self):
        import numpy as np
        from cxr13.faiss_local import flat_l2_search, validate_result
        for distances, indices in ((np.zeros((1, 2), dtype=np.float32), np.zeros((1, 1), dtype=np.int64)),
                                   (np.asarray([[float('nan')]], dtype=np.float32), np.zeros((1, 1), dtype=np.int64)),
                                   (np.zeros((1, 1), dtype=np.float32), np.asarray([[2]], dtype=np.int64))):
            with self.assertRaises(ValueError):validate_result(distances, indices, 1, 1, 2)
        with patch('cxr13.faiss_local.subprocess.run') as run:
            with self.assertRaises(ValueError):flat_l2_search(np.zeros((2, 2)), np.zeros((1, 3)), 1)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
