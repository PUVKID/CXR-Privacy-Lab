"""학습 실행 없이 CPU 합성 자료로 상태·조건·변환 경계를 검사합니다."""
from copy import deepcopy
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image
import torch
from torch import nn
from pytorch_metric_learning import losses

from cxr13 import datasets, evaluate, imagenet, train
from cxr13.core import SCHEMA, atomic_bytes, atomic_json, read_json, sha


def memory():
    return losses.CrossBatchMemory(losses.ContrastiveLoss(), embedding_size=4, memory_size=8)


def binding():
    return {'condition': 'blur_001', 'condition_definition': {'id': 'blur_001', 'mode': 'blur', 'strength': 1.0},
        'phase': 'retrieval_phase1', 'fingerprint': 'a' * 64,
        'stage_ready_sha256': 'b' * 64, 'imagenet_sha256': 'c' * 64, 'previous_phase_sha256': None}


class TrainingRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def assert_memory_equal(self, left, right):
        self.assertEqual(set(left), set(right))
        for key in ('memory_size', 'embedding_size', 'queue_idx', 'has_been_filled'):
            self.assertEqual(left[key], right[key], key)
        for key in ('embedding_memory', 'label_memory'):
            self.assertTrue(torch.equal(left[key], right[key]), key)
        self.assertEqual(set(left['module']), set(right['module']))
        for key in left['module']:
            self.assertTrue(torch.equal(left['module'][key], right['module'][key]), key)

    def test_rng_weights_only_roundtrip(self):
        random.seed(13); np.random.seed(13); torch.random.default_generator.manual_seed(13)
        # CUDA 함수가 호출되면 이 CPU 검사는 즉시 실패합니다.
        with mock.patch.object(torch.cuda, 'get_rng_state_all', side_effect=AssertionError('CUDA 호출')):
            saved = train.capture_rng_state()
        expected = (random.random(), np.random.random(5), torch.rand(5))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'rng.pt'
            train.atomic_torch(path, saved)
            restored = torch.load(path, map_location='cpu', weights_only=True)
        random.seed(99); np.random.seed(99); torch.random.default_generator.manual_seed(99)
        train.restore_rng_state(restored)
        self.assertEqual(random.random(), expected[0])
        np.testing.assert_array_equal(np.random.random(5), expected[1])
        self.assertTrue(torch.equal(torch.rand(5), expected[2]))

    def test_rng_rejects_invalid_numpy_and_cuda_substitution(self):
        saved = train.capture_rng_state()
        invalid = deepcopy(saved); invalid['numpy']['keys'][0] = -1
        with self.assertRaises(ValueError): train.restore_rng_state(invalid)
        invalid = deepcopy(saved); invalid['cuda'] = [torch.zeros(2, dtype=torch.uint8)]
        with self.assertRaises(ValueError): train.restore_rng_state(invalid)

    def test_real_cbm_all_queue_fields_roundtrip(self):
        original = memory()
        for n in range(3):
            original(torch.arange(16, dtype=torch.float32).reshape(4, 4) + n, torch.tensor([0, 0, 1, 1]))
        saved = train.memory_state(original)
        restored = memory(); train.restore_memory(restored, saved, torch.device('cpu'))
        self.assert_memory_equal(saved, train.memory_state(restored))
        self.assertTrue(saved['has_been_filled'])
        a = torch.arange(16, dtype=torch.float32).reshape(4, 4).requires_grad_()
        b = a.detach().clone().requires_grad_(); labels = torch.tensor([2, 2, 3, 3])
        x = original(a, labels); y = restored(b, labels)
        x.backward(); y.backward()
        self.assertTrue(torch.equal(x, y)); self.assertTrue(torch.equal(a.grad, b.grad))
        self.assert_memory_equal(train.memory_state(original), train.memory_state(restored))

    def test_cbm_rejects_missing_or_corrupt_fields(self):
        item = memory(); saved = train.memory_state(item)
        for key, value in [('queue_idx', 8), ('has_been_filled', 1), ('embedding_size', 5),
                           ('label_memory', torch.zeros(8)), ('embedding_memory', torch.full((8, 4), float('nan')))]:
            with self.subTest(key=key):
                invalid = deepcopy(saved); invalid[key] = value
                with self.assertRaises(ValueError): train.restore_memory(item, invalid, torch.device('cpu'))

    def test_checkpoint_exact_next_cpu_step(self):
        random.seed(3); np.random.seed(3); torch.random.default_generator.manual_seed(3)
        def objects():
            net = nn.Sequential(nn.Linear(4, 4), nn.Dropout(.25))
            opt = torch.optim.SGD(net.parameters(), lr=.1, momentum=.9)
            sched = torch.optim.lr_scheduler.StepLR(opt, step_size=1, gamma=.9)
            return net, opt, torch.amp.GradScaler('cpu', enabled=False), sched, memory()
        net, opt, scaler, sched, mem = objects()
        inputs = torch.arange(16, dtype=torch.float32).reshape(4, 4) / 16
        labels = torch.tensor([0, 0, 1, 1])
        def step(net, opt, sched, mem):
            opt.zero_grad(set_to_none=True)
            loss = mem(net(inputs), labels)
            loss.backward(); opt.step(); sched.step()
            return loss.detach().clone()
        step(net, opt, sched, mem)
        meta = {**binding(), 'epoch': 0, 'batch': 1, 'sanity_completed': True, 'history': []}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'last.pt'
            train.save_last(path, net, opt, scaler, sched, mem, meta)
            expected_loss = step(net, opt, sched, mem)
            expected_model = deepcopy(net.state_dict()); expected_memory = train.memory_state(mem)
            fresh, fresh_opt, fresh_scaler, fresh_sched, fresh_mem = objects()
            saved = torch.load(path, map_location='cpu', weights_only=True)
            train.validate_checkpoint(saved, binding())
            fresh.load_state_dict(saved['model'], strict=True); fresh_opt.load_state_dict(saved['optimizer'])
            fresh_scaler.load_state_dict(saved['scaler']); fresh_sched.load_state_dict(saved['scheduler'])
            train.restore_memory(fresh_mem, saved['memory'], torch.device('cpu'))
            train.restore_rng_state(saved['rng'])
            actual_loss = step(fresh, fresh_opt, fresh_sched, fresh_mem)
        self.assertTrue(torch.equal(expected_loss, actual_loss))
        for name, value in expected_model.items(): self.assertTrue(torch.equal(value, fresh.state_dict()[name]), name)
        self.assertEqual(opt.state_dict()['param_groups'], fresh_opt.state_dict()['param_groups'])
        self.assertEqual(sched.state_dict(), fresh_sched.state_dict())
        self.assert_memory_equal(expected_memory, train.memory_state(fresh_mem))

    def test_checkpoint_rejects_every_condition_protocol_binding_change(self):
        valid = {'schema': SCHEMA, 'meta': binding()}
        train.validate_checkpoint(valid, binding())
        for key in binding():
            with self.subTest(key=key):
                invalid = deepcopy(valid); invalid['meta'][key] = {'changed': True} if key == 'condition_definition' else 'changed'
                with self.assertRaises(ValueError): train.validate_checkpoint(invalid, binding())
        invalid = deepcopy(valid); invalid['schema'] = 12001
        with self.assertRaises(ValueError): train.validate_checkpoint(invalid, binding())

    def test_same_condition_head_seal_weight_history_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); stage = root / 'stage'; stage.mkdir()
            atomic_json(stage / 'READY.json', {'mode': 'blur'})
            init = root / 'init.safe.pt'; init.write_bytes(b'initialization')
            cond = {'id': 'blur_001', 'mode': 'blur', 'strength': 1.0}; fp = 'a' * 64
            head = root / 'work/runs/blur_001/retrieval_phase1'; head.mkdir(parents=True)
            atomic_bytes(head / 'selected_weights.pth', b'own head')
            first = train.phase_binding(root, stage, cond, init, 'retrieval_phase1', fp)
            meta = {'selected_weight_sha256': sha(head / 'selected_weights.pth'), 'history': [{'epoch': 1, 'loss': .3}], 'epoch': 1}
            train.seal_phase(head, first, meta)
            record = read_json(head / 'complete.json')
            self.assertTrue(record['completed']); self.assertEqual(record['history_sha256'], sha(head / 'history.jsonl'))
            result = train.phase_binding(root, stage, cond, init, 'retrieval_phase2', fp)
            self.assertEqual(result['previous_phase_sha256'], record['weight_sha256'])
            invalid = deepcopy(record); invalid['condition'] = 'mosaic_001'; atomic_json(head / 'complete.json', invalid)
            with self.assertRaises(ValueError): train.phase_binding(root, stage, cond, init, 'retrieval_phase2', fp)
            atomic_json(head / 'complete.json', record); atomic_bytes(head / 'history.jsonl', b'changed\n')
            with self.assertRaises(ValueError): train.phase_binding(root, stage, cond, init, 'retrieval_phase2', fp)
            train.sync_history(head, meta['history']); atomic_bytes(head / 'selected_weights.pth', b'other weights')
            with self.assertRaises(ValueError): train.phase_binding(root, stage, cond, init, 'retrieval_phase2', fp)

    def test_history_normal_append_and_inconsistent_history_preservation(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            train.sync_history(folder, [{'epoch': 1}]); train.sync_history(folder, [{'epoch': 1}, {'epoch': 2}])
            self.assertEqual(list(folder.glob('history.unbound.*')), [])
            previous = (folder / 'history.jsonl').read_bytes()
            train.sync_history(folder, [{'epoch': 1}])
            backups = list(folder.glob('history.unbound.*'))
            self.assertEqual(len(backups), 1); self.assertEqual(backups[0].read_bytes(), previous)

    def test_author_parameter_groups_preserve_stem_bn_decay(self):
        class Names(nn.Module):
            def __init__(self):
                super().__init__(); self.backbone = nn.Module(); self.backbone.bn1 = nn.BatchNorm1d(2)
                self.backbone.layer1 = nn.Sequential(nn.Module()); self.backbone.layer1[0].bn1 = nn.BatchNorm1d(2)
                self.first = nn.Sequential(nn.BatchNorm1d(2))
        net = Names(); opt, sched = train._optimizer(net, 'retrieval_phase1', 2, 30)
        decays = {id(p): g['weight_decay'] for g in opt.param_groups for p in g['params']}
        self.assertEqual(train.author_parameter_name('backbone.bn1.weight'), '0.extractor_net.1.weight')
        self.assertEqual(decays[id(net.backbone.bn1.weight)], 1e-5)
        self.assertEqual(decays[id(net.backbone.bn1.bias)], 0)
        self.assertEqual(decays[id(net.backbone.layer1[0].bn1.weight)], 0)
        self.assertEqual(decays[id(net.first[0].weight)], 1e-5)
        self.assertEqual(sched.total_steps, 61)

    def test_augmentation_new_visit_and_exact_draw_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory); atomic_json(stage / 'READY.json', {'mode': 'original'})
            folder = stage / 'NIH_ChestXray14'; folder.mkdir()
            ramp = np.tile(np.arange(1024, dtype=np.uint16) % 256, (1024, 1)).astype(np.uint8)
            Image.fromarray(np.stack([ramp, np.roll(ramp, 32, axis=1), np.roll(ramp, 64, axis=1)], axis=2)).save(folder / 'synthetic.png')
            rows = [('synthetic.png', 1)]
            ds = datasets.RetrievalDataset(stage, 'original', rows, augment=True, epoch=2)
            rng = torch.get_rng_state().clone()
            first, _ = ds[0]; second, _ = ds[0]
            self.assertFalse(torch.equal(first, second))
            x, _ = ds[(0, 123)]
            fresh = datasets.RetrievalDataset(stage, 'original', rows, augment=True, epoch=2)
            y, _ = fresh[(0, 123)]
            self.assertTrue(torch.equal(x, y)); self.assertTrue(torch.equal(rng, torch.get_rng_state()))

    def test_loader_absolute_draw_offset(self):
        class DrawDataset(datasets.RetrievalDataset):
            def __init__(self): pass
            def __len__(self): return 64
            def __getitem__(self, token): return torch.tensor(token)
        loader = train._loader(DrawDataset(), [0] * 64, 1, 0, 0)
        batch = next(iter(loader))
        self.assertEqual(batch[:, 0].tolist(), [0] * 32)
        self.assertEqual(batch[:, 1].tolist(), list(range(32, 64)))

    def test_sanity_two_cbm_batches_and_full_fp32_batch32_metric_pass(self):
        class Samples(torch.utils.data.Dataset):
            def __len__(self): return 96
            def __getitem__(self, i): return torch.full((3, 2, 2), i / 96), i // 2
        class Net(nn.Module):
            def __init__(self): super().__init__(); self.fc = nn.Linear(12, 4); self.calls = []
            def forward(self, x): self.calls.append((len(x), x.dtype)); return self.fc(x.flatten(1))
        class Memory(nn.Module):
            def __init__(self): super().__init__(); self.calls = 0
            def forward(self, x, y): self.calls += 1; return x.square().mean()
        net = Net(); mem = Memory()
        def metrics(vectors, labels, strict):
            self.assertEqual(vectors.shape, (96, 4)); self.assertEqual(vectors.dtype, np.float32)
            self.assertEqual(len(labels), 96); self.assertIs(strict, True)
            return {'map_at_r': .4, 'precision_at_1': .5}
        with mock.patch.object(train, 'RetrievalDataset', return_value=Samples()), mock.patch.object(train, 'require_running'), \
             mock.patch.object(evaluate, 'retrieval_metrics', side_effect=metrics) as metric:
            result = train._retrieval_validation(net, mem, Path('.'), 'original', [], 0, Path('.'), 'original_000', sanity_batches=2)
        self.assertEqual(mem.calls, 2); self.assertEqual(net.calls, [(32, torch.float32)] * 5)
        metric.assert_called_once(); self.assertEqual(result['validation_map_at_r'], .4)

    def test_interrupted_validation_restores_queue_and_rng(self):
        net = nn.Linear(4, 4); mem = memory()
        mem(torch.ones(4, 4), torch.tensor([0, 0, 1, 1]))
        saved_memory = train.memory_state(mem); saved_rng = train.capture_rng_state()
        def interrupted():
            mem(torch.randn(4, 4), torch.tensor([2, 2, 3, 3])); random.random(); np.random.random()
            raise KeyboardInterrupt('합성 검증 중단')
        with self.assertRaises(KeyboardInterrupt): train.transactional_validation(interrupted, net, mem)
        actual = train.capture_rng_state()
        self.assertEqual(actual['python'], saved_rng['python'])
        self.assertTrue(torch.equal(actual['torch'], saved_rng['torch']))
        self.assertTrue(torch.equal(actual['numpy']['keys'], saved_rng['numpy']['keys']))
        self.assertEqual(actual['numpy']['position'], saved_rng['numpy']['position'])
        self.assert_memory_equal(saved_memory, train.memory_state(mem))

    def test_imagenet_rejects_untrusted_bytes_before_legacy_load(self):
        with mock.patch.object(torch, 'load', side_effect=AssertionError('잘못된 파일을 역직렬화함')) as load:
            with self.assertRaises(ValueError): imagenet.convert_legacy_bytes(b'not the official checkpoint')
            load.assert_not_called()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'arbitrary.pth'; path.write_bytes(b'invalid')
            with mock.patch.object(torch, 'load', side_effect=AssertionError('임의 파일 로드')) as load:
                with self.assertRaises(ValueError): imagenet.safe_imagenet_weights(path)
                load.assert_not_called()

    def test_imagenet_expected_spec_does_not_consume_cpu_rng(self):
        before = torch.get_rng_state().clone()
        spec = imagenet._expected_spec()
        self.assertEqual(tuple(spec['conv1.weight'][0]), (64, 3, 7, 7))
        self.assertTrue(torch.equal(before, torch.get_rng_state()))


if __name__ == '__main__':
    unittest.main()
