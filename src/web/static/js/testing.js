/* Local acceptance dashboard: real screen capture, durable ordered evidence. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  let run = null, selected = null, activeCase = null, stream = null, textSession = null;
  let finalizing = false;
  let captureTimer = null;
  let queue = Promise.resolve(), pending = 0, lastCapture = 0, captureBusy = false, failedEvidence = false;
  function message(text, error = false) { $('message').textContent = text; $('message').className = error ? 'error' : ''; }
  async function api(path, body) {
    const res = await fetch('/api/testing' + path, body === undefined ? {} : {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
    });
    const raw = await res.text();
    let value;
    try { value = JSON.parse(raw); } catch (_) {
      throw new Error(`HTTP ${res.status}: ${raw.slice(0, 180) || 'Máy chủ không trả dữ liệu JSON'}`);
    }
    if (!res.ok) throw new Error(typeof value.detail === 'string' ? value.detail : JSON.stringify(value.detail));
    return value;
  }
  const casePath = (id = activeCase) => `/runs/${run.id}/cases/${id}`;
  function enqueue(task) {
    pending++;
    queue = queue.then(task).catch(error => { failedEvidence = true; message('Không lưu được bằng chứng: ' + error.message + '. Chưa được kết luận PASS/FAIL; tải lại ca để kiểm tra.', true); }).finally(() => { pending--; });
    return queue;
  }
  async function loadRuns() {
    const rows = await api('/runs');
    $('runs').replaceChildren(new Option('Chọn đợt test', ''));
    rows.filter(row => row.channel === 'web').forEach(row => $('runs').add(new Option(`${row.created_at.slice(0,19)} · ${row.tester} · ${row.id.slice(0,8)}`, row.id)));
    if (run) $('runs').value = run.id;
  }
  function render() {
    $('cases').replaceChildren();
    const totals = {};
    Object.entries(run.cases).forEach(([id, result]) => {
      totals[result.status] = (totals[result.status] || 0) + 1;
      const button = document.createElement('button');
      button.className = `case-button ${result.status} ${selected === id ? 'selected' : ''}`;
      const title = document.createElement('span'); title.textContent = `${id} · ${result.definition.title}`;
      const status = document.createElement('small'); status.textContent = result.status;
      button.append(title, status); button.onclick = () => choose(id);
      $('cases').append(button);
    });
    $('summary').textContent = Object.entries(totals).map(([key,value]) => `${key}: ${value}`).join(' · ');
    $('export').hidden = false; $('export').href = `/api/testing/runs/${run.id}/bundle`;
    if (!selected) {
      $('case-title').textContent = 'Chọn một ca test';
      ['setup','expected','turns','checks','screenshots'].forEach(id => $(id).replaceChildren());
      $('actual').value = ''; $('evidence').textContent = 'Chưa có sự kiện.';
      $('counts').textContent = ''; $('booking-state').textContent = '{}';
      $('database').textContent = 'Chưa đối chiếu.';
      $('begin').disabled = true; $('finish').disabled = true;
      return;
    }
    const result = run.cases[selected], definition = result.definition;
    $('case-title').textContent = `${selected} · ${definition.title}`;
    $('setup').textContent = definition.setup; $('expected').textContent = definition.expected;
    $('turns').replaceChildren(...definition.turns.map(text => { const li = document.createElement('li'); li.textContent = text; return li; }));
    $('checks').replaceChildren(...definition.checks.map((text, i) => {
      const label = document.createElement('label'), check = document.createElement('input');
      check.type = 'checkbox'; check.dataset.index = String(i); check.checked = result.checks[String(i)] === true;
      check.disabled = ['PASS','FAIL','BLOCKED'].includes(result.status);
      label.append(check, document.createTextNode(text)); return label;
    }));
    $('actual').value = result.actual;
    $('begin').disabled = activeCase === selected || ['PASS','FAIL','BLOCKED'].includes(result.status);
    $('finish').disabled = activeCase !== selected || result.status !== 'RUNNING';
    renderEvidence();
  }
  function renderEvidence() {
    const result = run.cases[selected];
    $('counts').textContent = `(${result.events.length} sự kiện · ${result.screenshots.length} ảnh)`;
    $('evidence').textContent = result.events.slice(-100).map(e => {
      const d = e.data || {};
      if (e.type === 'subtitle') return `${e.received_at || ''} ${d.speaker}: ${d.text}`;
      if (d.user_message || d.bot_response) return `${e.type} · Khách: ${d.user_message || ''}\nBot: ${d.bot_response || ''}`;
      return `${e.type} · ${JSON.stringify(d)}`;
    }).join('\n\n') || 'Chưa có sự kiện.';
    $('evidence').scrollTop = $('evidence').scrollHeight;
    const latest = [...result.events].reverse().find(e => e.data && e.data.booking_state);
    $('booking-state').textContent = JSON.stringify(latest ? latest.data.booking_state : {}, null, 2);
    $('screenshots').replaceChildren(...result.screenshots.map(s => {
      const a = document.createElement('a'); a.href = `/api/testing/runs/${run.id}/screenshot?file=${encodeURIComponent(s.file)}`;
      a.target = '_blank'; a.rel = 'noopener'; const img = document.createElement('img'); img.src = a.href; img.alt = `Ảnh ${s.timestamp}`;
      a.append(img); return a;
    }));
  }
  async function choose(id) {
    if (activeCase && id !== activeCase) { message('Hãy kết luận ca đang chạy trước khi chuyển ca. Dùng BLOCKED nếu chưa thể hoàn tất.', true); return; }
    selected = id; render();
  }
  function record(type, data, id = activeCase) {
    if (!run || !id) return;
    const event = {type, data};
    const path = casePath(id);
    return enqueue(async () => {
      await api(path + '/events', event);
      run.cases[id].events.push({...event, received_at: new Date().toISOString()});
      if (selected === id) renderEvidence();
    });
  }
  async function capture(force = false) {
    if (!activeCase) return;
    if (!stream) {
      $('capture-status').textContent = 'Không có nguồn màn hình: hãy mở Chrome/Edge và cho phép chia sẻ tab để tự chụp.';
      return;
    }
    if (run.cases[activeCase].screenshots.length >= 100) {
      clearInterval(captureTimer); captureTimer = null;
      $('capture-status').textContent = 'Đã lưu đủ 100 ảnh của ca này; dừng chụp tự động.';
      return;
    }
    if (captureBusy || (!force && Date.now() - lastCapture < 1500)) return;
    const video = $('capture-video');
    if (!video.videoWidth) throw new Error('Màn hình chưa sẵn sàng, thử chụp lại.');
    captureBusy = true;
    try {
      lastCapture = Date.now();
      const canvas = document.createElement('canvas'); canvas.width = video.videoWidth; canvas.height = video.videoHeight;
      canvas.getContext('2d').drawImage(video, 0, 0);
      await upload(canvas.toDataURL('image/png'));
    } finally { captureBusy = false; }
  }
  async function upload(dataUrl) {
    if (!activeCase) throw new Error('Bắt đầu ca trước khi chụp/tải ảnh.');
    const id = activeCase, path = casePath(id);
    await enqueue(async () => {
      const saved = await api(path + '/screenshots', {png: dataUrl.split(',')[1]});
      run.cases[id].screenshots.push({file: saved.file, timestamp: new Date().toISOString()});
      $('capture-status').textContent = `Đã lưu ${run.cases[id].screenshots.length} ảnh · ảnh gần nhất ${new Date().toLocaleTimeString('vi-VN')}`;
      if (selected === id) renderEvidence();
    });
  }
  function guard(handler) { return async (...args) => { try { await handler(...args); } catch(error) { message(error.message, true); } }; }
  function stopShare() {
    clearInterval(captureTimer); captureTimer = null;
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null; $('capture-video').srcObject = null; $('capture').disabled = true; $('stop-share').disabled = true;
    $('capture-status').textContent = 'Chưa chia sẻ màn hình — ảnh chưa được chụp tự động.';
  }
  $('share').onclick = guard(async () => {
    stopShare();
    if (!navigator.mediaDevices?.getDisplayMedia) throw new Error('Trình duyệt này không hỗ trợ chụp màn hình. Mở trang trong Chrome hoặc Edge độc lập.');
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({video: true, audio: false});
    } catch (error) {
      if (error.name === 'NotSupportedError' || /not supported/i.test(error.message)) {
        throw new Error('Trình duyệt tích hợp không hỗ trợ chia sẻ màn hình. Mở http://127.0.0.1:8012/testing trong Chrome hoặc Edge độc lập.');
      }
      throw error;
    }
    stream.getVideoTracks()[0].onended = stopShare;
    $('capture-video').srcObject = stream; await $('capture-video').play();
    $('capture').disabled = false; $('stop-share').disabled = false;
    $('capture-status').textContent = 'Đang chia sẻ màn hình — tự chụp mỗi 10 giây và khi có lượt thoại.';
    captureTimer = setInterval(() => { if (!finalizing) capture().catch(error => message('Lỗi tự chụp: ' + error.message, true)); }, 10000);
    await capture(true);
    message(activeCase ? 'Đã bật tự chụp: ảnh đầu tiên, mỗi 10 giây và khi có lượt thoại.' : 'Đã chia sẻ màn hình; chọn và bắt đầu ca để tự chụp.');
  });
  $('stop-share').onclick = stopShare;
  $('capture').onclick = guard(() => capture(true));
  $('upload').onchange = guard(async () => {
    const file = $('upload').files[0]; if (!file) return;
    if (file.size > 8 * 1024 * 1024 || file.type !== 'image/png') throw new Error('Chỉ nhận ảnh PNG tối đa 8 MB.');
    const value = await new Promise((resolve,reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = reject; reader.readAsDataURL(file); });
    await upload(value); $('upload').value = '';
  });
  $('new-run').onclick = guard(async () => {
    if (activeCase) throw new Error('Kết luận ca đang chạy trước khi tạo đợt mới.');
    run = await api('/runs', {tester: $('tester').value}); selected = null; render(); await loadRuns();
    message('Đã tạo đợt test. Chọn một ca rồi bắt đầu.');
  });
  $('runs').onchange = guard(async () => {
    if (activeCase) { $('runs').value = run.id; throw new Error('Kết luận ca đang chạy trước khi đổi đợt.'); }
    if (!$('runs').value) return;
    run = await api('/runs/' + $('runs').value); selected = null; render();
    $('tester').value = run.tester; $('case-title').textContent = 'Chọn một ca test';
    $('begin').disabled = true; $('finish').disabled = true;
  });
  $('begin').onclick = guard(async () => {
    if (!selected) return;
    run = await api(casePath(selected) + '/begin', {}); activeCase = selected; failedEvidence = false; textSession = null;
    $('call-frame').src = `/?test_run=${run.id}&test_case=${selected}`;
    $('call-frame').hidden = false; $('screen-placeholder').hidden = true;
    render();
    const health = await fetch('/api/health').then(r => r.json());
    await record('web_environment', {health, user_agent: navigator.userAgent, evidence_scope: 'manual_browser'});
    await capture(true);
    message('Ca đang chạy. Gọi trong khung bên dưới; cho phép chụp màn hình để lưu ảnh.');
  });
  window.addEventListener('message', e => {
    if (e.origin !== location.origin || e.source !== $('call-frame').contentWindow || !activeCase || finalizing || e.data?.source !== 'parrotgo-test' || e.data.test_run !== run.id || e.data.test_case !== activeCase) return;
    record(e.data.event.type, e.data.event.data);
    if (['turn_event','http_turn','call_end','bot_greeting','subtitle','microphone_toggle','speaker_toggle'].includes(e.data.event.type)) {
      requestAnimationFrame(() => { capture().catch(error => message('Không chụp được ảnh: ' + error.message, true)); });
    }
  });
  $('text-session').onclick = guard(async () => {
    if (!activeCase) throw new Error('Bắt đầu ca trước.');
    if (textSession) throw new Error('Đã có phiên văn bản cho ca này.');
    const response = await fetch('/api/sessions', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:`Test ${activeCase}`,phone:'0900000000',test_run:run.id,test_case:activeCase})});
    const data = await response.json(); if (!response.ok) throw new Error(JSON.stringify(data));
    textSession = data.session_id; await record('http_text_session', data);
  });
  $('text-form').onsubmit = guard(async e => {
    e.preventDefault(); if (!textSession) throw new Error('Tạo phiên văn bản trước.');
    $('send-text').disabled = true;
    try {
      const response = await fetch(`/api/sessions/${textSession}/turns`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:$('utterance').value})});
      const data = await response.json(); if (!response.ok) throw new Error(JSON.stringify(data));
      await record('http_text_turn', {...data, evidence_scope:'text_only'}); $('utterance').value = ''; await capture();
    } finally { $('send-text').disabled = false; }
  });
  $('read-database').onclick = guard(async () => {
    if (!run || !selected) throw new Error('Chọn ca trước.');
    const data = await api(casePath(selected) + '/database');
    $('database').textContent = JSON.stringify(data, null, 2);
    if (activeCase) await record('database_snapshot', data);
  });
  $('finish').onclick = guard(async () => {
    if ($('send-text').disabled) throw new Error('??i l??t v?n b?n ho?n t?t tr??c khi k?t lu?n.');
    finalizing = true;
    $('finish').disabled = true;
    try {
      await capture(true); await queue;
      if (failedEvidence) throw new Error('Có bằng chứng chưa lưu được. Tải lại trang để kiểm tra dữ liệu trước khi kết luận.');
      const database = await api(casePath() + '/database');
      $('database').textContent = JSON.stringify(database, null, 2);
      await record('database_snapshot', database);
      if (failedEvidence) throw new Error('Không lưu được bằng chứng database.');
      const checks = Object.fromEntries([...$('checks').querySelectorAll('input')].map(input => [input.dataset.index,input.checked]));
      run = await api(casePath() + '/finish', {status:$('verdict').value,actual:$('actual').value,checks});
      if (textSession) await fetch(`/api/sessions/${textSession}`, {method:'DELETE'});
      activeCase = null; textSession = null; $('call-frame').src = 'about:blank'; $('call-frame').hidden = true; $('screen-placeholder').hidden = false;
      render(); message('Đã lưu kết luận, transcript và ảnh. Tải ZIP để bàn giao.');
    } finally { finalizing = false; if (activeCase) $('finish').disabled = false; }
  });
  window.addEventListener('beforeunload', e => { if (pending || activeCase) { e.preventDefault(); e.returnValue = ''; } });
  guard(async () => {
    const health = await fetch('/api/health').then(r => r.json());
    const r = health.test_runtime || {};
    $('runtime').textContent = `${r.llm_mode || health.llm_mode} · ${r.model || ''} · ${r.thinking || ''}`;
    await loadRuns();
  })();
})();
