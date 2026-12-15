// Product readiness P2: operator edit / cancel / reject controls in the task detail view.
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync('src/web/static/js/dashboard_tasks.js', 'utf8');
const tick = async () => { for (let i = 0; i < 12; i++) await new Promise(resolve => setImmediate(resolve)); };
class Element {
  constructor(tag) { this.tag = tag; this.hidden = false; this.disabled = false; this.checked = false; this.value = ''; this.children = []; this.textContent = ''; this.listeners = {}; this.dataset = {}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, fn) { this.listeners[name] = fn; }
  setAttribute() {}
  set innerHTML(_) { throw new Error('innerHTML must not be used'); }
}
const flat = node => [node, ...(node.children || []).flatMap(flat)];
const find = (root, text) => flat(root).find(n => n.textContent === text);
const inputOf = (root, label) => find(root, label + ' ').children[0];

function harness({task, respond}) {
  const nodes = new Map(), get = id => { if (!nodes.has(id)) nodes.set(id, new Element('div')); return nodes.get(id); };
  const calls = [];
  let confirmAnswer = true;
  const booking = {booking_id: 'internal-uuid', customer_reference: 'PG-0123456789AB', status: 'confirmed', booking_revision: 3,
    customer_name: 'Khách', phone: '0900000000', vehicle_type: 'oto_4_cho', pickup_time: 'now',
    editable: {vehicle_type: 'oto_4_cho', pickup_time_raw: 'đi ngay', passengers: 2, general_note: null}};
  const detail = {task: {task_id: 't1', kind: 'follow_up', request_kind: 'change', status: 'in_progress', assignee_email: 'a@example.test',
      version: 7, detail: 'Đổi điểm đến', ...task}, booking,
    places: {pickup: {text: '15 Lê Văn Lương', evidence: 'EXACT_ADDRESS'}, destination: {text: 'Ga Hà Nội', evidence: 'POI_LEVEL'}},
    missing: [], passengers: 2, note_for_driver: null, events: [], booking_changes: [],
    related: [{task_id: 't0', kind: 'follow_up', request_kind: 'human', status: 'open'}]};
  const context = {
    document: {getElementById: get, createElement: tag => new Element(tag), querySelectorAll: () => [], readyState: 'complete', hidden: false},
    window: {confirm: () => confirmAnswer}, AbortSignal, crypto: {randomUUID: () => 'key'}, setInterval() {}, encodeURIComponent,
    fetch: async (path, options) => {
      calls.push({path, body: options?.body ? JSON.parse(options.body) : undefined});
      if (path === '/api/auth/session') return {ok: true, json: async () => ({csrf: 'c', email: 'a@example.test'})};
      if (path.startsWith('/api/dashboard/tasks?')) return {ok: true, json: async () => [{task_id: 't1', kind: 'follow_up', request_kind: 'change', status: 'in_progress', version: 7, created_at: 1}]};
      if (path === '/api/dashboard/tasks/t1') return {ok: true, json: async () => detail};
      return respond ? respond(path) : {ok: true, json: async () => ({version: 8})};
    },
  };
  get('tasks-section');
  vm.runInNewContext(source, context);
  return {get, calls, setConfirm: v => { confirmAnswer = v; }};
}
async function opened(h) {
  await tick();
  h.get('tasks-list').children[0].listeners.click();
  await tick();
  return h.get('task-detail');
}
const posts = (h, action) => h.calls.filter(c => c.path === '/api/dashboard/tasks/t1/' + action);

(async () => {
  // Edit: only changed fields, explicit confirmation, current booking revision; a double click submits once.
  let release;
  const slow = harness({task: {}, respond: () => new Promise(resolve => { release = () => resolve({ok: true, json: async () => ({version: 8})}); })});
  let box = await opened(slow);
  assert.match(flat(box).map(n => n.textContent).join('|'), /PG-0123456789AB/);
  assert.equal(flat(box).some(n => n.textContent === 'internal-uuid'), false);
  assert.match(flat(box).map(n => n.textContent).join('|'), /Yêu cầu khác đang chờ/);
  inputOf(box, 'Điểm đến').value = '12 Cầu Giấy, Hà Nội';
  inputOf(box, 'Lý do').value = 'Khách đổi điểm đến';
  const save = find(box, 'Lưu thay đổi đơn');
  save.listeners.click(); await tick();
  assert.equal(posts(slow, 'modify_booking').length, 0, 'not sent without the confirmation checkbox');
  assert.match(slow.get('tasks-status').textContent, /xác nhận với khách/);
  inputOf(box, 'Tôi đã xác nhận thay đổi với khách').checked = true;
  save.listeners.click(); save.listeners.click(); await tick();
  assert.equal(posts(slow, 'modify_booking').length, 1, 'double click submits once');
  assert.equal(save.disabled, true, 'controls are disabled while saving');
  assert.deepEqual(posts(slow, 'modify_booking')[0].body,
    {version: 7, booking_revision: 3, changes: {destination: '12 Cầu Giấy, Hà Nội'}, reason: 'Khách đổi điểm đến', confirmed: true});
  release(); await tick();
  assert.equal(slow.get('tasks-status').textContent, 'Đã lưu');

  // Stale version: the conflict is shown and fresh data is loaded.
  const stale = harness({task: {}, respond: () => ({ok: false, status: 409, json: async () => ({detail: 'Đơn đã được người khác thay đổi; tải lại'})})});
  box = await opened(stale);
  inputOf(box, 'Loại xe').value = 'oto_7_cho';
  inputOf(box, 'Tôi đã xác nhận thay đổi với khách').checked = true;
  const reloadsBefore = stale.calls.filter(c => c.path === '/api/dashboard/tasks/t1').length;
  find(box, 'Lưu thay đổi đơn').listeners.click(); await tick();
  assert.match(stale.get('tasks-status').textContent, /vừa được thay đổi.*người khác/);
  assert.ok(stale.calls.filter(c => c.path === '/api/dashboard/tasks/t1').length > reloadsBefore, 'conflict reloads the task');

  // Cancel needs a reason and an explicit confirmation dialog.
  const cancel = harness({task: {request_kind: 'cancel'}});
  box = await opened(cancel);
  find(box, 'Xác nhận hủy đơn').listeners.click(); await tick();
  assert.equal(posts(cancel, 'cancel_booking').length, 0);
  inputOf(box, 'Lý do hủy').value = 'Khách xác nhận hủy';
  cancel.setConfirm(false);
  find(box, 'Xác nhận hủy đơn').listeners.click(); await tick();
  assert.equal(posts(cancel, 'cancel_booking').length, 0, 'declining the dialog sends nothing');
  cancel.setConfirm(true);
  find(box, 'Xác nhận hủy đơn').listeners.click(); await tick();
  assert.deepEqual(posts(cancel, 'cancel_booking')[0].body, {version: 7, booking_revision: 3, reason: 'Khách xác nhận hủy', confirmed: true});

  // Reject needs a reason; it is offered only for change/cancel requests owned by this operator.
  box = await opened(cancel);
  const reject = find(box, 'Từ chối yêu cầu');
  reject.listeners.click(); await tick();
  assert.equal(posts(cancel, 'reject_request').length, 0);
  flat(box).find(n => n.placeholder === 'Lý do từ chối yêu cầu').value = 'Khách muốn giữ đơn';
  reject.listeners.click(); await tick();
  assert.deepEqual(posts(cancel, 'reject_request')[0].body, {version: 7, reason: 'Khách muốn giữ đơn'});

  const other = harness({task: {assignee_email: 'b@example.test'}});
  box = await opened(other);
  assert.equal(find(box, 'Lưu thay đổi đơn'), undefined, 'no edit controls on someone else’s task');
  const canceled = harness({task: {kind: 'new_booking', request_kind: null}});
  box = await opened(canceled);
  assert.equal(find(box, 'Từ chối yêu cầu'), undefined, 'new-booking tasks cannot be rejected');
  console.log('dashboard booking lifecycle ok');
})().catch(error => { console.error(error); process.exit(1); });
