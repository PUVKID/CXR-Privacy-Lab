// 실제 영상 대신 조건 내부의 모델 연결과 현재 단계만 보여 주는 입체 도식입니다.
export function createPipeline(element, motionButton) {
  let paused = false;
  try { paused = localStorage.getItem('cxr14-motion') === 'paused'; } catch {}
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const sync = () => {
    element.classList.toggle('motion-paused', paused || reduced.matches);
    motionButton.setAttribute('aria-pressed', String(paused));
    document.querySelector('#motion-label').textContent = paused ? '모션 재생' : '모션 정지';
    motionButton.title = reduced.matches ? '운영체제의 모션 축소 설정을 적용하고 있습니다.' : '구조 안내 움직임을 정지하거나 재생합니다.';
  };
  motionButton.addEventListener('click', () => {
    paused = !paused;
    try { localStorage.setItem('cxr14-motion', paused ? 'paused' : 'playing'); } catch {}
    sync();
  });
  reduced.addEventListener('change', sync);
  sync();
  return {
    update({ live, phase }) {
      element.classList.toggle('has-live-phase', live === true && typeof phase === 'string');
      for (const item of element.querySelectorAll('[data-scene-phase]')) {
        item.classList.toggle('live-stage', live === true && item.dataset.scenePhase === phase);
      }
    }
  };
}
