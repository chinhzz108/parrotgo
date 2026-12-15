const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync('src/web/static/js/dashboard_tasks.js', 'utf8');
const tick = async () => { for (let i = 0; i < 8; i++) await new Promise(resolve => setImmediate(resolve)); };
class Element {
  constructor(tag) { this.tag = tag; this.hidden = false; this.value = ''; this.children = []; this.textContent = ''; this.listeners = {}; this.dataset = {}; this.attrs = {}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, fn) { this.listeners[name] = fn; }
  setAttribute(k, v) { this.attrs[k] = v; }
  set innerHTML(_) { throw new Error('innerHTML must not be used'); }
}
const flat = node => [node, ...(node.children || []).flatMap(flat)];
const texts = node => flat(node).map(n => n.textContent).join(' | ');
function harness(task) {
  const nodes = new Map(), get = id => { if (!nodes.has(id)) nodes.set(id, new Element('div')); return nodes.get(id); };
  const calls = [];
  const row = {task_id: 't1', kind: 'follow_up', request_kind: 'cancel', status: task.status, assignee_email: task.assignee_email,
    version: task.version, pickup: '15 Lê Văn Lương', destination: 'Ga Hà Nội', phone: '090*****21', created_at: 1800000000};
  const detail = {task: {task_id: 't1', kind: 'follow_up', request_kind: 'cancel', detail: '<img src=x onerror=alert(1)>', ...task},
    booking: {booking_id: 'b1', customer_name: 'Khách', phone: '0900000321', vehicle_type: 'oto_4_cho', pickup_time: 'now'},
    places: {pickup: {text: '15 Lê Văn Lương', evidence: 'EXACT_ADDRESS'}, destination: {text: 'Ga Hà Nội', evidence: 'POI_LEVEL'}},
    missing: ['pickup_precision'], passengers: null, note_for_driver: null, events: [{created_at: 1800000000, actor: 'customer', action: 'created', to_status: 'open', note: ''}], related: []};
  const context = {
    document: {getElementById: get, createElement: tag => new Element(tag), querySelectorAll: () => [], readyState: 'complete', hidden: false},
    AbortSignal, crypto: {randomUUID: () => 'key'}, setInterval() {}, encodeURIComponent,
    fetch: async (path, options) => {
      calls.push({path, options});
      let data = {};
      if (path === '/api/auth/session') data = {csrf: 'csrf-fixture', email: 'a@example.test'};
      else if (path.startsWith('/api/dashboard/tasks?')) data = [row];
      else if (path === '/api/dashboard/tasks/t1') data = detail;
      else data = {version: task.version + 1};
      return {ok: true, json: async () => data};
    },
  };
  get('tasks-section');
  vm.runInNewContext(source, context);
  return {get, calls};
}
(async () => {
  const open = harness({status: 'open', assignee_email: null, version: 3});
  await tick();
  const list = open.get('tasks-list');
  assert.match(texts(list), /Yêu cầu sau đặt: Hủy đơn/);
  assert.match(texts(list), /090\*\*\*\*\*21/);
  list.children[0].listeners.click();
  await tick();
  const box = open.get('task-detail');
  assert.equal(box.hidden, false);
  assert.match(texts(box), /0900000321/);
  assert.match(texts(box), /Chưa tích hợp hệ thống điều phối/);
  assert.match(texts(box), /<img src=x onerror=alert\(1\)>/);       // shown as text, never parsed as HTML
  const assign = flat(box).find(n => n.textContent === 'Nhận xử lý');
  assert.ok(assign && !flat(box).some(n => n.textContent === 'Hoàn tất'));
  assign.listeners.click();
  await tick();
  const post = open.calls.find(c => c.path === '/api/dashboard/tasks/t1/assign');
  assert.equal(post.options.headers['X-CSRF-Token'], 'csrf-fixture');
  assert.deepEqual(JSON.parse(post.options.body), {version: 3});

  const mine = harness({status: 'in_progress', assignee_email: 'a@example.test', version: 5});
  await tick();
  mine.get('tasks-list').children[0].listeners.click();
  await tick();
  const resolve = flat(mine.get('task-detail')).find(n => n.textContent === 'Hoàn tất');
  assert.ok(resolve);
  resolve.listeners.click();
  await tick();
  const resolved = mine.calls.find(c => c.path === '/api/dashboard/tasks/t1/resolve');
  assert.equal(JSON.parse(resolved.options.body).version, 5);
  console.log('dashboard tasks ok');
})().catch(error => { console.error(error); process.exit(1); });
