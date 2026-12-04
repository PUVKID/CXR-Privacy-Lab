import test from 'node:test';
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { createReader, plannedConditions, safeFile } from '../adapter.mjs';
import { createDashboardServer } from '../server.mjs';

const work = fileURLToPath(new URL('../work/', import.meta.url));
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
const fingerprint = 'a'.repeat(64);
async function fixture() {
  await fs.mkdir(work, { recursive: true });
  const root = await fs.mkdtemp(path.join(work, 'adapter-fixture-'));
  const write = async (rel, value) => {
    const target = path.join(root, rel); await fs.mkdir(path.dirname(target), { recursive: true });
    await fs.writeFile(target, typeof value === 'string' ? value : JSON.stringify(value));
  };
  const levels = Array.from({ length: 20 }, (_, i) => ({ level: i + 1, blur_sigma: (i + 1) / 10, mosaic_tile: i + 2 }));
  const calibration = JSON.stringify({ pairs: levels }); const audit = '{}';
  await write('work/calibration/levels.json', calibration);
  await write('work/calibration/holdout_audit.json', audit);
  await write('work/calibration/calibration_complete.json', { levels_sha256: hash(calibration), holdout_sha256: hash(audit) });
  const conditions = plannedConditions(levels).map(({ id, mode, level, strength, calibration }) =>
    ({ id, mode, level, strength, ...(mode === 'original' ? {} : { calibration }), status: 'pending' }));
  const state = { schema: 13001, fingerprint, status: 'ready', conditions };
  await write('work/queue/state.json', state);
  return { root, write, state };
}

test('빈 실험은 41조건·3단계와 미측정값이며 검증 실행도 하지 않습니다', async () => {
  const f = await fixture();
  const empty = path.join(f.root, 'empty'); await fs.mkdir(empty);
  const reader = createReader({ root: empty, validator: () => { throw new Error('호출 금지'); } });
  const s = await reader.snapshot();
  assert.equal(s.status.state, 'not_started'); assert.equal(s.conditions.length, 41);
  assert.ok(s.conditions.every(c => c.history.length === 0 && c.phases.length === 3 && c.results.NIH === null));
  assert.equal(s.meta.training_start_available, false);
  assert.equal(s.conditions[1].strength, null);
});

test('완료 결과는 정규 조건 정의로 검증한 뒤 표시하고 파일 변경 시 다시 숨깁니다', async () => {
  const f = await fixture();
  f.state.conditions[0].status = 'completed';
  await f.write('work/queue/state.json', f.state);
  await f.write('work/runs/original_000/condition_complete.json', { id: 'original_000', fingerprint, completed: true });
  let finish; let received;
  const reader = createReader({ root: f.root, validator: async (_root, condition) => {
    received = condition; return new Promise(resolve => { finish = resolve; });
  } });
  const first = await reader.snapshot();
  assert.equal(first.conditions[0].results_status, 'verifying');
  assert.equal(first.conditions[0].results.NIH, null);
  assert.deepEqual(received, { id: 'original_000', mode: 'original', level: 0, strength: 0 });
  finish({ NIH: { verification: { accuracy: 0 } }, COVID19: {} });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal((await reader.snapshot()).conditions[0].results.NIH.verification.accuracy, 0);
  await f.write('work/runs/original_000/evaluation_results.json', { changed: true });
  assert.equal((await reader.snapshot()).conditions[0].results.NIH, null);
  finish({ NIH: {}, COVID19: {} });
});

test('잘못된 강도·지문·누락 완료는 현재 결과와 연결하지 않습니다', async () => {
  const f = await fixture();
  f.state.conditions[1].strength = 999;
  await f.write('work/queue/state.json', f.state);
  const reader = createReader({ root: f.root });
  let s = await reader.snapshot(); assert.equal(s.status.state, 'unknown');
  f.state.conditions[1].strength = 0.1; f.state.conditions[0].status = 'completed';
  await f.write('work/queue/state.json', f.state);
  s = await reader.snapshot(); assert.equal(s.conditions[0].status, 'failed');
  assert.equal(s.conditions[0].results_status, 'invalid');
});

test('이력의 실제 0은 보존하고 JSONL 중간 오류는 곡선에서 제외합니다', async () => {
  const f = await fixture();
  const rel = 'work/runs/original_000/verification/history.jsonl';
  await f.write(rel, '{"epoch":1,"loss":0,"validation_loss":0}\n');
  const reader = createReader({ root: f.root });
  let s = await reader.snapshot(); assert.equal(s.conditions[0].history[0].train_loss, 0);
  await f.write(rel, '{"epoch":1,"loss":0}\n잘못된 행\n');
  s = await reader.snapshot(); assert.equal(s.conditions[0].history.length, 0); assert.ok(s.warnings.length);
  await assert.rejects(safeFile(f.root, '../outside.json'), /허용 범위/);
});

test('HTTP는 조회만 허용하고 실행·비공개 파일·임의 사진 요청을 거절합니다', async t => {
  const f = await fixture(); const reader = createReader({ root: f.root });
  const server = createDashboardServer({ reader });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  const base = `http://127.0.0.1:${server.address().port}`;
  for (const method of ['POST', 'PUT', 'DELETE']) {
    assert.equal((await fetch(base + '/api/start', { method })).status, 405);
  }
  assert.equal((await fetch(base + '/api/start')).status, 404);
  assert.equal((await fetch(base + '/server.mjs')).status, 404);
  assert.equal((await fetch(base + '/api/media/unknown')).status, 404);
  assert.equal((await fetch(base + '/api/health')).status, 200);
  assert.equal(await (await fetch(base + '/api/state', { method: 'HEAD' })).text(), '');
});

test('단계 기록과 무결성 완료를 구분하고 미검증 점수 그래프를 숨깁니다', async () => {
  const f = await fixture();
  const history = '{"epoch":1,"loss":0.1}\n';
  await f.write('work/runs/original_000/verification/history.jsonl', history);
  await f.write('work/runs/original_000/verification/complete.json', {
    schema: 13001, completed: true, condition: 'original_000', phase: 'verification', fingerprint,
    condition_definition: { id: 'original_000', mode: 'original', level: 0, strength: 0 }, history_sha256: hash(history),
  });
  await f.write('개별그래프/original_000/score.png', '검사용 이미지 바이트');
  await f.write('대표사진/original_000/input.png', '검사용 이미지 바이트');
  const reader = createReader({ root: f.root }); const s = await reader.snapshot();
  assert.equal(s.conditions[0].phases[0].status, 'recorded');
  assert.equal(s.conditions[0].results.NIH, null);
  assert.equal(s.media.length, 1); assert.equal(s.media[0].kind, '대표사진');
  assert.equal(await reader.mediaFile(hash(path.join('개별그래프','original_000','score.png')).slice(0,24)), null);
});
