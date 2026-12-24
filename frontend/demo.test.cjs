'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

// Exercise component actions without a browser; the production build checks templates.
function component(name, api, confirm = () => true) {
  const cache = new Map();
  const context = vm.createContext({ confirm, Error });
  function load(name) {
    if (cache.has(name)) return cache.get(name);
    if (!name.startsWith('.')) {
      return { Component: () => value => value, Injectable: () => value => value, inject: token => token === 'Api' ? api : { snapshot: { queryParamMap: { get: () => null } } } };
    }
    const filename = path.join(__dirname, 'src', 'app', `${name.slice(2)}.ts`);
    const code = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, experimentalDecorators: true }
    }).outputText;
    const exports = {};
    vm.runInContext(`(function(require, exports) { ${code}\n })`, context)(load, exports);
    if (name === './api') exports.Api = 'Api';
    cache.set(name, exports);
    return exports;
  }
  const exports = load(`./${name}`);
  return new exports[name === 'dashboard' ? 'DashboardComponent' : 'ReportsComponent']();
}

const status = { dataset_id: 'ca-demo', start: '2025-01-01', end: '2025-12-31', sites: 10, visitors: 120, visits: 500, available_sites: 10, available_visitors: 120, available_visits: 500 };
async function settled(page) {
  for (let attempt = 0; page.busy && attempt < 20; attempt++) await new Promise(resolve => setImmediate(resolve));
  assert.equal(page.busy, false);
}

test('manager dashboard never requests demo status or actions', async () => {
  const calls = [];
  const page = component('dashboard', { user: () => ({ role: 'manager' }), request: async url => { calls.push(url); return []; } });
  await page.load();
  page.loadDemo(); page.clearDemo();
  await settled(page);
  assert.deepEqual(calls, ['/sites']);
  assert.equal(page.demoStatus, null);
});

test('admin loads demo data and refreshes site list and status', async () => {
  let loaded = false;
  const calls = [];
  const sites = [{ id: 1, name: '[DEMO CA] Food assistance', demo_dataset: 'ca-demo' }];
  const page = component('dashboard', {
    user: () => ({ role: 'admin' }),
    request: async (url, method) => {
      calls.push([url, method]);
      if (url === '/demo/load') { loaded = true; return { ...status, message: 'Demo loaded.' }; }
      if (url === '/demo') return loaded ? status : { ...status, sites: 0, visitors: 0, visits: 0 };
      return url === '/sites' && loaded ? sites : [];
    }
  });
  await page.load();
  page.loadDemo(); await settled(page);
  assert.equal(page.sites, sites);
  assert.equal(page.demoStatus, status);
  assert.equal(page.notice, 'Demo loaded.');
  assert.ok(calls.some(([url, method]) => url === '/demo/load' && method === 'POST'));
  assert.equal(page.isDemoSite(sites[0]), true);
});

test('clear cancellation sends no request; confirmation removes demo and refreshes', async () => {
  let approved = false;
  let warning = '';
  const calls = [];
  const page = component('dashboard', {
    user: () => ({ role: 'admin' }),
    request: async (url, method, body) => {
      calls.push({ url, method, body });
      if (url === '/demo/clear') return { message: 'Demo cleared.', sites_removed: 10 };
      return url === '/demo' ? { ...status, sites: 0, visitors: 0, visits: 0 } : [];
    }
  }, message => { warning = message; return approved; });
  page.clearDemo(); await settled(page);
  assert.equal(calls.length, 0);
  approved = true; page.clearDemo(); await settled(page);
  assert.match(warning, /ONLY tagged demo sites/);
  assert.match(warning, /visitors, sessions, and visits/);
  assert.match(warning, /Staff and untagged real data will be retained/);
  assert.equal(calls[0].url, '/demo/clear');
  assert.equal(calls[0].method, 'POST');
  assert.equal(calls[0].body.confirmation, 'CLEAR DEMO DATA');
  assert.equal(page.demoStatus.sites, 0);
  assert.match(page.notice, /10 sites removed/);
});

test('server demo errors use PageState without pretending data loaded', async () => {
  const page = component('dashboard', { user: () => ({ role: 'admin' }), request: async () => { throw new Error('Demo unavailable.'); } });
  page.loadDemo(); await settled(page);
  assert.equal(page.error, 'Demo unavailable.');
  assert.equal(page.notice, '');
  assert.equal(page.demoStatus, null);
});

test('reports identify demo prefixes and renamed tagged sites, but not real-only results', () => {
  const page = component('reports', { user: () => ({ role: 'manager' }) });
  page.report = { sites: [{ site_id: 1, site_name: '[DEMO CA] Food assistance' }], visits: [] };
  assert.equal(page.hasDemoData, true);
  page.sites = [{ id: 1, name: 'Renamed site', demo_dataset: 'ca-demo' }];
  page.report.sites[0].site_name = 'Renamed site';
  assert.equal(page.hasDemoData, true);
  page.report = { sites: [], visits: [{ site_name: 'Renamed site' }] };
  assert.equal(page.hasDemoData, true);
  page.report = { sites: [{ site_id: 2, site_name: 'Real site' }], visits: [{ site_name: 'Real site' }] };
  assert.equal(page.hasDemoData, false);
  page.report = null;
  assert.equal(page.hasDemoData, false);
});
