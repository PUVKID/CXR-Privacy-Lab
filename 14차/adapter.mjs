import { promises as fs } from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const PHASES = [
  { key: 'verification', label: '1단계 · 동일 환자 판별', max_epochs: 100 },
  { key: 'retrieval_phase1', label: '2단계 · 검색 헤드 학습', max_epochs: 30 },
  { key: 'retrieval_phase2', label: '3단계 · 검색 전체 학습', max_epochs: 50 },
];
export const DEFAULT_ROOT = path.resolve(fileURLToPath(new URL('../13차/', import.meta.url)));
const CID = /^(original_000|(?:blur|mosaic)_(?:00[1-9]|01[0-9]|020))$/;
const digest = b => crypto.createHash('sha256').update(b).digest('hex');
const numeric = value => typeof value === 'number' && Number.isFinite(value) ? value : null;

// 경로 연결과 큰 파일을 따라가지 않는 로컬 읽기 전용 접근입니다.
export async function safeFile(root, relative, limit = 8 * 1024 * 1024) {
  const target = path.resolve(root, relative);
  const relation = path.relative(root, target);
  if (relation.startsWith('..') || path.isAbsolute(relation)) throw new Error('허용 범위 밖의 경로');
  let cursor = path.resolve(root);
  for (const part of ['', ...relation.split(path.sep).filter(Boolean)]) {
    if (part) cursor = path.join(cursor, part);
    let info;
    try { info = await fs.lstat(cursor); } catch (e) { if (e.code === 'ENOENT') return null; throw e; }
    if (info.isSymbolicLink()) throw new Error('연결 경로는 조회하지 않습니다');
  }
  const info = await fs.stat(target);
  if (!info.isFile() || info.size > limit) throw new Error('일반 파일 또는 크기 제한 확인 실패');
  return { target, info };
}

export function plannedConditions(levels = []) {
  const result = [{ id: 'original_000', mode: 'original', level: 0, label: '원본', strength: 0, calibrated: true }];
  for (let level = 1; level <= 20; level++) {
    const row = levels.find(r => r.level === level);
    for (const mode of ['blur', 'mosaic']) result.push({
      id: `${mode}_${String(level).padStart(3, '0')}`, mode, level,
      label: `${mode === 'blur' ? '블러' : '모자이크'} ${level}강도`,
      strength: numeric(row?.[mode === 'blur' ? 'blur_sigma' : 'mosaic_tile']),
      calibrated: !!row, calibration: row ?? null,
    });
  }
  return result;
}

function researchCondition(condition) {
  const { id, mode, level, strength } = condition;
  return { id, mode, level, strength, ...(mode === 'original' ? {} : { calibration: condition.calibration }) };
}

// 난수·모델·GPU를 사용하지 않고 기존 13차 무결성 검사만 호출합니다.
function defaultValidator(root, condition, fingerprint) {
  return new Promise((resolve, reject) => {
    const python = process.env.CXR_DASHBOARD_PYTHON || 'python';
    const bridge = fileURLToPath(new URL('./verification_bridge.py', import.meta.url));
    const child = execFile(python, ['-B', '-X', 'utf8', bridge], {
      cwd: fileURLToPath(new URL('.', import.meta.url)), windowsHide: true,
      timeout: 600_000, maxBuffer: 4 * 1024 * 1024,
      env: { ...process.env, CUDA_VISIBLE_DEVICES: '', PYTHONDONTWRITEBYTECODE: '1' },
    }, (error, stdout, stderr) => {
      if (error) return reject(new Error(`완료 기록 검증 실패: ${String(stderr || error.message).slice(-1500)}`));
      try { resolve(JSON.parse(stdout)); } catch { reject(new Error('완료 기록 검증 응답 오류')); }
    });
    child.stdin.end(JSON.stringify({ root, condition, fingerprint }));
  });
}

export function createReader({ root = DEFAULT_ROOT, validator = defaultValidator } = {}) {
  root = path.resolve(root);
  const resultCache = new Map();
  const mediaIndex = new Map();
  let validating = false;
  const jobs = [];
  async function drain() {
    if (validating) return;
    validating = true;
    try {
      while (jobs.length) {
        const job = jobs.shift();
        try {
          const result = await validator(root, job.condition, job.fingerprint);
          if (resultCache.get(job.id)?.signature === job.signature)
            resultCache.set(job.id, { signature: job.signature, state: 'verified', result });
        } catch (error) {
          if (resultCache.get(job.id)?.signature === job.signature)
            resultCache.set(job.id, { signature: job.signature, state: 'invalid', error: error.message });
        }
      }
    } finally { validating = false; }
  }

  async function snapshot() {
    const warnings = [];
    async function read(relative, fallback = null) {
      try {
        const entry = await safeFile(root, relative);
        if (!entry) return fallback;
        const value = JSON.parse((await fs.readFile(entry.target, 'utf8')).replace(/^\uFEFF/, ''));
        if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('객체 형식이 아닙니다');
        return value;
      } catch (e) { warnings.push(`${relative}: ${e.message}`); return fallback; }
    }
    const state = await read('work/queue/state.json');
    const sourceMetadata = [];
    async function sourceFiles(relative, depth = 0) {
      if (depth > 6) return;
      let entries;
      try { entries = await fs.readdir(path.join(root, relative), { withFileTypes: true }); }
      catch { return; }
      for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
        if (entry.isSymbolicLink()) continue;
        const rel = path.join(relative, entry.name);
        if (entry.isDirectory()) await sourceFiles(rel, depth + 1);
        else if (entry.isFile() && entry.name.endsWith('.py')) {
          const file = await safeFile(root, rel);
          sourceMetadata.push([rel, digest(await fs.readFile(file.target))]);
        }
      }
    }
    await sourceFiles('src');
    const calibration = await read('work/calibration/levels.json');
    const calibrationSeal = await read('work/calibration/calibration_complete.json');
    let calibrationValid = false;
    if (calibration && calibrationSeal && Array.isArray(calibration.pairs) && calibration.pairs.length === 20) {
      // 보정값은 기존 완료 봉인이 현재 파일 바이트를 가리킬 때만 표시합니다.
      const levelFile = await safeFile(root, 'work/calibration/levels.json');
      const auditFile = await safeFile(root, 'work/calibration/holdout_audit.json');
      if (levelFile && auditFile && calibration.pairs.every((r, i) =>
        r.level === i + 1 && numeric(r.blur_sigma) !== null && r.blur_sigma > 0 &&
        Number.isInteger(r.mosaic_tile) && r.mosaic_tile >= 2)) {
        const levelsHash = digest(await fs.readFile(levelFile.target));
        const auditHash = digest(await fs.readFile(auditFile.target));
        calibrationValid = calibrationSeal.levels_sha256 === levelsHash && calibrationSeal.holdout_sha256 === auditHash;
      }
      if (!calibrationValid) warnings.push('강도 보정의 완료 봉인이 일치하지 않아 강도 수치를 표시하지 않습니다.');
    }
    const plan = plannedConditions(calibrationValid ? calibration.pairs : []);
    const validQueue = calibrationValid && state?.schema === 13001 && Array.isArray(state.conditions) &&
      state.conditions.length === 41 && plan.every((c, i) => {
        const row = state.conditions[i];
        return row?.id === c.id && row.mode === c.mode && row.level === c.level && row.strength === c.strength &&
          (c.mode === 'original' || JSON.stringify(row.calibration) === JSON.stringify(c.calibration));
      }) && /^[a-f0-9]{64}$/.test(state.fingerprint || '');
    if (state && !validQueue) warnings.push('실행 상태의 차수·조건 목록·실행 지문이 달라 현재 결과와 연결하지 않습니다.');
    const rows = new Map((validQueue ? state.conditions : []).map(c => [c.id, c]));
    let newestMtime = 0;
    let historyEpochs = 0;

    const conditions = [];
    for (const condition of plan) {
      const row = rows.get(condition.id) || {};
      const phases = [];
      const history = [];
      for (const phase of PHASES) {
        const relative = `work/runs/${condition.id}/${phase.key}/history.jsonl`;
        let phaseRows = [];
        try {
          const entry = await safeFile(root, relative);
          if (entry && validQueue) {
            newestMtime = Math.max(newestMtime, entry.info.mtimeMs);
            const content = (await fs.readFile(entry.target, 'utf8')).replace(/^\uFEFF/, '');
            const lines = content.split('\n');
            if (lines.at(-1) === '') lines.pop();
            const seen = new Set();
            phaseRows = lines.map(line => {
              const record = JSON.parse(line);
              if (!record || !Number.isInteger(record.epoch) || record.epoch < 1 || record.epoch > phase.max_epochs ||
                  seen.has(record.epoch) || numeric(record.loss) === null) throw new Error('에폭·손실·중복 행 오류');
              seen.add(record.epoch);
              const mapped = { ...record, phase: phase.key, train_loss: record.loss,
                val_loss: numeric(record.validation_loss), val_auc: numeric(record.validation_auc),
                precision_at_1: numeric(record.validation_precision_at_1),
                map_at_r: numeric(record.validation_map_at_r), learning_rate: numeric(record.learning_rate) };
              for (const key of ['validation_loss', 'validation_auc', 'validation_map_at_r', 'validation_precision_at_1']) {
                if (record[key] !== undefined && record[key] !== null && numeric(record[key]) === null) throw new Error('비유한 수치');
              }
              return mapped;
            });
          }
        } catch (error) { warnings.push(`${condition.label} ${phase.label} 이력: ${error.message}`); phaseRows = []; }
        const seal = validQueue ? await read(`work/runs/${condition.id}/${phase.key}/complete.json`) : null;
        const historyFile = phaseRows.length ? await safeFile(root, relative) : null;
        const completed = seal?.schema === 13001 && seal.completed === true && seal.condition === condition.id &&
          seal.phase === phase.key && seal.fingerprint === state.fingerprint && historyFile &&
          seal.history_sha256 === digest(await fs.readFile(historyFile.target)) &&
          JSON.stringify(seal.condition_definition) === JSON.stringify(researchCondition(condition));
        phases.push({ ...phase, status: completed ? 'recorded' :
          row.status === 'training' && row.phase === phase.key ? 'training' : phaseRows.length ? 'stopped' : 'pending',
          epochs: phaseRows.length, completion_recorded: completed });
        history.push(...phaseRows);
      }
      historyEpochs += history.length;
      const complete = validQueue ? await read(`work/runs/${condition.id}/condition_complete.json`) : null;
      let results = { NIH: null, COVID19: null };
      let resultsStatus = 'not_measured';
      let resultNote = '시험 평가를 아직 실행하지 않았습니다.';
      if (complete) {
        if (complete.id !== condition.id || complete.fingerprint !== state.fingerprint || !complete.completed) {
          resultsStatus = 'invalid'; resultNote = '다른 조건·실행의 완료 기록입니다.';
        } else {
          // 큰 가중치 해시는 백그라운드에서 한 번 검증하고 파일 변경 시 무효화합니다.
          const dependencies = [
            'work/calibration/levels.json', 'work/calibration/holdout_audit.json',
            'work/calibration/calibration_complete.json', 'work/initialization/resnet50_imagenet_v1.safe.pt',
            'work/preflight.json',
            `학습데이터/${condition.id}/READY.json`,
            ...['condition_complete.json', 'evaluation_complete.json', 'evaluation_results.json'].map(f => `work/runs/${condition.id}/${f}`),
            ...PHASES.flatMap(p => ['complete.json', 'selected_weights.pth', 'history.jsonl'].map(f => `work/runs/${condition.id}/${p.key}/${f}`)),
          ];
          const metadata = [];
          for (const rel of dependencies) {
            try {
              const info = await safeFile(root, rel, Number.MAX_SAFE_INTEGER);
              metadata.push([rel, info?.info.size, info?.info.mtimeMs, info?.info.ctimeMs]);
            } catch (e) { metadata.push([rel, e.message]); }
          }
          const signature = digest(JSON.stringify([state.fingerprint, sourceMetadata, metadata]));
          let cached = resultCache.get(condition.id);
          if (!cached || cached.signature !== signature) {
            cached = { signature, state: 'verifying' };
            resultCache.set(condition.id, cached);
            jobs.push({ id: condition.id, condition: researchCondition(condition), fingerprint: state.fingerprint, signature });
            void drain();
          }
          resultsStatus = cached.state;
          if (cached.state === 'verified') {
            results = { NIH: cached.result.NIH, COVID19: cached.result.COVID19 };
            resultNote = '13차의 조건·가중치·이력·평가 완료 기록을 확인했습니다.';
          } else resultNote = cached.error || '완료 기록과 모델 파일의 무결성을 확인하고 있습니다.';
        }
      }
      if (!complete && row.status === 'completed') {
        resultsStatus = 'invalid'; resultNote = '조건 전체 완료 파일이 없습니다.';
      }
      if (resultsStatus === 'verified') for (const phase of phases) phase.status = 'completed';
      conditions.push({ ...condition, status: row.status === 'completed' ?
        (resultsStatus === 'verified' ? 'completed' : resultsStatus === 'invalid' ? 'failed' : 'verifying') : row.status || 'pending',
        phase: row.phase || null, error: row.error || null, phases, history, results,
        results_status: resultsStatus, result_note: resultNote, images: [] });
    }

    mediaIndex.clear();
    const media = [];
    for (const category of ['대표사진', '개별그래프', '결과그래프']) {
      async function walk(relative, depth) {
        if (depth > 3 || media.length >= 500) return;
        let entries;
        try {
          const info = await fs.lstat(path.join(root, relative));
          if (info.isSymbolicLink()) return;
          entries = await fs.readdir(path.join(root, relative), { withFileTypes: true });
        }
        catch (e) { if (e.code !== 'ENOENT') warnings.push(`${category}: 사진 목록을 읽지 못했습니다.`); return; }
        for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
          if (entry.isSymbolicLink()) continue;
          const rel = path.join(relative, entry.name);
          if (entry.isDirectory()) { await walk(rel, depth + 1); continue; }
          if (!entry.isFile() || !/\.(png|jpe?g|webp)$/i.test(entry.name)) continue;
          try {
            const found = await safeFile(root, rel, 30 * 1024 * 1024);
            if (!found) continue;
            const id = digest(rel).slice(0, 24);
            const cid = rel.split(path.sep).find(p => CID.test(p)) || null;
            if (category !== '대표사진' && !(cid ?
              conditions.find(c => c.id === cid)?.results_status === 'verified' :
              conditions.every(c => c.results_status === 'verified'))) continue;
            const item = { id, condition_id: cid, label: entry.name,
              url: `/api/media/${id}`, dataset: /COVID/i.test(rel) ? 'COVID19' : /NIH/i.test(rel) ? 'NIH' : null,
              kind: category, detail: category === '대표사진' ?
                '같은 실험 폴더에 저장된 대표사진입니다. 수동 저장 파일의 실행 출처와 내용은 별도 확인이 필요합니다.' :
                `${category}에 실제 저장된 파일입니다. 조건의 평가 완료 근거를 확인했습니다. 그림 자체의 픽셀 내용은 별도 검토 대상입니다.` };
            media.push(item); mediaIndex.set(id, rel);
          } catch (e) { warnings.push(`사진 조회 제외: ${e.message}`); }
        }
      }
      await walk(category, 0);
    }
    for (const condition of conditions) condition.images = media.filter(m => m.condition_id === condition.id);

    let progressFile = null;
    try { progressFile = await safeFile(root, 'work/progress.json'); }
    catch (error) { warnings.push(`진행 기록: ${error.message}`); }
    const rawProgress = await read('work/progress.json');
    const active = validQueue ? state.current : null;
    const activeRow = rows.get(active);
    const observedStatus = validQueue ? state.status : state ? 'unknown' : 'not_started';
    const matchingProgress = observedStatus === 'running' && rawProgress?.condition === active &&
      rawProgress?.phase === (activeRow?.status === 'materializing' ? 'materializing' : activeRow?.phase);
    const age = progressFile ? (Date.now() - progressFile.info.mtimeMs) / 1000 : null;
    const stale = observedStatus === 'running' && (age === null || age > 90);
    const labels = { not_started: '미실행 · 시작 지시 대기', ready: '준비 완료 기록', running: '실행 기록 관측',
      stopped: '중단 기록', failed: '오류 기록', completed: '전체 완료 기록', unknown: '상태 확인 필요' };
    if (stale) warnings.push('최근 진행 기록이 오래되었습니다. 저장된 상태만으로 학습이 실행 중이라고 판단하지 않습니다.');
    const preflight = await read('work/preflight.json');
    const datasetBase = path.join(path.dirname(root), '연구 자료/data');
    const datasets = [];
    for (const [id, label, directory, role, planned] of [
      ['NIH', 'NIH ChestX-ray14', 'NIH_ChestXray14', '학습 · 내부 검증 · 내부 시험', { train: 75708, validation: 10816, test: 25596 }],
      ['COVID19', 'COVID-19', 'COVID19', '외부 시험 전용', { verification_pairs: 1548 }],
    ]) {
      let available = false;
      try { available = (await fs.stat(path.join(datasetBase, directory, 'images'))).isDirectory(); } catch {}
      datasets.push({ id, label, role, planned, available, inventory_verified: false,
        note: '표본 수는 논문 분할 계획입니다. 실제 파일 수·전수 무결성은 사전 검사에서 확인합니다.' });
    }
    let logs = [];
    try {
      const entry = await safeFile(root, 'work/logs/pipeline.log', Number.MAX_SAFE_INTEGER);
      if (entry) {
        const handle = await fs.open(entry.target, 'r');
        try {
          const bytes = Math.min(65536, entry.info.size); const data = Buffer.alloc(bytes);
          await handle.read(data, 0, bytes, entry.info.size - bytes);
          const lines = data.toString('utf8').split('\n'); if (entry.info.size > bytes) lines.shift();
          logs = lines.filter(Boolean).slice(-100);
        } finally { await handle.close(); }
      }
    } catch (e) { warnings.push(`기록 읽기 오류: ${e.message}`); }
    return {
      project: { title: '흉부 엑스레이 재식별 실험', experiment_round: 13, dashboard_round: 14, source_label: '13차 실험 기록' },
      meta: { read_only: true, training_start_available: false, generated_at: new Date().toISOString(), refresh_seconds: 3 },
      status: { state: observedStatus, label: stale ? '기록 갱신 지연 · 실행 확인 필요' : labels[observedStatus] || '기록 관측',
        active_condition: active, phase: activeRow?.phase || null, live: observedStatus === 'not_started' ? false : null,
        progress: matchingProgress ? { ...rawProgress, stale } : null, updated_at: state?.updated || state?.created ||
          (newestMtime ? new Date(newestMtime).toISOString() : null), stale, observation_age_seconds: age,
        note: '실험 기록 조회 전용입니다. 학습 프로세스 생존 여부는 별도 확인이 필요합니다.' },
      summary: { total_conditions: 41, completed_conditions: conditions.filter(c => c.status === 'completed').length,
        failed_conditions: conditions.filter(c => c.status === 'failed').length,
        running_conditions: observedStatus === 'running' && !stale ? conditions.filter(c => ['training', 'materializing', 'evaluating'].includes(c.status)).length : 0,
        history_epochs: historyEpochs },
      conditions, calibration: { completed: calibrationValid, levels: calibrationValid ? calibration.pairs : [] }, datasets,
      config: { seed: 3, batch_size: 32, conditions: 41, independent_initialization: true,
        verification: { max_epochs: 100, patience: 5, optimizer: 'Adam', learning_rate: 0.0001, validation_pairs: 50000 },
        retrieval: { head_epochs: 30, full_epochs: 50, optimizer: 'SGD / OneCycle', embedding_size: 128, memory_size: 128, evaluation_precision: 'FP32', evaluation_batch_size: 32 } },
      checks: [
        { title: '실험 시작', status: 'waiting', detail: '이번 화면에는 시작·중단·재개 기능이 없습니다. 채팅에서 시작 지시를 받은 뒤 별도로 진행합니다.' },
        { title: '강도별 독립 학습', status: 'configured', detail: '원본 1조건·블러 20조건·모자이크 20조건마다 동일 초기화와 seed로 새 모델을 학습합니다.' },
        { title: '데이터·GPU 사전 검사', status: preflight ? 'recorded' : 'waiting', detail: preflight ? '저장된 사전 검사 기록이 있습니다. 현재 환경 재검사와 구분합니다.' : '아직 실험용 사전 검사 기록이 없습니다.' },
        { title: '자기 원본 제외', status: 'configured', detail: '검색 주 결과에서 같은 원본 영상의 정확한 인덱스를 제외합니다.' },
        { title: '프라이버시 해석', status: 'notice', detail: '공격 실패율은 사용자 정의 지표이며 익명성 보장이나 원 논문의 공식 프라이버시 점수가 아닙니다.' },
      ], logs, media, warnings: [...new Set(warnings)],
    };
  }
  async function mediaFile(id) {
    if (!/^[a-f0-9]{24}$/.test(id)) return null;
    const relative = mediaIndex.get(id);
    if (!relative) return null;
    return safeFile(root, relative, 30 * 1024 * 1024);
  }
  return { snapshot, mediaFile };
}
