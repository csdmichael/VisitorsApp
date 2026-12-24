'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const https = require('node:https');
const { PassThrough } = require('node:stream');
const { createServer } = require('./server.cjs');

async function withServer(action) {
  const server = createServer({ apiUrl: 'https://127.0.0.1:1' });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  try { await action(origin); } finally { await new Promise(resolve => server.close(resolve)); }
}
function rawRequest(origin, requestPath) {
  return new Promise((resolve, reject) => {
    http.get(origin + requestPath, response => { response.resume(); response.on('end', () => resolve(response.statusCode)); }).on('error', reject);
  });
}

test('serves production entry and deep-link SPA fallback, including kiosk tokens', async () => {
  await withServer(async origin => {
    for (const route of ['/', '/dashboard', '/sites/12', '/kiosk/a-token']) {
      const response = await fetch(origin + route);
      assert.equal(response.status, 200);
      assert.match(response.headers.get('content-type'), /text\/html/);
      assert.match(await response.text(), /<app-root>/);
    }
    const head = await fetch(origin + '/reports', { method: 'HEAD' });
    assert.equal(head.status, 200);
    assert.equal(await head.text(), '');
  });
});
test('does not return SPA HTML for missing assets or unsupported methods', async () => {
  await withServer(async origin => {
    assert.equal((await fetch(origin + '/missing.js')).status, 404);
    assert.equal((await fetch(origin + '/dashboard', { method: 'POST' })).status, 405);
  });
});
test('rejects encoded traversal and never accepts an arbitrary proxy destination', async () => {
  assert.throws(() => createServer({ apiUrl: 'http://example.com' }), /HTTPS/);
  assert.throws(() => createServer({ apiUrl: 'https://example.com/api' }), /fixed HTTPS/);
  await withServer(async origin => {
    assert.equal(await rawRequest(origin, '/%2e%2e%5cpackage.json'), 400);
    const response = await fetch(origin + '/api/auth/me?target=https://example.com');
    assert.equal(response.status, 502);
    assert.match((await response.json()).detail, /API is unavailable/);
  });
});
test('proxy retains browser Origin, cookies, method, query, body and Set-Cookie', async t => {
    let received;
    let body = '';
    t.mock.method(https, 'request', (options, callback) => {
      received = options;
      const upstream = new PassThrough();
      upstream.on('data', chunk => { body += chunk; });
      upstream.on('finish', () => {
        const response = new PassThrough();
        response.statusCode = 200;
        response.headers = { 'content-type': 'application/json', 'set-cookie': ['staff=example; HttpOnly; Secure; SameSite=Lax'] };
        callback(response);
        response.end('{"message":"verified"}');
      });
      return upstream;
    });
    await withServer(async origin => {
      const response = await fetch(origin + '/api/auth/verify?source=ui', {
        method: 'POST',
        headers: { Origin: 'https://ui.example.test', Cookie: 'staff=example', 'Content-Type': 'application/json' },
        body: '{"email":"staff@example.test","code":"123456"}'
      });
      assert.equal(response.status, 200);
      assert.equal(received.headers.origin, 'https://ui.example.test');
      assert.equal(received.headers.cookie, 'staff=example');
      assert.equal(received.hostname, '127.0.0.1');
      assert.equal(received.path, '/api/auth/verify?source=ui');
      assert.equal(received.method, 'POST');
      assert.equal(received.timeout, 60000);
      assert.match(body, /staff@example.test/);
      assert.match(response.headers.get('set-cookie'), /HttpOnly; Secure/);
  });
});
test('upstream failures are logged without URLs, tokens or error messages', async t => {
    const logs = [];
    t.mock.method(console, 'error', message => logs.push(message));
    t.mock.method(https, 'request', () => {
      const upstream = new PassThrough();
      queueMicrotask(() => upstream.destroy(Object.assign(new Error('https://private.example/kiosk/secret-token'), { code: 'ETIMEDOUT' })));
      return upstream;
    });
    await withServer(async origin => {
      const response = await fetch(origin + '/api/kiosk/secret-token');
      assert.equal(response.status, 502);
      assert.deepEqual(logs, ['API upstream failure: ETIMEDOUT']);
  });
});
