(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  let callId = null, cursor = 0, sending = false;
  let pending = null;
  async function accountApi(path, body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
    const response = await fetch('/api/customer-auth/' + path, {
      signal: controller.signal,
      method: body === undefined ? 'GET' : 'POST',
      headers: {'Content-Type':'application/json', 'X-CSRF-Token':window.pgAccount?.csrf || '', 'X-Customer-Request':'1'},
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(typeof data.detail === 'string' ? data.detail : `Yêu cầu thất bại (HTTP ${response.status})`);
      error.status = response.status;
      throw error;
    }
    return data;
    } catch (error) { if (error.name === 'AbortError') throw new Error('Kết nối quá lâu. Vui lòng thử lại.'); throw error; }
    finally { clearTimeout(timer); }
  }
  let ready = false;
  const error = (text = '') => {
    $('call-error').textContent = text;
    $('call-error').hidden = !text;
    if (text) $('call-error').focus();
  };
  function validateField(id) {
    const input = $(id), isPhone = id === 'input-phone';
    const value = input.value.trim();
    let normalized = value, text = '';
    if (isPhone) {
      normalized = value.replace(/[\s().-]/g, '').replace(/^\+84/, '0');
      if (!/^[0-9]*$/.test(normalized)) text = 'Số điện thoại chỉ được chứa chữ số.';
      else if (normalized.length < 10) text = 'Vui lòng nhập đủ 10 chữ số';
      else if (normalized.length > 10) text = 'Số điện thoại phải có đúng 10 chữ số';
      else if (!normalized.startsWith('0')) text = 'Số điện thoại phải bắt đầu bằng 0.';
    } else if (!value) text = 'Vui lòng nhập tên người gọi.';
    else if (value.length > 100 || /[\u0000-\u001f\u007f]/.test(value)) text = 'Tên người gọi phải có từ 1 đến 100 ký tự hợp lệ.';
    const node = $(isPhone ? 'phone-error' : 'name-error');
    node.textContent = text; node.hidden = !text;
    input.setAttribute('aria-invalid', String(!!text));
    return {value: normalized, valid: !text};
  }
  for (const id of ['input-name', 'input-phone']) {
    $(id).addEventListener('blur', () => validateField(id));
    $(id).addEventListener('input', () => {
      if ($(id).getAttribute('aria-invalid') === 'true') validateField(id);
    });
  }
  async function refresh() {
    ready = false;
    try {
      window.pgAuthRequired = true;
      const response = await fetch('/api/health', {signal:AbortSignal.timeout(15000)});
      if (!response.ok) throw new Error('Không kiểm tra được kết nối. Vui lòng thử lại.');
      const health = await response.json();
      // AUTH-01: guest calling needs no name/phone form; the contact number is collected during the call.
      window.pgGuest = health.customer_guest_calling === true;
      window.pgAuthRequired = !window.pgGuest && !(health.production === false && health.customer_auth_enabled === false);
      $('local-profile').hidden = window.pgGuest;
      window.pgAccount = null;
      if (window.pgAuthRequired) {
        try { window.pgAccount = await accountApi('session'); }
        catch (e) { if (e.status !== 401) throw e; }
      }
      if (window.pgAccount) {
        $('input-name').value = window.pgAccount.name || '';
        $('input-phone').value = window.pgAccount.phone || '';
      }
      ready = true;
      $('setup-status').textContent = '';
      $('setup-status').hidden = true;
    } catch (e) {
      error(e.message);
      $('setup-status').textContent = '';
      $('setup-status').hidden = true;
    } finally {
      if ($('call-setup-form').getAttribute('aria-busy') !== 'true') {
        $('btn-call-start').disabled = false;
        $('call-start-label').textContent = 'Bắt đầu cuộc gọi';
      }
    }
  }
  window.pgPrepareCall = async () => {
    error();
    if (window.pgGuest) {
      if (!ready) { await refresh(); if (!ready) return null; }
      if (window.pgGuest) return {name:'', phone:''};
    }
    const name = validateField('input-name'), phone = validateField('input-phone');
    if (!name.valid || !phone.valid) {
      $(name.valid ? 'input-phone' : 'input-name').focus();
      return null;
    }
    // Preserve entered details when retrying configuration/session discovery.
    if (!ready) {
      const values = [$('input-name').value, $('input-phone').value];
      await refresh();
      [$('input-name').value, $('input-phone').value] = values;
      if (!ready) return null;
    }
    if (window.pgAuthRequired) {
      const current = window.pgAccount;
      if (!current?.completed || current.name !== name.value || current.phone !== phone.value) {
        await accountApi('contact', {name:name.value, phone:phone.value});
        window.pgAccount = await accountApi('session');
      }
      if (!window.pgAccount?.completed) throw new Error('Chưa chuẩn bị được thông tin liên hệ. Vui lòng thử lại.');
      if (window.pgAccount.blocked) throw new Error('Tài khoản đã bị khóa. Vui lòng liên hệ tổng đài.');
    }
    return {name:name.value, phone:phone.value};
  };
  window.addEventListener('parrotgo:call-created', event => {
    if (event.detail.call_id !== callId) {
      callId = event.detail.call_id; cursor = 0;
      $('text-history').replaceChildren();
      pending = null;
    }
  });
  window.addEventListener('parrotgo:lifecycle', event => {
    callId = event.detail.call_id;
    const ended = event.detail.lifecycle === 'ended';
    const textOpen = window.pgTextOpen ?? false;
    $('customer-text-form').hidden = ended || !textOpen;
    if ($('toggle-text')) { $('toggle-text').hidden = ended; $('toggle-text').setAttribute?.('aria-expanded', String(!$('customer-text-form').hidden)); }
  });
  $('customer-text-form').onsubmit = async event => {
    event.preventDefault();
    if (sending) return;
    const input = $('customer-text'), text = input.value.trim();
    if (!text || !callId) return;
    if (!pending || pending.text !== text || pending.call_id !== callId) {
      pending = {message_id:crypto.randomUUID(), text, call_id:callId};
      sessionStorage.pgPendingText = JSON.stringify(pending);
    }
    sending = true;
    try {
      const res = await fetch('/api/customer/text', {method:'POST',
        headers:{'Content-Type':'application/json','X-Customer-Request':'1','Idempotency-Key':pending.message_id},
        body:JSON.stringify({text:pending.text,message_id:pending.message_id})});
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Không gửi được');
      input.value = ''; pending = null; sessionStorage.removeItem('pgPendingText');
      $('text-status').textContent = 'Đã gửi';
      await messages();
    } catch(e) { $('text-status').textContent = e.message + '. Nội dung được giữ để gửi lại.'; }
    finally { sending = false; }
  };
  try {
    pending = JSON.parse(sessionStorage.pgPendingText || 'null');
    if (pending) $('customer-text').value = pending.text;
  } catch {}
  async function messages() {
    if (!callId) return;
    for (;;) {
      const res = await fetch('/api/customer/messages?after_id=' + cursor);
      if (!res.ok) return;
      const rows = await res.json();
      const history = $('text-history');
      const follow = history.scrollHeight - history.scrollTop - history.clientHeight < 48;
      for (const row of rows) {
        const p = document.createElement('p');
        p.textContent = `${row.speaker === 'operator' ? 'Tổng đài viên' : 'Bạn'}: ${row.text}`;
        if (row.error) p.textContent += ' (Đã lưu, cuộc gọi kết thúc trước khi bot xử lý)';
        $('text-history').append(p); cursor = row.id;
      }
      if (follow) history.scrollTop = history.scrollHeight;
      if (rows.length < 200) break;
    }
  }
  setInterval(() => messages().catch(() => {}), 2000);
  if ($('toggle-text')) $('toggle-text').onclick = () => {
    window.pgTextOpen = $('customer-text-form').hidden;
    $('customer-text-form').hidden = !window.pgTextOpen;
    $('toggle-text').setAttribute?.('aria-expanded', String(window.pgTextOpen));
    if (window.pgTextOpen) $('customer-text').focus?.();
  };
  refresh();
})();
