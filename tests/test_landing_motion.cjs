// Landing interactions in motion.js: menu, reveals, demo player, scroll story, tabs, console, architecture,
// and safety on the pages that share the script (customer app, dashboard).
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const source = fs.readFileSync('src/web/static/js/motion.js', 'utf8');
assert(!/fetch\(|XMLHttpRequest|WebSocket|LivekitClient|sendBeacon/.test(source), 'presentation script must not touch the network');

let focused = null;
function node(attrs = {}, extra = {}) {
  const classes = new Set(), listeners = {};
  const el = {
    attributes: {...attrs}, dataset: {}, hidden: false, tabIndex: 0, textContent: '', listeners, classes, style: {setProperty(k, v) { this[k] = v; }},
    classList: {add: k => classes.add(k), remove: k => classes.delete(k),
      toggle: (k, v) => ((v ?? !classes.has(k)) ? classes.add(k) : classes.delete(k)), contains: k => classes.has(k)},
    getAttribute(k) { return this.attributes[k] ?? null; }, setAttribute(k, v) { this.attributes[k] = String(v); },
    removeAttribute(k) { delete this.attributes[k]; }, addEventListener(k, fn) { listeners[k] = fn; },
    focus() { focused = this; }, querySelector: () => null, querySelectorAll: () => [], closest: () => null,
  };
  return Object.assign(el, extra);
}
const withData = (data, extra = {}) => Object.assign(node(), {dataset: data}, extra);

function page({landing = true, reduced = false} = {}) {
  const html = node(), docListeners = {}, observers = [], timers = [];
  const nav = node(), toggle = node({'aria-controls': 'site-nav', 'aria-expanded': 'false'});
  const panels = {};
  const tablist = (prefix, n) => [...Array(n)].map((_, i) => {
    panels[`${prefix}-${i + 1}`] = Object.assign(node(), {hidden: i !== 0});
    return node({role: 'tab', 'aria-controls': `${prefix}-${i + 1}`, 'aria-selected': String(i === 0)});
  });
  const perspTabs = tablist('persp', 3), sceneTabs = tablist('scene', 5);
  const persp = node({}, {querySelectorAll: s => (s === '[role="tab"]' ? perspTabs : [])});
  const explorer = node({}, {querySelectorAll: s => (s === '[role="tab"]' ? sceneTabs : [])});
  const demoItems = [1, 2, 3, 4, 5, 6].map(n => withData({step: String(n)}));
  const status = node(), demoToggle = node({'aria-pressed': 'false'}), replay = node(), progress = node();
  const demo = node({}, {querySelectorAll: s => (s === '[data-step]' ? demoItems : []),
    querySelector: s => ({'[data-demo-status]': status, '[data-demo-toggle]': demoToggle, '[data-demo-replay]': replay, '.demo-progress i': progress})[s] ?? null});
  const storySteps = [1, 2, 3, 4, 5, 6, 7, 8].map(n => withData({storyStep: String(n)}));
  const count = node(), bar = node();
  const visual = withData({active: '1'}, {querySelector: s => ({'[data-story-count]': count, '[data-story-bar]': bar})[s] ?? null});
  const story = node({}, {querySelector: s => (s === '[data-story-visual]' ? visual : null), querySelectorAll: s => (s === '[data-story-step]' ? storySteps : [])});
  const tasks = ['t1', 't2', 't3'].map(id => withData({task: id}, {attributes: {'aria-pressed': String(id === 't2')}}));
  const details = ['t1', 't2', 't3'].map(id => withData({detail: id}, {hidden: id !== 't2'}));
  const consoleShell = node({}, {querySelectorAll: s => (s === '[data-task]' ? tasks : s === '[data-detail]' ? details : [])});
  const mainIds = ['khach', 'livekit', 'azure', 'fastapi', 'langgraph', 'sqlite', 'dashboard'];
  const mainNodes = mainIds.map(id => withData({node: id}, {attributes: {'aria-pressed': String(id === 'langgraph')}}));
  const auxNodes = ['maps', 'rag', 'auth', 'ci'].map(id => withData({node: id}, {attributes: {'aria-pressed': 'false'}}));
  const infos = [...mainIds, 'maps', 'rag', 'auth', 'ci'].map(id => withData({info: id}, {hidden: id !== 'langgraph'}));
  const pathItems = mainIds.map(() => node());
  const arch = node({}, {querySelectorAll: s => ({'[data-node]': [...mainNodes, ...auxNodes], '[data-info]': infos,
    '.arch-path [data-node]': mainNodes, '.arch-path li': pathItems})[s] ?? []});
  const reveals = [1, 2].map(i => withData({reveal: 'r' + i}));
  const counters = [withData({count: '6.18', decimals: '2'}, {textContent: '6,18'})];
  const progressBar = node();

  const one = {'.menu-toggle': toggle, '.read-progress i': progressBar, '[data-demo]': demo, '[data-story]': story,
    '[data-console]': consoleShell, '[data-arch]': arch};
  const many = {'[data-reveal]': reveals, '[data-count]': counters, '[data-persp], [data-explorer]': [persp, explorer]};
  const document = {
    hidden: false, documentElement: Object.assign(html, {scrollHeight: 2000}),
    addEventListener: (k, fn) => { (docListeners[k] = docListeners[k] || []).push(fn); },
    querySelector: s => (landing ? one[s] ?? null : null),
    querySelectorAll: s => (landing ? many[s] ?? [] : []),
    getElementById: id => (id === 'site-nav' ? nav : panels[id]),
  };
  class IntersectionObserver {
    constructor(fn, opts) { this.fn = fn; this.opts = opts; this.els = []; observers.push(this); }
    observe(el) { this.els.push(el); } unobserve() {}
  }
  const window = {IntersectionObserver, innerHeight: 1000, scrollY: 0, matchMedia: () => ({matches: reduced}), addEventListener() {}};
  const context = {document, window, IntersectionObserver, performance: {now: () => 0}, requestAnimationFrame: () => 0,
    setTimeout: (fn, ms) => { timers.push({fn, ms}); return timers.length; }, clearTimeout: id => { if (timers[id - 1]) timers[id - 1].fn = null; }};
  vm.runInNewContext(source, context);
  const tick = () => { const t = timers.filter(x => x.fn).pop(); assert(t, 'a timer is pending'); const fn = t.fn; t.fn = null; fn(); };
  const pending = () => timers.filter(x => x.fn).length;
  const observerOf = el => observers.find(o => o.els.includes(el));
  return {html, docListeners, document, nav, toggle, perspTabs, sceneTabs, panels, demo, demoItems, status, demoToggle, replay,
    story, storySteps, visual, count, tasks, details, mainNodes, auxNodes, infos, pathItems, reveals, counters, observers, observerOf, tick, pending};
}

// 1. Pages without landing markup (customer app, dashboard): only the page-hidden toggle runs.
const other = page({landing: false});
other.document.hidden = true; other.docListeners.visibilitychange.forEach(fn => fn());
assert.equal(other.html.classes.has('page-hidden'), true);
for (const cls of ['js-motion', 'js-nav', 'js-story']) assert.equal(other.html.classes.has(cls), false, cls);
assert.equal(other.observers.length, 0);

const p = page();

// 2. Mobile menu: toggle, close on link and Escape.
assert(p.html.classes.has('js-nav'));
p.toggle.listeners.click(); assert.equal(p.toggle.attributes['aria-expanded'], 'true'); assert(p.nav.classes.has('is-open'));
p.nav.listeners.click({target: {closest: () => ({})}}); assert.equal(p.toggle.attributes['aria-expanded'], 'false');
p.toggle.listeners.click(); p.docListeners.keydown.forEach(fn => fn({key: 'Escape'}));
assert.equal(p.nav.classes.has('is-open'), false); assert.equal(focused, p.toggle);

// 3. Tabs: both groups work independently with click and keys (arrows wrap, Up/Down, Home, End).
const sel = tabs => tabs.findIndex(t => t.attributes['aria-selected'] === 'true');
const key = (tabs, i, k) => { let prevented = false; tabs[i].listeners.keydown({key: k, preventDefault: () => { prevented = true; }}); return prevented; };
p.sceneTabs[2].listeners.click();
assert.equal(sel(p.sceneTabs), 2); assert.equal(p.panels['scene-3'].hidden, false); assert.equal(p.panels['scene-1'].hidden, true);
assert.equal(sel(p.perspTabs), 0);
assert(key(p.sceneTabs, 2, 'ArrowDown')); assert.equal(sel(p.sceneTabs), 3); assert.equal(focused, p.sceneTabs[3]);
key(p.sceneTabs, 4, 'ArrowRight'); assert.equal(sel(p.sceneTabs), 0);
key(p.sceneTabs, 0, 'ArrowUp'); assert.equal(sel(p.sceneTabs), 4);
key(p.sceneTabs, 4, 'Home'); assert.equal(sel(p.sceneTabs), 0);
key(p.perspTabs, 0, 'End'); assert.equal(sel(p.perspTabs), 2); assert.equal(p.panels['persp-3'].hidden, false);
assert.equal(key(p.perspTabs, 2, 'a'), false);
assert.equal(Object.keys(p.panels).filter(k => k.startsWith('scene') && !p.panels[k].hidden).length, 1);

// 4. Demo player: starts empty, plays only while visible, pause/resume/replay, ends on the saved state.
const pendingSteps = () => p.demoItems.filter(el => el.classes.has('is-pending')).length;
assert.equal(pendingSteps(), 6); assert.equal(p.pending(), 0);
p.observerOf(p.demo).fn([{isIntersecting: true}]);
p.tick(); assert.equal(pendingSteps(), 5);
p.demoToggle.listeners.click(); assert.equal(p.demoToggle.attributes['aria-pressed'], 'true'); assert.equal(p.pending(), 0);
p.demoToggle.listeners.click(); assert.equal(p.demoToggle.textContent, 'Tạm dừng');
for (let i = 0; i < 5; i++) p.tick();
assert.equal(pendingSteps(), 0); assert.equal(p.status.textContent, 'Đã lưu yêu cầu'); assert.equal(p.pending(), 0);
p.replay.listeners.click(); assert.equal(pendingSteps(), 6); assert.equal(p.pending(), 1);
p.observerOf(p.demo).fn([{isIntersecting: false}]); assert.equal(p.pending(), 0);

// 5. Scroll story: the intersecting step drives the sticky visual, counter and bar.
assert(p.html.classes.has('js-story'));
assert.equal(p.observerOf(p.storySteps[0]).opts.rootMargin, '-45% 0px -45% 0px');
p.observerOf(p.storySteps[0]).fn([{target: p.storySteps[4], isIntersecting: true}]);
assert.equal(p.visual.dataset.active, '5'); assert.equal(p.count.textContent, '05 / 08');
assert(p.storySteps[4].classes.has('is-active')); assert(!p.storySteps[0].classes.has('is-active'));

// 6. Console: one task and one detail at a time.
p.tasks[0].listeners.click();
assert.deepEqual(p.tasks.map(t => t.attributes['aria-pressed']), ['true', 'false', 'false']);
assert.deepEqual(p.details.map(d => d.hidden), [false, true, true]);

// 7. Architecture: one info panel; main path lit up to the component (aux joins its host).
const lit = () => p.pathItems.filter(li => li.classes.has('on-path')).length;
assert.equal(lit(), 5);
p.mainNodes[6].listeners.click(); assert.equal(lit(), 7);
p.auxNodes[2].listeners.click(); assert.equal(lit(), 4);
assert.equal(p.infos.filter(i => !i.hidden).length, 1); assert.equal(p.auxNodes[2].attributes['aria-pressed'], 'true');
p.auxNodes[3].listeners.click(); assert.equal(lit(), 0);

// 8. Reveals and count-up with motion; under reduced motion the page is static and complete.
assert(p.html.classes.has('js-motion'));
p.observerOf(p.reveals[0]).fn([{target: p.reveals[0], isIntersecting: true}, {target: p.reveals[1], isIntersecting: false}]);
assert(p.reveals[0].classes.has('is-revealed')); assert(!p.reveals[1].classes.has('is-revealed'));
assert(p.observerOf(p.counters[0]));
const calm = page({reduced: true});
assert.equal(calm.html.classes.has('js-motion'), false);
assert.equal(calm.observerOf(calm.counters[0]), undefined); assert.equal(calm.counters[0].textContent, '6,18');
assert.equal(calm.demoItems.filter(el => el.classes.has('is-pending')).length, 0); assert.equal(calm.pending(), 0);

console.log('landing motion: other pages untouched, menu, tabs, demo player, scroll story, console, architecture, reveals/count-up, reduced motion');
