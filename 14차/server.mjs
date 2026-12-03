import http from 'node:http';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createReader, safeFile } from './adapter.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.ttf': 'font/ttf', '.woff2': 'font/woff2',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.txt': 'text/plain; charset=utf-8' };

export function createDashboardServer({ root, webRoot = path.join(HERE, '화면'), reader = createReader({ root }) } = {}) {
  let cached = null; let pending = null; let cachedAt = 0;
  async function state() {
    if (cached && Date.now() - cachedAt < 1500) return cached;
    if (!pending) pending = reader.snapshot().then(value => { cached = value; cachedAt = Date.now(); return value; }).finally(() => { pending = null; });
    return pending;
  }
  return http.createServer(async (req, res) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
    res.setHeader('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'");
    res.setHeader('Cache-Control', 'no-store');
    const send = (status, body, type = 'application/json; charset=utf-8') => {
      res.writeHead(status, { 'Content-Type': type });
      res.end(req.method === 'HEAD' ? undefined : type.startsWith('application/json') ? JSON.stringify(body) : body);
    };
    try {
      if (!/^(127\.0\.0\.1|localhost)(:\d+)?$/.test(req.headers.host || '')) return send(403, { error: '이 PC에서만 조회할 수 있습니다.' });
      if (!['GET', 'HEAD'].includes(req.method)) { res.setHeader('Allow', 'GET, HEAD'); return send(405, { error: '조회 전용입니다. 실험 실행 요청을 받지 않습니다.' }); }
      const url = new URL(req.url, 'http://127.0.0.1');
      if (url.pathname === '/api/state') return send(200, await state());
      if (url.pathname === '/api/health') return send(200, { service: 'CXR14-dashboard', read_only: true, training_start_available: false });
      if (url.pathname.startsWith('/api/media/')) {
        const entry = await reader.mediaFile(url.pathname.slice('/api/media/'.length));
        if (!entry) return send(404, { error: '현재 실험에 등록된 그림이 없습니다.' });
        const buffer = await fs.readFile(entry.target);
        res.writeHead(200, { 'Content-Type': TYPES[path.extname(entry.target).toLowerCase()] || 'application/octet-stream' });
        return res.end(req.method === 'HEAD' ? undefined : buffer);
      }
      if (url.pathname.startsWith('/api/')) return send(404, { error: '지원하지 않는 조회입니다.' });
      const relative = url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname).slice(1);
      if (!TYPES[path.extname(relative).toLowerCase()]) return send(404, { error: '파일이 없습니다.' });
      const entry = await safeFile(webRoot, relative, 20 * 1024 * 1024);
      if (!entry) return send(404, { error: '화면 파일이 없습니다.' });
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(relative).toLowerCase()] });
      res.end(req.method === 'HEAD' ? undefined : await fs.readFile(entry.target));
    } catch (error) {
      send(500, { error: '조회 중 문제가 발생했습니다. 기존 학습 파일은 변경하지 않았습니다.', detail: error.message });
    }
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const index = process.argv.indexOf('--port');
  const port = index < 0 ? 8787 : Number(process.argv[index + 1]);
  if (!Number.isInteger(port) || port < 1024 || port > 65535) throw new Error('조회 서버 포트 오류');
  const server = createDashboardServer();
  server.on('error', error => { console.error(error.message); process.exitCode = 1; });
  server.listen(port, '127.0.0.1', () => console.log(`CXR14 조회 대시보드 http://127.0.0.1:${port}/ · 학습 실행 기능 없음`));
}
