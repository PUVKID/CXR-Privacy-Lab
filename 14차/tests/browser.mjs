import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import { fileURLToPath } from 'node:url';
const evidence = fileURLToPath(new URL('../work/화면검사/', import.meta.url));
await fs.mkdir(evidence, { recursive: true });
const browser = await chromium.launch({ headless: true });
const errors = []; const failedRequests = []; const checks = [];
const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, deviceScaleFactor: 1 });
const page = await context.newPage();
page.on('pageerror', e => errors.push(e.message));
page.on('response', r => { if (r.status() >= 400 && !r.url().endsWith('favicon.ico')) failedRequests.push([r.url(), r.status()]); });
const base = process.env.CXR_DASHBOARD_URL || 'http://127.0.0.1:8787/';
async function checkView(id) {
  await page.locator(`nav a[data-view="${id}"]`).click();
  await page.locator(`#view-${id}`).waitFor({ state: 'visible' });
  assert.equal(await page.locator('.view:visible').count(), 1);
  const dimensions = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth }));
  assert.ok(dimensions.scroll <= dimensions.width + 1, `${id}: 본문 가로 넘침 ${JSON.stringify(dimensions)}`);
}
try {
  await page.goto(base); await page.waitForFunction(() => document.querySelector('#condition-select')?.options.length === 41);
  assert.match(await page.locator('#hero-title').innerText(), /아직|시작|미실행/);
  assert.equal(await page.locator('#chart circle').count(), 0);
  assert.equal(await page.locator('#media-grid img').count(), 0);
  checks.push('실제 13차 미실행·41조건·가짜 곡선과 사진 없음');
  await page.screenshot({ path: evidence + '/개요_라이트.png', fullPage: true });
  const motion = page.locator('#motion'); const before = await motion.boundingBox();
  await motion.hover(); const after = await motion.boundingBox();
  assert.equal(before.width, after.width); assert.equal(before.height, after.height);
  await motion.focus(); assert.equal(await motion.evaluate(el => document.activeElement === el), true);
  await motion.click(); checks.push('모션 hover 크기 유지·키보드 초점·정지 조작');
  for (const view of ['conditions','curves','images','results','datasets','protocol','logs']) await checkView(view);
  checks.push('8개 카테고리 각각 열림·한 주제만 표시·데스크톱 가로 넘침 없음');
  await checkView('conditions');
  await page.locator('[data-mode="blur"]').click();
  await page.selectOption('#condition-select', 'blur_020');
  assert.match(await page.locator('#condition-details').innerText(), /블러|20/);
  await page.locator('#refresh').click(); await page.waitForTimeout(1700);
  assert.equal(await page.locator('#condition-select').inputValue(), 'blur_020');
  checks.push('블러 필터·20강도 선택·새로고침 선택 보존');
  await checkView('overview');
  await page.locator('#theme').click();
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
  await page.screenshot({ path: evidence + '/개요_다크.png', fullPage: true });
  await page.reload(); await page.waitForFunction(() => document.querySelector('#condition-select')?.options.length === 41);
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
  assert.equal(await page.locator('#condition-select').inputValue(), 'blur_020');
  checks.push('다크 테마·조건 새로 열기 후 보존');
  await page.locator('#theme').click();
  for (const width of [768,390]) {
    await page.setViewportSize({ width, height: 844 });
    for (const view of ['overview','conditions','curves','images','results','datasets','protocol','logs']) await checkView(view);
    await checkView('overview');
    await page.screenshot({ path: evidence + `/모바일_${width}.png`, fullPage: true });
  }
  checks.push('768·390px 모든 카테고리 탐색·문서 가로 넘침 없음');
  await page.emulateMedia({ reducedMotion: 'reduce' }); await checkView('overview');
  const activeAnimations = await page.locator('#pipeline').evaluate(el => el.getAnimations({ subtree: true }).filter(a => a.playState === 'running').length);
  assert.equal(activeAnimations, 0); checks.push('모션 축소 환경에서 구조 모형 애니메이션 정지');
  assert.deepEqual(errors, []); assert.deepEqual(failedRequests, []);
  await fs.writeFile(evidence + '/실제화면_결과.json', JSON.stringify({ passed: true, checks, errors, failedRequests, source: '실제 13차 미실행 상태', timestamp: new Date().toISOString() }, null, 2));
  console.log(JSON.stringify({ passed: true, checks }));
} catch (error) {
  await page.screenshot({ path: evidence + '/실패화면.png', fullPage: true }).catch(() => {});
  await fs.writeFile(evidence + '/실제화면_실패.json', JSON.stringify({ error: error.message, errors, failedRequests, checks }, null, 2));
  throw error;
} finally { await browser.close(); }
