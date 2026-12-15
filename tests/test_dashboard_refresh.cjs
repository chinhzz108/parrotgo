const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
class Element {
  constructor() { this.children = []; this.dataset = {}; this.value = ''; this.textContent = ''; this.classList = {toggle() {}, remove() {}}; }
  append(...nodes) { for (const n of nodes) { n.remove(); n.parent = this; this.children.push(n); } }
  replaceChildren(...nodes) { for (const n of [...this.children]) n.remove(); this.append(...nodes); }
  insertBefore(n, ref) { n.remove(); n.parent = this; const i = this.children.indexOf(ref); this.children.splice(i < 0 ? this.children.length : i, 0, n); }
  remove() { if (this.parent) { this.parent.children.splice(this.parent.children.indexOf(this), 1); this.parent = null; } }
  setAttribute() {}
  addEventListener() {}
}
const elements = new Map();
const get = id => { if (!elements.has(id)) elements.set(id, new Element()); return elements.get(id); };
get('booking-form').elements = [];
let pending = [], timers = [], requests = 0, inflight = 0, peak = 0;
const context = {
  document: {getElementById:get, createElement:() => new Element(), querySelectorAll:() => []},
  sessionStorage: {}, crypto: {randomUUID:() => 'fixture'}, structuredClone, URLSearchParams,
  setInterval() {}, setTimeout(fn) {timers.push(fn); return timers.length;}, clearTimeout() {},
  fetch: path => { requests++; peak = Math.max(peak, ++inflight); return new Promise(resolve => pending.push({path, resolve: rows => { inflight--; resolve({ok:true, json:async () => rows}); }})); },
};
let source = fs.readFileSync('src/web/static/js/dashboard.js', 'utf8');
source = source.slice(0, source.indexOf('  setInterval(paintStatus')) + `
  globalThis.test = {list, renderList, reconcile, scheduleRefresh, setTab(value) {tab=value;}};
})();`;
vm.runInNewContext(source, context);
const row = {call_id:'first', customer_phone:'test', lifecycle:'ended', created_at:1};
const nextTick = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  context.test.renderList([row]);
  const button = get('call-list').children[0], child = button.children[0];
  context.test.renderList([row]);
  assert.equal(get('call-list').children[0], button);
  assert.equal(button.children[0], child, 'unchanged row keeps its DOM and focus');
  const a = context.test.list();
  context.test.setTab('history');
  const b = context.test.list();
  assert.equal(requests, 1, 'only one list fetch in flight');
  pending.shift().resolve([{...row, call_id:'stale'}]);
  await nextTick();
  assert.equal(get('call-list').children[0], button, 'stale response does not replace view');
  assert.match(pending[0].path, /tab=history/);
  pending.shift().resolve([{...row, call_id:'history'}]);
  await Promise.all([a,b]);
  assert.equal(get('call-list').children[0].dataset.callId, 'history');
  assert.equal(peak, 1);
  for (let i=0;i<100;i++) context.test.scheduleRefresh(true,false);
  assert.equal(timers.length,1,'event burst schedules one refresh');
  const refresh = timers.shift()();
  assert.equal(requests,3);
  pending.shift().resolve([{...row,call_id:'history'}]);
  await refresh;
  assert.equal(get('call-list').children[0].dataset.callId,'history');
  console.log('8 passed: stable DOM, stable row children, serialized fetch, stale response guard, latest history view, event coalescing, single refresh, stable final view');
})().catch(e => { console.error(e); process.exitCode=1; });
