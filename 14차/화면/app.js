import { createPipeline } from './scene.js';

// 모든 요청은 관측용 GET입니다. 실험 제어·명령 실행 요청은 제공하지 않습니다.
const $ = selector => document.querySelector(selector);
const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' }[c]));
const phases = [
  { key:'verification', label:'동일 환자 판별', short:'검증 모델', max:100, description:'두 영상이 같은 환자인지 구별하는 모델을 독립 학습합니다.' },
  { key:'retrieval_phase1', label:'검색 출력부 학습', short:'검색 출력부', max:30, description:'별도로 초기화한 검색 모델의 출력부를 먼저 학습합니다.' },
  { key:'retrieval_phase2', label:'검색 전체 학습', short:'검색 전체', max:50, description:'같은 조건의 검색 출력부 가중치를 이어받아 전체를 학습합니다.' }
];
const views = {
  overview:['실험 개요','독립 학습의 구성과 현재 기록을 한눈에 확인합니다.'],
  conditions:['조건과 학습 단계','조건을 고르면 같은 조건의 단계·곡선·사진·결과를 함께 볼 수 있습니다.'],
  curves:['학습 곡선','완료된 에폭의 실제 저장값을 단계별로 살펴봅니다.'],
  images:['사진과 그래프','현재 실험에 저장된 같은 조건의 파일을 크게 확인합니다.'],
  results:['평가 결과','NIH와 COVID19의 시험 지표 및 완료 근거를 구분합니다.'],
  datasets:['데이터 구성','프로토콜의 계획 수량과 현재 원본 연결 상태를 확인합니다.'],
  protocol:['방법과 설정','독립 학습의 초기화·모델·종료 조건을 확인합니다.'],
  logs:['확인과 기록','관측 범위와 오류를 살펴봅니다. 과거 기록을 현재 실행으로 간주하지 않습니다.']
};
const labels = {pending:'대기',waiting:'대기',configured:'설정 계획',notice:'해석 주의',not_started:'미실행',running:'실행 기록',training:'학습 기록',recorded:'완료 기록 · 검증 전',completed:'완료',failed:'오류',stopped:'중단',unknown:'확인 불가',not_measured:'미측정',verifying:'완료 근거 확인 중',verified:'완료 근거 확인',invalid:'결과 확인 실패',ready:'준비',passed:'확인',pass:'확인',warning:'주의',missing:'없음'};
let state = null, stale = false, busy = false, modeFilter = 'all', imageFilter = 'all', metric = 'loss';
let selected = readStorage('cxr14-condition','original_000');
let selectedPhase = readStorage('cxr14-phase','verification');
if (!phases.some(p => p.key === selectedPhase)) selectedPhase = 'verification';
let currentView = 'overview', media = new Map(), chartPoints = new Map(), tooltipPinned = false, lastMediaFocus = null, zoom = 1, tooltip = null;
const pipeline = createPipeline($('#pipeline'), $('#motion'));

function readStorage(key, fallback) { try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; } }
function saveStorage(key, value) { try { localStorage.setItem(key, value); } catch {} }
function raw(value) { return value === null || value === undefined || value === '' ? '미측정' : typeof value === 'object' ? JSON.stringify(value) : String(value); }
function number(value) {
  if (typeof value !== 'string' && typeof value !== 'number') return null;
  if (typeof value === 'string' && !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value)) return null;
  const result = Number(value); return Number.isFinite(result) ? result : null;
}
function integer(value) { const n = number(value); return n !== null && Number.isSafeInteger(n) && n >= 0 ? n : null; }
function decimal(value) {
  if (number(value) === null) return null;
  const match = /^([+-]?)(\d*)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(String(value));
  if (!match) return null;
  const exponent = Number(match[4] || 0) - (match[3] || '').length;
  if (Math.abs(exponent) > 1000) return null;
  return { n:BigInt((match[2] || '0') + (match[3] || '')), exponent, negative:match[1] === '-' };
}
function exactly(value, target) {
  const d = decimal(value); if (!d || d.negative) return false;
  return d.exponent >= 0 ? d.n * 10n ** BigInt(d.exponent) === BigInt(target) : d.n === BigInt(target) * 10n ** BigInt(-d.exponent);
}
function percent(value, alreadyPercent = false) {
  const n = number(value), d = decimal(value), maximum = alreadyPercent ? 100 : 1;
  if (!d || n === null || n < 0 || n > maximum) return { text:'미측정', note:'' };
  const power = d.exponent + (alreadyPercent ? 1 : 3);
  const divisor = power < 0 ? 10n ** BigInt(-power) : 1n;
  const scaled = power >= 0 ? d.n * 10n ** BigInt(power) : (d.n * 2n + divisor) / (2n * divisor);
  const text = `${scaled / 10n}.${scaled % 10n}%`;
  return { text, note:scaled === 1000n ? exactly(value, maximum) ? `원값 ${maximum}` : '반올림 100.0% · 원값은 상한 미만' : '소수 첫째 자리 반올림' };
}
function rationalPercent(numerator, denominator) {
  if (integer(numerator) === null || integer(denominator) === null || denominator <= 0 || numerator > denominator) return '미측정';
  const n = BigInt(numerator), d = BigInt(denominator), result = (n * 2000n + d) / (2n * d);
  return `${result / 10n}.${result % 10n}%`;
}
function badge(status, text = labels[status] || '확인 필요') { return `<span class="badge" data-state="${escape(status)}">${escape(text)}</span>`; }
function condition() { return state?.conditions?.find(c => c.id === selected) ?? null; }
function conditionLabel(c) { return c ? c.mode === 'original' ? '원본' : `${c.mode === 'blur' ? '블러' : '모자이크'} · 수준 ${raw(c.level)}` : '조건 기록 대기'; }
function strength(c) { return !c ? '미보정' : c.mode === 'original' ? '변환 없음' : c.calibrated && number(c.strength) !== null ? `${c.mode === 'blur' ? 'σ' : '타일'} ${raw(c.strength)}${c.mode === 'mosaic' ? ' px' : ''}` : '보정 후 결정'; }
function phaseData(c, p) { return c?.phases?.find(item => item.key === p.key) ?? { ...p, status:'pending', epochs:0, max_epochs:p.max }; }
function measuredRecords(c, key = selectedPhase) { return Array.isArray(c?.history) ? c.history.filter(row => row.phase === key) : []; }
function formatTime(value) {
  if (!value) return '시각 미확인';
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? date.toLocaleString('ko-KR',{timeZone:'Asia/Seoul',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}) + ' KST' : String(value);
}
function text(id, value) { const node = document.getElementById(id); if (node && node.textContent !== String(value)) node.textContent = String(value); }
// 주기 갱신 때 포커스와 펼친 원값을 보존합니다. 선택 UI는 수신마다 초기화하지 않습니다.
function put(id, html) {
  const node = document.getElementById(id); if (!node || node.dataset.rendered === html) return;
  const focused = node.contains(document.activeElement) ? document.activeElement?.dataset.focusKey : null;
  const open = [...node.querySelectorAll('details[open][data-detail-key]')].map(el => el.dataset.detailKey);
  node.innerHTML = html; node.dataset.rendered = html;
  for (const key of open) node.querySelector(`details[data-detail-key="${CSS.escape(key)}"]`)?.setAttribute('open','');
  if (focused) node.querySelector(`[data-focus-key="${CSS.escape(focused)}"]`)?.focus({preventScroll:true});
}
function empty(title, description, compact = false) { return `<div class="empty-state${compact ? ' compact' : ''}"><span class="empty-icon" aria-hidden="true">⌁</span><h3>${escape(title)}</h3><p>${escape(description)}</p></div>`; }
function jsonText(value) { return value == null ? '미측정' : JSON.stringify(value,null,2); }

function setTheme(value) {
  document.documentElement.dataset.theme = value;
  const dark = value === 'dark'; $('#theme').setAttribute('aria-pressed',String(dark));
  $('#theme').setAttribute('aria-label',dark ? '라이트 모드로 전환' : '다크 모드로 전환');
  text('theme-label',dark ? '라이트 모드' : '다크 모드');
  saveStorage('cxr14-theme',value);
}
setTheme(readStorage('cxr14-theme','light') === 'dark' ? 'dark' : 'light');
$('#theme').addEventListener('click',() => setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));

function navigate() {
  const key = location.hash.slice(1).split('?')[0]; currentView = Object.hasOwn(views,key) ? key : 'overview';
  for (const node of document.querySelectorAll('.view')) node.hidden = node.id !== `view-${currentView}`;
  for (const node of document.querySelectorAll('nav [data-view]')) {
    if (node.dataset.view === currentView) node.setAttribute('aria-current','page'); else node.removeAttribute('aria-current');
  }
  text('page-title',views[currentView][0]); text('page-description',views[currentView][1]);
  $('#sidebar').classList.remove('open'); $('#menu').setAttribute('aria-expanded','false'); hideTooltip();
  window.scrollTo({top:0,behavior:'instant'});
}
window.addEventListener('hashchange',navigate); navigate();
$('#menu').addEventListener('click',() => { const open = $('#sidebar').classList.toggle('open'); $('#menu').setAttribute('aria-expanded',String(open)); });

function selectCondition(id) {
  if (!state?.conditions?.some(item => item.id === id)) return;
  selected = id; saveStorage('cxr14-condition',id); hideTooltip(); render();
}
function selectPhase(key) {
  if (!phases.some(p => p.key === key)) return;
  selectedPhase = key; saveStorage('cxr14-phase',key); hideTooltip(); render();
}
$('#condition-select').addEventListener('change',event => selectCondition(event.target.value));
$('#curve-metric').addEventListener('change',event => { metric = event.target.value; hideTooltip(); renderCurve(); });

function renderStatus() {
  const status = state?.status, s = status?.state ?? 'unknown';
  const live = !stale && status?.live === true && s === 'running';
  let title = !state ? '기록 연결 중' : s === 'not_started' ? '아직 시작하지 않은 실험입니다' : s === 'running' ? live ? '실제 실행을 관측하고 있습니다' : '실행 기록을 확인하고 있습니다' : s === 'completed' ? '완료 기록이 저장되었습니다' : s === 'failed' ? '오류 기록을 확인해 주세요' : s === 'stopped' ? '실험이 중단된 상태입니다' : '실행 상태를 확인할 수 없습니다';
  if (!state) title = '실험 기록을 연결하고 있습니다';
  if (stale && state) title = '연결이 끊겨 마지막 관측을 표시합니다';
  text('hero-title',title);
  text('hero-state',stale ? '현재 실행 확인 불가' : s === 'not_started' ? '실행 승인 대기' : live ? '현재 프로세스 관측' : '저장 기록 기준');
  text('hero-note',s === 'not_started' ? '학습·보정·평가를 아직 실행하지 않았습니다. 시작이 필요하면 채팅에서 지시해 주세요. 이 화면에는 실행 제어 기능이 없습니다.' : `${status?.label || '기록을 기다립니다.'} ${live ? '실행 관측과 저장된 수치를 구분해서 읽어 주세요.' : '저장 기록만으로 현재 학습이 살아 있다고 판단하지 않습니다.'}`);
  const liveLabel = stale ? '마지막 관측 · 연결 끊김' : live ? '실행 관측 확인' : s === 'not_started' ? '미실행 · 승인 대기' : labels[s] || '확인 필요';
  $('#live-status').textContent = liveLabel; $('#live-status').dataset.state = s;
  text('updated',status?.updated_at ? formatTime(status.updated_at) : '저장 시각 미확인');
  text('sidebar-update',status?.updated_at ? `마지막 기록 ${formatTime(status.updated_at)}` : '실행 기록 없음');
  const sum = state?.summary;
  put('overview-stats',[
    ['독립 학습 조건',sum ? raw(sum.total_conditions) : '—','원본 1 · 블러 20 · 모자이크 20'],
    ['완료한 조건',sum ? `${raw(sum.completed_conditions)} / ${raw(sum.total_conditions)}` : '미확인','학습·평가의 완료 근거 기준'],
    ['저장된 에폭 기록',sum ? raw(sum.history_epochs) : '미측정','모든 조건의 실제 저장 기록'],
    ['현재 실행 상태',live ? '실행 관측' : s === 'not_started' ? '미실행' : stale ? '확인 불가' : labels[s] || '확인 불가','화면은 읽기 전용']
  ].map(([label,value,note],i) => `<div class="stat"><span>${escape(label)}</span><strong${i===3 ? ' class="small-stat"' : ''}>${escape(value)}</strong><small>${escape(note)}</small></div>`).join(''));
}

function progressHtml(c) {
  const p = state?.status?.progress;
  const matching = p && p.condition === c?.id && p.phase === selectedPhase;
  const epoch = matching ? integer(p.epoch) : null, step = matching ? integer(p.step) : null, steps = matching ? integer(p.steps) : null, epochs = matching ? integer(p.epochs) : null;
  const valid = epoch !== null && epoch >= 1 && epochs > 0 && epoch <= epochs && step !== null && steps > 0 && step <= steps;
  const phase = phases.find(row => row.key === selectedPhase);
  const activeLabel = matching && !stale && state.status.live === true ? '현재 관측' : matching ? '마지막 저장 관측' : '해당 조건·단계의 배치 기록 없음';
  if (!valid) return `<p class="subtle">${escape(phase.label)} · ${escape(activeLabel)}</p>${empty('배치 진행 미측정','완료 에폭 기록이 있더라도 현재 배치 수와 분모를 임의로 만들지 않습니다.',true)}`;
  const epochPercent = rationalPercent(step,steps), numerator = (epoch-1)*steps+step, denominator = epochs*steps;
  const totalPercent = rationalPercent(numerator,denominator);
  return `<p class="help-note">${escape(phase.label)} · ${escape(activeLabel)}</p>${[
    ['현재 에폭의 배치',epochPercent,step/steps,`${epoch}에폭 · ${step.toLocaleString('ko-KR')} / ${steps.toLocaleString('ko-KR')} 배치`],
    ['최대 예정 에폭 기준',totalPercent,numerator/denominator,`${epoch} / ${epochs}에폭 · 조기 종료 전 설정 상한 기준`]
  ].map(([label,value,ratio,note],i) => `<div class="progress-block"><div class="progress-top"><span>${escape(label)}</span><strong>${escape(value)}</strong></div><div class="progress-track" role="progressbar" aria-label="${escape(label)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${ratio*100}" data-progress="${i}"><span></span></div><div class="progress-bottom"><span>${escape(note)}</span><span>시간 완료율 아님</span></div></div>`).join('')}<p class="help-note">남은 배치 ${(steps-step).toLocaleString('ko-KR')} · ETA는 계산하지 않습니다. 손실 ${escape(raw(p.loss))} · 학습률 ${escape(raw(p.learning_rate))}</p><details class="raw-details" data-detail-key="progress"><summary data-focus-key="raw-progress">진행 원값 펼치기</summary><pre>${escape(jsonText(p))}</pre></details>`;
}

function renderConditions() {
  const c = condition(), list = state?.conditions ?? [];
  const options = list.map(item => `<option value="${escape(item.id)}">${escape(conditionLabel(item))} · ${escape(strength(item))}</option>`).join('');
  const select = $('#condition-select');
  if (select.dataset.options !== options) { select.innerHTML = options || '<option value="">조건 기록 대기</option>'; select.dataset.options = options; }
  select.value = c?.id ?? ''; select.disabled = !list.length;
  text('selection-status',c ? labels[c.status] || '확인 필요' : '기록 대기');
  text('pipeline-condition',`${conditionLabel(c)} · ${strength(c)}`);
  put('pipeline-stages',phases.map((p,i) => {
    const record = phaseData(c,p);
    return `<article class="stage-panel" data-scene-phase="${p.key}"><div class="stage-number"><span>0${i+1}</span>${badge(record.status)}</div><h3>${p.short}</h3><p>${escape(p.description)}</p><div class="stage-bottom"><span>최대 ${escape(raw(record.max_epochs ?? p.max))}에폭</span><button class="phase-open" data-phase="${p.key}" data-go="curves" data-focus-key="scene-${p.key}">기록 보기 ↗</button></div></article>`;
  }).join(''));
  pipeline.update({live:!stale && state?.status?.live === true && state?.status?.active_condition === c?.id,phase:state?.status?.phase});
  put('overview-progress',progressHtml(c));
  for (const bar of $('#overview-progress').querySelectorAll('.progress-track')) bar.firstElementChild.style.width = `${Math.max(0,Math.min(100,Number(bar.getAttribute('aria-valuenow'))))}%`;
  const filtered = list.filter(item => modeFilter === 'all' || item.mode === modeFilter);
  text('condition-count',`${filtered.length}개 조건`);
  put('condition-grid',filtered.map(item => `<button class="condition-card" data-condition="${escape(item.id)}" data-focus-key="condition-${escape(item.id)}" aria-pressed="${item.id === selected}"><strong>${escape(conditionLabel(item))}</strong><small>${escape(strength(item))}</small>${badge(item.status)}</button>`).join(''));
  if (!c) { put('condition-details',empty('조건 기록을 기다립니다','연결된 실험의 조건만 표시합니다.')); return; }
  put('condition-details',`<div class="detail-heading"><div><p class="eyebrow">선택 조건 상세</p><h2>${escape(conditionLabel(c))}</h2><p>${escape(strength(c))} · ${escape(c.id)}</p></div>${badge(c.status)}</div><dl class="detail-facts"><div><dt>초기화 계획</dt><dd>조건별 새 ImageNet 초기화</dd></div><div><dt>강도 보정</dt><dd>${c.calibrated ? '조건 정의 확인' : '보정 후 결정'}</dd></div><div><dt>학습 범위</dt><dd>다른 조건의 상태 승계 없음</dd></div></dl><div class="phase-list">${phases.map((p,i) => {
    const record=phaseData(c,p);return `<article class="phase-item${p.key===selectedPhase ? ' selected' : ''}"><span class="eyebrow">STEP 0${i+1}</span><h3>${escape(p.label)}</h3><p>${escape(p.description)}</p>${badge(record.status)}<p>저장 에폭 ${escape(raw(record.epochs))} · 최대 ${escape(raw(record.max_epochs ?? p.max))}</p><button data-phase="${p.key}" data-go="curves" data-focus-key="detail-${p.key}">이 단계의 곡선 보기 →</button></article>`;
  }).join('')}</div><p class="help-note">최대 에폭 100·30·50은 설정 상한입니다. 세 단계의 진행률 평균을 전체 소요 시간으로 표시하지 않습니다. 완료 여부는 실제 완료 기록을 따릅니다.</p>`);
  put('curve-phases',phases.map(p => `<button data-phase="${p.key}" data-focus-key="curve-${p.key}" aria-pressed="${selectedPhase===p.key}">${escape(p.short)}</button>`).join(''));
}

function renderChecks() {
  const checks = Array.isArray(state?.checks) ? state.checks : [];
  const rows = checks.map(row => `<div class="check-row"><div>${escape(row.title)}<small>${escape(row.detail ?? '')}</small></div>${badge(row.status)}</div>`).join('');
  put('overview-checks',rows ? `<div class="check-list">${rows}</div>` : empty('확인 기록 대기','검사 결과를 만들어 표시하지 않습니다.',true));
  put('checks-table',rows ? `<div class="check-list">${rows}</div>` : empty('확인 기록 없음','서버가 제공한 확인 항목이 아직 없습니다.',true));
  put('warnings',(state?.warnings ?? []).map(row => `<p class="warning-note">${escape(typeof row === 'string' ? row : row.detail ?? row.message ?? JSON.stringify(row))}</p>`).join(''));
  const logs=state?.logs ?? [];
  text('log-output',logs.length ? logs.map(row => typeof row === 'string' ? row : JSON.stringify(row)).join('\n') : '실행 기록이 아직 없습니다. 화면을 여는 것만으로 학습은 시작되지 않습니다.');
}

function renderCurve() {
  const c = condition(), records = measuredRecords(c), p = phases.find(row => row.key === selectedPhase);
  text('curve-title',`${conditionLabel(c)} · ${p.label}`); text('history-count',`${records.length}개 에폭 기록`);
  text('chart-range',records.length ? '선택한 조건·단계의 저장 기록' : '아직 기록 없음');
  const definitions = metric === 'loss' ? [['train_loss','학습 손실','var(--accent)'],['val_loss','검증 손실','var(--chart-other)']] : [[metric,metric === 'val_auc' ? '검증 AUC' : metric === 'map_at_r' ? '검증 mAP@R' : '검증 P@1','var(--accent)']];
  chartPoints = new Map();
  const series = definitions.map(([key,label,color]) => ({key,label,color,values:records.map((row,index) => {const value=number(row[key]);return {row,index,x:number(row.epoch),y:metric!=='loss'&&value!==null&&(value<0||value>1) ? null : value};})}));
  const valid = series.flatMap(s => s.values.filter(v => v.x !== null && v.x >= 0 && v.y !== null));
  if (!valid.length) { put('chart',empty('이 단계의 관측값이 아직 없습니다','첫 에폭 기록이 저장되면 실제 점이 표시됩니다. 미측정 값을 0이나 예시 곡선으로 대신하지 않습니다.')); put('chart-legend',''); }
  else {
    const width=900,height=340,left=68,right=26,top=25,bottom=52;
    const xmin=Math.min(...valid.map(v=>v.x)),xmax=Math.max(...valid.map(v=>v.x));
    const ymin=metric==='loss' ? Math.min(0,...valid.map(v=>v.y)) : 0;
    const ymax=metric==='loss' ? Math.max(...valid.map(v=>v.y),ymin+0.01)*1.1 : 1;
    const x=v => left+(v-xmin)/Math.max(1,xmax-xmin)*(width-left-right), y=v => height-bottom-(v-ymin)/Math.max(0.01,ymax-ymin)*(height-top-bottom);
    let svg=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escape(conditionLabel(c)+' '+p.label+' 실제 저장 에폭 곡선')}">`;
    for(let i=0;i<=4;i++){const value=ymin+(ymax-ymin)*i/4,py=y(value);svg+=`<line class="gridline" x1="${left}" x2="${width-right}" y1="${py}" y2="${py}"/><text x="${left-12}" y="${py+4}" text-anchor="end">${escape((metric==='precision_at_1'||metric==='map_at_r') ? percent(value).text : Number(value.toPrecision(3)))}</text>`;}
    for(let i=0;i<=4;i++){const value=xmin+(xmax-xmin)*i/4;svg+=`<text x="${x(value)}" y="${height-26}" text-anchor="middle">${escape(Number(value.toFixed(1)))}</text>`;}
    svg+=`<text x="${width/2}" y="${height-5}" text-anchor="middle" class="axis-label">저장 에폭</text>`;
    for (const s of series) {
      let segment=[]; let prev=null;
      const flush=()=>{if(segment.length>1)svg+=`<polyline points="${segment.join(' ')}" fill="none" stroke="${s.color}" stroke-width="2.5"/>`;segment=[];};
      for(const v of s.values){if(v.x===null||v.y===null||v.x<0){flush();prev=null;continue;}if(prev!==null&&v.x<=prev)flush();segment.push(`${x(v.x)},${y(v.y)}`);prev=v.x;}flush();
      for(const v of s.values){if(v.x===null||v.y===null||v.x<0)continue;const key=`${s.key}-${v.index}`;chartPoints.set(key,{...v,label:s.label,metric:s.key,phase:p.label,color:s.color,condition:conditionLabel(c),strength:strength(c)});svg+=`<circle class="series-point" cx="${x(v.x)}" cy="${y(v.y)}" r="5" fill="${s.color}" tabindex="0" role="button" aria-label="${escape(s.label+' · '+v.x+'에폭 · 원값 '+raw(v.row[s.key]))}" data-chart-point="${key}" data-focus-key="point-${key}"/>`;}
    }
    put('chart',svg+'</svg>');
    put('chart-legend',definitions.map(([,label],i)=>`<span class="legend-key${i ? ' other' : ''}"><i aria-hidden="true"></i>${escape(label)}</span>`).join(''));
  }
  put('history-table',records.length ? `<table><thead><tr><th>저장 에폭</th><th>학습 손실</th><th>검증 손실</th><th>검증 AUC</th><th>검증 P@1 원비율</th><th>검증 mAP@R 원비율</th><th>학습률</th></tr></thead><tbody>${records.map(row=>`<tr>${['epoch','train_loss','val_loss','val_auc','precision_at_1','map_at_r','learning_rate'].map(key=>`<td>${escape(raw(row[key]))}</td>`).join('')}</tr>`).join('')}</tbody></table>` : '<p class="help-note">이 조건·단계의 완료 에폭 기록이 없습니다.</p>');
}

function renderResults() {
  const c = condition(), resultStatus=c?.results_status ?? 'not_measured';
  $('#result-status').textContent=labels[resultStatus] || '확인 필요'; $('#result-status').dataset.state=resultStatus;
  text('result-note',c?.result_note || '완료 근거를 검증한 결과만 성능으로 표시합니다. 미측정은 0점이 아닙니다.');
  const results = c?.results ?? {};
  put('result-cards',['NIH','COVID19'].map(dataset => {
    const value = resultStatus === 'verified' ? results[dataset] : null;
    if (!value) return `<article class="result-card"><div class="result-heading"><h3>${dataset}</h3>${badge(resultStatus)}</div>${empty(resultStatus==='invalid' ? '결과를 표시할 수 없습니다' : '평가 결과 미측정',resultStatus==='invalid' ? '완료 근거의 조건·파일 결합을 확인하지 못했습니다.' : '이 조건의 학습·평가가 정상 완료되고 근거가 확인되면 표시합니다.',true)}</article>`;
    const ver=value.verification,ret=value.retrieval;
    const metrics=[['시험 판별 AUC',raw(ver?.auc),'저장된 시험 AUC 원값'],['검색 P@1',percent(ret?.precision_at_1).text,percent(ret?.precision_at_1).note],['mAP@R',percent(ret?.map_at_r).text,percent(ret?.map_at_r).note],['R-Precision',percent(ret?.r_precision).text,percent(ret?.r_precision).note]];
    const custom=percent(ret?.custom_attack_failure?.attack_failure_at_1_pct,true);
    return `<article class="result-card"><div class="result-heading"><h3>${dataset}</h3>${badge('verified')}</div><div class="metric-grid">${metrics.map(([label,value,note])=>`<div class="metric"><span>${escape(label)}</span><strong>${escape(value)}</strong><small>${escape(note)}</small></div>`).join('')}</div><p class="subtle">판별 쌍 ${escape(raw(ver?.n_pairs))} · 유효 검색 질의 ${escape(raw(ret?.eligible_queries))}</p><div class="custom-metric"><span>사용자 정의 · 1순위 공격 실패율</span><strong>${escape(custom.text)}</strong><p>${escape(custom.note)}<br>공식 논문 지표·익명성 보장이 아닙니다. 검색 주 P@1의 실패율입니다.</p></div></article>`;
  }).join(''));
  text('result-raw',resultStatus === 'verified' ? jsonText(results) : '미측정 또는 완료 근거 미확인: 성능 수치를 표시하지 않습니다.');
}

function safeMediaUrl(value) {
  if (typeof value !== 'string' || !/^\/api\/media\/[A-Za-z0-9_-]+$/.test(value)) return null;
  const url=new URL(value,location.href);return url.origin===location.origin ? url.href : null;
}
function renderMedia() {
  const c=condition(), merged=[...(c?.images ?? []),...(state?.media ?? []).filter(item=>item.condition_id===selected)];
  media = new Map();
  for(const item of merged)if(item.condition_id===selected&&safeMediaUrl(item.url)&&typeof item.id==='string')media.set(item.id,item);
  const filtered=[...media.values()].filter(item=>imageFilter==='all'||item.dataset===imageFilter||(imageFilter==='NIH'&&item.dataset==='NIH_ChestXray14'));
  text('image-count',`${filtered.length}개 실제 파일`);
  put('media-grid',filtered.length ? filtered.map(item=>`<article class="media-card"><button type="button" data-media="${escape(item.id)}" data-focus-key="media-${escape(item.id)}" aria-label="${escape((item.label || '저장 파일')+' 확대 보기')}"><img src="${escape(item.url)}" alt="${escape(item.label || '실제 저장 파일')}" loading="lazy"></button><div><h3>${escape(item.label || '저장 파일')}</h3><p>${escape(item.dataset || '자료 구분 미확인')} · ${escape(item.kind || '파일 종류 미확인')}</p><p>${escape(item.detail || '추가 설명 없음')}</p></div></article>`).join('') : empty('선택한 조건의 그림이 아직 없습니다','실제 대표사진·변환 입력·학습 그래프가 생성되어 카탈로그에 등록되면 표시합니다.'));
}

function renderDatasets() {
  const datasets=state?.datasets ?? [];
  put('dataset-cards',datasets.length ? datasets.map(data=>`<article class="dataset-card"><p class="eyebrow">${escape(data.id)}</p><h3>${escape(data.label)}</h3><p>${escape(data.role)}</p>${badge(data.available ? 'passed' : 'missing',data.available ? '원본 연결 확인' : '현재 연결 미확인')}<dl>${[['train','학습 계획'],['validation','검증 계획'],['test','시험 계획']].map(([key,label])=>`<div><dt>${label}</dt><dd>${integer(data.planned?.[key])===null ? '수량 미확인' : `${Number(data.planned[key]).toLocaleString('ko-KR')}장`}</dd></div>`).join('')}</dl><p class="help-note">계획 수량입니다. 디스크의 실제 파일 개수를 뜻하지 않습니다.</p></article>`).join('') : empty('데이터 구성 기록 대기','연결된 프로토콜의 계획만 표시합니다.'));
}
function renderConfig() {
  const config=state?.config;
  const rows=[['초기화·독립성','조건별 새 ImageNet 모델 · 다른 조건의 학습 상태 승계 없음'],['비교 seed',config ? raw(config.seed) : '미확인'],['배치 크기',config ? raw(config.batch_size) : '미확인'],['동일 환자 판별',config ? `최대 ${raw(config.verification?.max_epochs)}에폭 · patience ${raw(config.verification?.patience)}` : '미확인'],['검색 출력부',config ? `최대 ${raw(config.retrieval?.head_epochs)}에폭` : '미확인'],['검색 전체',config ? `최대 ${raw(config.retrieval?.full_epochs)}에폭` : '미확인'],['조건 구성','원본 1 · 블러 20 · 모자이크 20 · 총 41조건'],['현재 화면의 역할','13차 실행 기록 조회만 제공 · 실행 승인과 학습 제어 없음']];
  put('config-table',`<table><thead><tr><th>항목</th><th>계획·설정</th></tr></thead><tbody>${rows.map(([a,b])=>`<tr><th>${escape(a)}</th><td>${escape(b)}</td></tr>`).join('')}</tbody></table>`);
  text('config-raw',jsonText(config));
}
function render() {
  renderStatus();renderConditions();renderChecks();renderCurve();renderResults();renderMedia();renderDatasets();renderConfig();
}

// 설명 카드는 같은 테마의 실제 원값을 보여 주며 hover·초점·터치가 같은 내용을 사용합니다.
tooltip=document.createElement('div');tooltip.id='chart-tooltip';tooltip.className='chart-tooltip';tooltip.hidden=true;tooltip.setAttribute('role','tooltip');document.body.append(tooltip);
function hideTooltip(){if(tooltip)tooltip.hidden=true;tooltipPinned=false;document.querySelector('[aria-describedby="chart-tooltip"]')?.removeAttribute('aria-describedby');}
function showTooltip(target,pinned=false){
  const point=chartPoints.get(target.dataset.chartPoint);if(!point)return;
  tooltipPinned=pinned;const displayed=(point.metric==='precision_at_1'||point.metric==='map_at_r') ? percent(point.row[point.metric]).text : raw(point.row[point.metric]);
  tooltip.dataset.series=point.metric==='val_loss'?'other':'primary';
  tooltip.innerHTML=`<span class="eyebrow">${escape(point.condition)} · ${escape(point.strength)}</span><strong>${escape(point.label)}</strong><div class="tooltip-value" style="color:${point.color}">${escape(displayed)}</div><dl><div><dt>저장 에폭</dt><dd>${escape(raw(point.row.epoch))}</dd></div><div><dt>학습 단계</dt><dd>${escape(point.phase)}</dd></div><div><dt>저장 원값</dt><dd>${escape(raw(point.row[point.metric]))}</dd></div></dl><p>${(point.metric==='precision_at_1'||point.metric==='map_at_r') ? '검증 검색 성적입니다. 시험 성적·익명성 보장이 아닙니다.' : point.metric==='val_auc' ? '학습 중 검증 자료에서 관측한 AUC입니다. 최종 시험 AUC와 구분합니다.' : '이 에폭에서 저장한 손실입니다. 정확도 백분율이 아닙니다.'}</p>`;
  tooltip.hidden=false;target.setAttribute('aria-describedby','chart-tooltip');
  const rect=target.getBoundingClientRect(),box=tooltip.getBoundingClientRect(),gap=12;
  tooltip.style.left=`${Math.max(10,Math.min(innerWidth-box.width-10,rect.left+rect.width/2-box.width/2))}px`;
  tooltip.style.top=`${Math.max(10,rect.top-box.height-gap>=10 ? rect.top-box.height-gap : Math.min(innerHeight-box.height-10,rect.bottom+gap))}px`;
}
document.addEventListener('pointerover',event=>{const target=event.target.closest?.('[data-chart-point]');if(target)showTooltip(target);});
document.addEventListener('pointerout',event=>{if(event.target.closest?.('[data-chart-point]')&&!tooltipPinned)hideTooltip();});
document.addEventListener('focusin',event=>{if(event.target.matches?.('[data-chart-point]'))showTooltip(event.target);});
document.addEventListener('focusout',event=>{if(event.target.matches?.('[data-chart-point]')&&!tooltipPinned)hideTooltip();});

function updateZoom(){const image=$('#media-image');image.classList.toggle('zoomed',zoom>1);image.style.width=`${zoom*100}%`;text('zoom-label',`${Math.round(zoom*100)}%`);$('#zoom-out').disabled=zoom<=1;$('#zoom-in').disabled=zoom>=3;}
function openMedia(id,opener){const item=media.get(id);if(!item)return;lastMediaFocus=opener;zoom=1;text('media-title',item.label||'실제 저장 파일');text('media-detail',item.detail||'추가 설명이 제공되지 않았습니다.');$('#media-image').src=item.url;$('#media-image').alt=item.label||'실제 저장 파일';put('media-metadata',[['조건',conditionLabel(condition())],['실제 강도',strength(condition())],['데이터셋',raw(item.dataset)],['파일 종류',raw(item.kind)]].map(([key,value])=>`<div><dt>${escape(key)}</dt><dd>${escape(value)}</dd></div>`).join(''));updateZoom();$('#media-dialog').showModal();$('#media-close').focus();}
$('#media-close').addEventListener('click',()=>$('#media-dialog').close());
$('#media-dialog').addEventListener('click',event=>{if(event.target===$('#media-dialog')){const r=event.target.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)event.target.close();}});
$('#media-dialog').addEventListener('close',()=>{lastMediaFocus?.focus({preventScroll:true});$('#media-image').removeAttribute('src');});
$('#zoom-in').addEventListener('click',()=>{zoom=Math.min(3,zoom+.25);updateZoom();});$('#zoom-out').addEventListener('click',()=>{zoom=Math.max(1,zoom-.25);updateZoom();});$('#zoom-reset').addEventListener('click',()=>{zoom=1;updateZoom();});
document.addEventListener('keydown',event=>{if(event.key==='Escape')hideTooltip();if(event.target.matches?.('[data-chart-point]')&&(event.key==='Enter'||event.key===' ')){event.preventDefault();showTooltip(event.target,true);}});
document.addEventListener('click',event=>{
  const button=event.target.closest('button');if(!button){if(!event.target.closest('#chart-tooltip'))hideTooltip();return;}
  if(button.dataset.condition)selectCondition(button.dataset.condition);
  if(button.dataset.phase)selectPhase(button.dataset.phase);
  if(button.dataset.go)location.hash=button.dataset.go;
  if(button.dataset.mode){modeFilter=button.dataset.mode;for(const b of $('#mode-filter').querySelectorAll('button'))b.setAttribute('aria-pressed',String(b===button));renderConditions();}
  if(button.dataset.imageFilter){imageFilter=button.dataset.imageFilter;for(const b of $('#image-filter').querySelectorAll('button'))b.setAttribute('aria-pressed',String(b===button));renderMedia();}
  if(button.dataset.media)openMedia(button.dataset.media,button);
});
document.addEventListener('click',event=>{const point=event.target.closest?.('[data-chart-point]');if(point)showTooltip(point,true);});
window.addEventListener('resize',hideTooltip);window.addEventListener('scroll',()=>{if(!tooltipPinned)hideTooltip();},{passive:true});

async function refresh(){
  if(busy)return;busy=true;$('#refresh').disabled=true;const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),12000);
  try{
    const response=await fetch('/api/state',{method:'GET',cache:'no-store',signal:controller.signal});
    if(!response.ok)throw new Error(`상태 조회 응답 ${response.status}`);
    const next=await response.json();
    if(!next||!Array.isArray(next.conditions)||!next.status||next.project?.experiment_round!==13||next.project?.dashboard_round!==14)throw new Error('현재 13차 실험·14차 화면의 상태 응답이 아닙니다.');
    state=next;stale=false;$('#connection-alert').hidden=true;
    if(!state.conditions.some(item=>item.id===selected)){selected=state.conditions[0]?.id||'original_000';saveStorage('cxr14-condition',selected);}
    hideTooltip();render();
  }catch(error){stale=true;const alert=$('#connection-alert');alert.hidden=false;alert.textContent=`관측 연결을 확인할 수 없습니다. ${state?'마지막으로 받은 기록을 유지하며 현재 실행을 확인할 수 없습니다.':'실행·완료·성능을 추정해서 표시하지 않습니다.'} (${error.name==='AbortError'?'응답 시간 초과':error.message})`;hideTooltip();render();pipeline.update({live:false,phase:null});}
  finally{clearTimeout(timer);busy=false;$('#refresh').disabled=false;}
}
$('#refresh').addEventListener('click',refresh);
render();refresh();setInterval(refresh,3000);
