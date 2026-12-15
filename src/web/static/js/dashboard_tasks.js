(() => {
  'use strict';
  // Sprint 04: booking inbox. Every received booking and every follow-up request is a task to handle.
  const $ = id => document.getElementById(id);
  let session, selected = null, view = 'open', loading = 0, busy = false;
  const BOOKING = {confirmed: 'Đã lưu · chờ nhân viên xác nhận với khách', canceled: 'Đã hủy'};
  const CHANGE = {modify: 'Sửa đơn', cancel: 'Hủy đơn', reject_change: 'Từ chối yêu cầu đổi', reject_cancel: 'Từ chối yêu cầu hủy'};
  const KIND = {new_booking: 'Đơn mới', follow_up: 'Yêu cầu sau đặt'};
  const REQUEST = {change: 'Đổi thông tin', cancel: 'Hủy đơn', human: 'Gặp nhân viên'};
  const STATUS = {open: 'Chưa nhận', assigned: 'Đã nhận', in_progress: 'Đang xử lý', resolved: 'Đã xong'};
  const OUTCOME = {confirmed_with_customer: 'Đã xác nhận với khách', could_not_reach: 'Không liên lạc được', declined: 'Từ chối phục vụ',
    duplicate: 'Trùng đơn', change_handled: 'Đã xử lý yêu cầu đổi', cancel_completed: 'Đã hủy đơn (qua quy trình hủy)', other: 'Khác'};
  const MISSING = {pickup: 'Thiếu điểm đón', destination: 'Thiếu điểm đến', pickup_precision: 'Điểm đón chưa chính xác tới cổng/số nhà',
    destination_precision: 'Điểm đến chưa chính xác', vehicle_type: 'Thiếu loại xe', pickup_time: 'Thiếu giờ đón', contact_phone: 'Thiếu số điện thoại'};
  const time = v => new Date(v * 1000).toLocaleString('vi-VN', {timeZone: 'Asia/Ho_Chi_Minh'});
  const el = (tag, value, cls) => { const n = document.createElement(tag); if (value !== undefined) n.textContent = value; if (cls) n.className = cls; return n; };
  const status = t => { $('tasks-status').textContent = t; };
  async function api(path, body) {
    const response = await fetch(path, {method: body === undefined ? 'GET' : 'POST', signal: AbortSignal.timeout(15000),
      headers: body === undefined ? {} : {'Content-Type': 'application/json', 'X-CSRF-Token': session?.csrf || '', 'Idempotency-Key': crypto.randomUUID()},
      body: body === undefined ? undefined : JSON.stringify(body)});
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(typeof data.detail === 'string' ? data.detail : `Yêu cầu thất bại (HTTP ${response.status})`);
      error.status = response.status;
      throw error;
    }
    return data;
  }
  async function list() {
    const version = ++loading;
    const rows = await api('/api/dashboard/tasks?view=' + view);
    if (version !== loading) return;
    $('tasks-count').textContent = view === 'open' ? String(rows.length) : '';
    $('tasks-list').replaceChildren(...(rows.length ? rows.map(row => {
      const item = el('button', undefined, 'task-row' + (row.kind === 'follow_up' ? ' needs-attention' : ''));
      item.type = 'button';
      item.append(el('strong', row.kind === 'follow_up' ? `${KIND.follow_up}: ${REQUEST[row.request_kind] || ''}` : KIND.new_booking),
        el('span', `${STATUS[row.status]}${row.assignee_email ? ' · ' + row.assignee_email : ''}`),
        el('span', `${row.pickup || '—'} → ${row.destination || '—'}`), el('small', `${row.phone} · ${time(row.created_at)}`));
      item.addEventListener('click', () => open(row.task_id).catch(e => status(e.message)));
      return item;
    }) : [el('p', 'Không có công việc.')]));
  }
  function field(label, value) { const p = el('p'); p.append(el('strong', label + ': '), el('span', value ?? '—')); return p; }
  async function open(id) {
    const d = await api('/api/dashboard/tasks/' + encodeURIComponent(id));
    selected = d;
    const t = d.task, b = d.booking, box = $('task-detail');
    const mine = t.assignee_email === session.email && t.status !== 'resolved';
    const parts = [el('h3', t.kind === 'follow_up' ? `${KIND.follow_up}: ${REQUEST[t.request_kind]}` : KIND.new_booking),
      field('Trạng thái', STATUS[t.status] + (t.outcome ? ' · ' + OUTCOME[t.outcome] : '')), field('Người xử lý', t.assignee_email),
      field('Mã đơn', b.customer_reference || '—'), field('Trạng thái đơn', BOOKING[b.status] || b.status), field('Phiên bản đơn', b.booking_revision),
      field('Khách', b.customer_name), field('Liên hệ', b.phone),
      field('Điểm đón', `${d.places.pickup.text || '—'} (${d.places.pickup.evidence})`),
      field('Điểm đến', `${d.places.destination.text || '—'} (${d.places.destination.evidence})`),
      field('Loại xe', b.vehicle_type), field('Giờ đón', b.pickup_time), field('Số khách', d.passengers), field('Ghi chú cho tài xế', d.note_for_driver),
      field('Điều phối', 'Chưa tích hợp hệ thống điều phối — cần nhân viên xác nhận với khách')];
    if (t.detail) parts.push(field('Khách yêu cầu', t.detail));
    if (d.missing.length) parts.push(field('Cần kiểm tra', d.missing.map(m => MISSING[m] || m).join('; ')));
    const pendingRequests = d.related.filter(r => r.kind === 'follow_up' && r.status !== 'resolved');
    if (pendingRequests.length) parts.push(field('Yêu cầu khác đang chờ', pendingRequests.map(r => REQUEST[r.request_kind]).join('; ')));
    const actions = el('div', undefined, 'task-actions');
    const controls = [];
    // One submission at a time; a stale version (409) reloads the task instead of overwriting someone's work.
    const submit = async fn => {
      if (busy) return;
      busy = true;
      for (const c of controls) c.disabled = true;
      try { await fn(); await refresh(t.task_id); status('Đã lưu'); }
      catch (e) {
        if (e.status === 409) {
          await refresh(t.task_id).catch(() => {});        // reload first: refresh() clears the status line
          status('Đơn hoặc công việc vừa được thay đổi: ' + e.message + '. Đã tải lại dữ liệu mới.');
        }
        else status(e.message);
      } finally { busy = false; for (const c of controls) c.disabled = false; }
    };
    const button = (label, fn, target = actions) => { const x = el('button', label); x.type = 'button'; x.addEventListener('click', () => submit(fn)); controls.push(x); target.append(x); return x; };
    if (t.status !== 'resolved' && !t.assignee_email) button('Nhận xử lý', () => api(`/api/dashboard/tasks/${t.task_id}/assign`, {version: t.version}));
    if (mine) {
      if (t.status === 'assigned') button('Bắt đầu xử lý', () => api(`/api/dashboard/tasks/${t.task_id}/status`, {version: t.version, status: 'in_progress'}));
      button('Trả lại', () => api(`/api/dashboard/tasks/${t.task_id}/release`, {version: t.version}));
      const outcome = el('select'); outcome.id = 'task-outcome';
      for (const [key, label] of Object.entries(OUTCOME)) { const o = el('option', label); o.value = key; outcome.append(o); }
      actions.append(outcome);
      button('Hoàn tất', () => api(`/api/dashboard/tasks/${t.task_id}/resolve`, {version: t.version, outcome: outcome.value, note: $('task-note').value}));
    }
    const note = el('textarea'); note.id = 'task-note'; note.maxLength = 1000; note.placeholder = 'Ghi chú nội bộ';
    if (t.status !== 'resolved') button('Lưu ghi chú', () => api(`/api/dashboard/tasks/${t.task_id}/note`, {version: t.version, text: note.value}));
    const lifecycle = el('div', undefined, 'booking-lifecycle');
    if (mine && b.status === 'confirmed') {
      const input = (label, value, attrs = {}) => { const w = el('label', label + ' '); const i = el(attrs.tag || 'input'); i.value = value ?? ''; Object.assign(i, attrs.props || {}); w.append(i); lifecycle.append(w); controls.push(i); return i; };
      lifecycle.append(el('h4', 'Sửa đơn (chỉ gửi trường đã thay đổi)'));
      const pickup = input('Điểm đón', d.places.pickup.text), destination = input('Điểm đến', d.places.destination.text);
      const vehicle = input('Loại xe', b.editable.vehicle_type, {tag: 'select'});
      for (const [key, label] of [['oto_4_cho', 'Ô tô 4 chỗ'], ['oto_7_cho', 'Ô tô 7 chỗ']]) { const o = el('option', label); o.value = key; vehicle.append(o); }
      vehicle.value = b.editable.vehicle_type;
      const when = input('Giờ đón', b.editable.pickup_time_raw), seats = input('Số khách', b.editable.passengers, {props: {type: 'number', min: 1, max: 7}});
      const driverNote = input('Ghi chú cho tài xế', b.editable.general_note);
      const reason = input('Lý do', '', {props: {maxLength: 500}});
      const sure = input('Tôi đã xác nhận thay đổi với khách', '', {props: {type: 'checkbox'}});
      button('Lưu thay đổi đơn', async () => {
        const changes = {};
        if (pickup.value.trim() && pickup.value.trim() !== (d.places.pickup.text || '')) changes.pickup = pickup.value.trim();
        if (destination.value.trim() && destination.value.trim() !== (d.places.destination.text || '')) changes.destination = destination.value.trim();
        if (vehicle.value && vehicle.value !== b.editable.vehicle_type) changes.vehicle_type = vehicle.value;
        if (when.value.trim() && when.value.trim() !== (b.editable.pickup_time_raw || '')) changes.pickup_time = when.value.trim();
        if (String(seats.value) && Number(seats.value) !== b.editable.passengers) changes.passengers = Number(seats.value);
        if (driverNote.value.trim() !== (b.editable.general_note || '')) changes.general_note = driverNote.value.trim();
        if (!Object.keys(changes).length) throw new Error('Chưa có thay đổi nào');
        if (!sure.checked) throw new Error('Cần đánh dấu đã xác nhận với khách');
        return api(`/api/dashboard/tasks/${t.task_id}/modify_booking`, {version: t.version, booking_revision: b.booking_revision, changes, reason: reason.value, confirmed: true});
      }, lifecycle);
      const cancelReason = input('Lý do hủy', '', {props: {maxLength: 500}});
      button('Xác nhận hủy đơn', async () => {
        if (!cancelReason.value.trim()) throw new Error('Cần lý do hủy');
        if (!window.confirm(`Hủy đơn ${b.customer_reference}? Thao tác này không hoàn tác được.`)) throw new Error('Đã bỏ qua thao tác hủy');
        return api(`/api/dashboard/tasks/${t.task_id}/cancel_booking`, {version: t.version, booking_revision: b.booking_revision, reason: cancelReason.value, confirmed: true});
      }, lifecycle);
    }
    if (mine && t.kind === 'follow_up' && ['change', 'cancel'].includes(t.request_kind)) {
      const rejectReason = el('input'); rejectReason.maxLength = 500; rejectReason.placeholder = 'Lý do từ chối yêu cầu'; controls.push(rejectReason); lifecycle.append(rejectReason);
      button('Từ chối yêu cầu', async () => {
        if (!rejectReason.value.trim()) throw new Error('Cần lý do từ chối');
        return api(`/api/dashboard/tasks/${t.task_id}/reject_request`, {version: t.version, reason: rejectReason.value});
      }, lifecycle);
    }
    const changesLog = el('ol', undefined, 'booking-changes');
    for (const c of d.booking_changes || []) changesLog.append(el('li', `${time(c.created_at)} · ${c.actor_email} · ${CHANGE[c.action] || c.action} · ${c.reason}`));
    const history = el('ol', undefined, 'task-history');
    for (const e of d.events) history.append(el('li', `${time(e.created_at)} · ${e.actor} · ${e.action}${e.to_status ? ' → ' + (STATUS[e.to_status] || e.to_status) : ''}${e.note ? ' · ' + e.note : ''}`));
    box.replaceChildren(...parts, note, actions, lifecycle, el('h4', 'Thay đổi đơn'), changesLog, el('h4', 'Lịch sử xử lý'), history);
    box.hidden = false;
  }
  async function refresh(id) { await list(); if (id) await open(id); status(''); }
  async function start() {
    if (!$('tasks-section')) return;
    try { session = await api('/api/auth/session'); } catch { return; }      // not signed in yet
    for (const b of document.querySelectorAll('[data-task-view]'))
      b.addEventListener('click', () => { view = b.dataset.taskView; for (const x of document.querySelectorAll('[data-task-view]')) x.setAttribute('aria-pressed', String(x === b)); list().catch(e => status(e.message)); });
    $('tasks-refresh').addEventListener('click', () => refresh(selected?.task.task_id).catch(e => status(e.message)));
    await list().catch(e => status(e.message));
    setInterval(() => { if (!document.hidden) list().catch(() => {}); }, 15000);
  }
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', start) : start();
})();
