'use strict';

const http = require('node:http');
const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { pipeline } = require('node:stream');

const mime = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.ico': 'image/x-icon', '.woff': 'font/woff', '.woff2': 'font/woff2',
  '.webp': 'image/webp', '.txt': 'text/plain; charset=utf-8'
};
const hopHeaders = ['connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailer', 'transfer-encoding', 'upgrade'];
const safeErrorCodes = new Set(['ECONNREFUSED', 'ECONNRESET', 'ETIMEDOUT', 'ENOTFOUND', 'EAI_AGAIN', 'ENOENT', 'EACCES', 'EPERM', 'EIO', 'ERR_STREAM_PREMATURE_CLOSE', 'ERR_STREAM_DESTROYED', 'CERT_HAS_EXPIRED', 'UNABLE_TO_VERIFY_LEAF_SIGNATURE']);

function logFailure(context, error) {
  console.error(`${context}: ${safeErrorCodes.has(error?.code) ? error.code : 'IO_ERROR'}`);
}

function logStreamFailure(context, error, response) {
  if (!error) return;
  if (response.destroyed && ['ERR_STREAM_PREMATURE_CLOSE', 'ECONNRESET'].includes(error.code)) return;
  logFailure(context, error);
}

function cleanHeaders(headers) {
  const cleaned = { ...headers };
  for (const name of String(headers.connection || '').split(',')) delete cleaned[name.trim().toLowerCase()];
  for (const name of hopHeaders) delete cleaned[name];
  return cleaned;
}

function jsonError(response, status, detail) {
  if (response.headersSent) { response.destroy(); return; }
  response.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  response.end(JSON.stringify({ detail }));
}

function createServer({ apiUrl = process.env.API_URL, staticRoot = path.join(__dirname, 'dist', 'browser') } = {}) {
  let target;
  try { target = new URL(apiUrl); } catch { throw new Error('API_URL must be the HTTPS origin of the API Web App.'); }
  if (target.protocol !== 'https:' || target.username || target.password || target.search || target.hash || target.pathname !== '/') {
    throw new Error('API_URL must be a fixed HTTPS origin, with no credentials, path, query, or fragment.');
  }
  const root = path.resolve(staticRoot);
  return http.createServer(async (request, response) => {
    response.setHeader('X-Content-Type-Options', 'nosniff');
    response.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
    const rawUrl = request.url || '/';
    if (!rawUrl.startsWith('/') || rawUrl.startsWith('//')) { jsonError(response, 400, 'Invalid request path.'); return; }
    const pathname = rawUrl.split('?')[0];
    if (pathname === '/api' || pathname.startsWith('/api/')) {
      const headers = cleanHeaders(request.headers);
      headers.host = target.host;
      let clientDisconnected = false;
      // Retain the browser's Origin and cookies; the API validates PUBLIC_ORIGIN.
      const upstream = https.request({
        hostname: target.hostname, port: target.port || 443, method: request.method,
        path: rawUrl, headers, timeout: 60000
      }, upstreamResponse => {
        response.writeHead(upstreamResponse.statusCode || 502, cleanHeaders(upstreamResponse.headers));
        upstreamResponse.on('error', error => { if (!clientDisconnected) logFailure('API response failure', error); });
        pipeline(upstreamResponse, response, error => logStreamFailure('API response stream failure', error, response));
      });
      upstream.on('timeout', () => upstream.destroy(Object.assign(new Error('Upstream timeout'), { code: 'ETIMEDOUT' })));
      upstream.on('error', error => {
        if (clientDisconnected) return;
        logFailure('API upstream failure', error);
        jsonError(response, 502, 'The API is unavailable. Please try again shortly.');
      });
      request.on('aborted', () => { clientDisconnected = true; upstream.destroy(); });
      request.on('error', error => {
        if (!clientDisconnected) logFailure('API request stream failure', error);
        upstream.destroy();
      });
      response.on('close', () => { if (!response.writableFinished) { clientDisconnected = true; upstream.destroy(); } });
      request.pipe(upstream);
      return;
    }
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      response.setHeader('Allow', 'GET, HEAD');
      jsonError(response, 405, 'Method not allowed.');
      return;
    }
    let decoded;
    try { decoded = decodeURIComponent(pathname); } catch { jsonError(response, 400, 'Invalid request path.'); return; }
    if (decoded.includes('\0') || decoded.includes('\\') || decoded.split('/').includes('..')) {
      jsonError(response, 400, 'Invalid request path.');
      return;
    }
    const file = path.resolve(root, `.${decoded}`);
    if (file !== root && !file.startsWith(`${root}${path.sep}`)) { jsonError(response, 403, 'Forbidden.'); return; }
    const serve = async filename => {
      const stat = await fs.promises.stat(filename);
      if (!stat.isFile()) return false;
      const ext = path.extname(filename).toLowerCase();
      response.writeHead(200, {
        'Content-Type': mime[ext] || 'application/octet-stream', 'Content-Length': stat.size,
        'Cache-Control': ext === '.html' ? 'no-cache' : /-[A-Z0-9]{8,}\./i.test(path.basename(filename)) ? 'public, max-age=31536000, immutable' : 'public, max-age=3600'
      });
      if (request.method === 'HEAD') response.end();
      else pipeline(fs.createReadStream(filename), response, error => logStreamFailure('Static file stream failure', error, response));
      return true;
    };
    try {
      if (await serve(file)) return;
    } catch (error) {
      if (error.code !== 'ENOENT' && error.code !== 'ENOTDIR') { logFailure('Static file access failure', error); jsonError(response, 500, 'Unable to serve the application.'); return; }
    }
    if (path.extname(decoded)) { jsonError(response, 404, 'File not found.'); return; }
    try { if (await serve(path.join(root, 'index.html'))) return; }
    catch (error) {
      if (error.code !== 'ENOENT' && error.code !== 'ENOTDIR') {
        logFailure('Application entry access failure', error);
        jsonError(response, 500, 'Unable to serve the application.');
        return;
      }
    }
    jsonError(response, 503, 'Application build not found.');
  });
}

if (require.main === module) {
  try {
    const server = createServer();
    const port = Number(process.env.PORT || 8080);
    server.listen(port, '0.0.0.0', () => console.log(`Frontend listening on port ${port}`));
    server.on('error', error => { console.error(error.message); process.exitCode = 1; });
    for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => server.close());
  } catch (error) { console.error(error.message); process.exitCode = 1; }
}
module.exports = { createServer };
