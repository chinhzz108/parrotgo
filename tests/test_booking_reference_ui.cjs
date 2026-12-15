// Product readiness P1: the page copies and shows only the PG reference, and restores the summary after reload.
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const tick = async () => { for (let i = 0; i < 10; i++) await new Promise(resolve => setImmediate(resolve)); };

function appHarness() {
  const nodes = new Map(), listeners = {}, windowListeners = {}, copied = [];
  const element = id => {
    if (!nodes.has(id)) nodes.set(id, {id, hidden: true, textContent: '', value: '', style: {}, dataset: {}, listeners: {},
      classList: {toggle() {}, remove() {}, add() {}, contains() { return false; }}, remove() {}, setAttribute() {},
      addEventListener(name, fn) { this.listeners[name] = fn; }, pause() {}, load() {}, removeAttribute() {}, appendChild() {}, append() {}});
    return nodes.get(id);
  };
  const context = {
    document: {getElementById: element, querySelectorAll: () => [], querySelector: () => null, createElement: () => element('x' + Math.random()),
      addEventListener(name, fn) { listeners[name] = fn; }, body: element('body')},
    window: {addEventListener(name, fn) { windowListeners[name] = fn; }, dispatchEvent() {}, SpeechRecognition: undefined},
    navigator: {clipboard: {writeText: async text => { copied.push(text); }}, mediaDevices: {}},
    location: {search: ''}, URLSearchParams, CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init?.detail; } },
    setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {}, console,
    fetch: async () => ({ok: false, json: async () => ({})}),
  };
  const source = fs.readFileSync('src/web/static/js/app.js', 'utf8').replace(/\}\)\(\);\s*$/, 'globalThis.test = {state, els, saveBookingResult};})();');
  vm.runInNewContext(source, context);
  return {context, element, listeners, windowListeners, copied};
}

(async () => {
  const h = appHarness();
  await h.listeners.DOMContentLoaded().catch(() => {});      // startup may stop at missing browser APIs; listeners are set first
  const {state, saveBookingResult} = h.context.test;
  assert.ok(saveBookingResult({booking_status: 'booked', booking_id: 'internal-uuid', booking_reference: 'PG-0123456789AB', text: 'Đã lưu'}));
  await h.element('booking-result-copy').listeners.click();
  assert.deepEqual(h.copied, ['PG-0123456789AB']);         // never the internal UUID
  assert.equal(JSON.stringify(state.bookingResult).includes('internal-uuid'), false);

  const reload = appHarness();
  await reload.listeners.DOMContentLoaded().catch(() => {});
  reload.windowListeners['parrotgo:booking-summary']({detail: {booking_reference: 'PG-AAAAAAAAAAAA', text: 'Yêu cầu đã được lưu và đang chờ nhân viên xác nhận.'}});
  assert.equal(reload.element('booking-result').hidden, false);
  assert.equal(reload.element('booking-result-id').textContent, 'PG-AAAAAAAAAAAA');
  reload.windowListeners['parrotgo:booking-summary']({detail: {booking_reference: '3f2c-not-a-pg-code', text: 'x'}});
  assert.equal(reload.element('booking-result-id').textContent, 'PG-AAAAAAAAAAAA');   // malformed codes are ignored

  // dashboard_customer.js asks for the summary only when restoring after a reload.
  class Element {
    constructor() { this.children = []; this.style = {}; this.dataset = {}; this.textContent = ''; }
    get nextElementSibling() { return this.parentNode?.children[this.parentNode.children.indexOf(this) + 1]; }
    remove() { if (this.parentNode) this.parentNode.children.splice(this.parentNode.children.indexOf(this), 1); }
    append(...nodes) { for (const n of nodes) { n.remove(); n.parentNode = this; this.children.push(n); } }
    insertBefore(node, anchor) { node.remove(); node.parentNode = this; this.children.splice(this.children.indexOf(anchor), 0, node); }
    replaceChildren(...nodes) { this.children = []; this.append(...nodes); }
  }
  const panel = new Element(), setup = new Element(), active = new Element(), footer = new Element(), actions = new Element(), anchor = new Element();
  setup.append(footer); active.append(actions, anchor, panel); active.style.display = 'none'; active.querySelector = () => actions;
  const elements = {'dashboard-customer': panel, 'screen-active-call': active, 'setup-support-anchor': footer, 'active-support-anchor': anchor};
  const calls = [], dispatched = [];
  const ctx = {
    document: {getElementById: id => elements[id], createElement: () => new Element()},
    window: {addEventListener() {}, dispatchEvent: event => dispatched.push(event)},
    MutationObserver: class { observe() {} }, localStorage: {pgCustomerAccess: 'token'}, setInterval() {},
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init?.detail; } },
    EventSource: class { addEventListener() {} close() {} }, crypto: {randomUUID: () => 'id'},
    fetch: async path => {
      calls.push(path);
      if (path === '/api/customer/booking') return {ok: true, json: async () => ({booking_status: 'booked', booking_reference: 'PG-BBBBBBBBBBBB', text: 't'})};
      if (path === '/api/customer/status') return {ok: true, json: async () => ({call_id: 'c', lifecycle: 'ended', request: null})};
      return {ok: true, json: async () => ({})};
    },
  };
  vm.runInNewContext(fs.readFileSync('src/web/static/js/dashboard_customer.js', 'utf8'), ctx);
  await tick();
  assert.equal(calls.filter(p => p === '/api/customer/booking').length, 1);
  const summary = dispatched.find(e => e.type === 'parrotgo:booking-summary');
  assert.equal(summary.detail.booking_reference, 'PG-BBBBBBBBBBBB');
  console.log('booking reference ui ok');
})().catch(error => { console.error(error); process.exit(1); });
