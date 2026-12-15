(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  let session, selected, account, offset=0, historyOffset=0, listVersion=0, detailVersion=0, metricsVersion=0;
  let monitor=null, audioRoom=null, generation=0, starting=false, refreshing=false;
  const time = value => new Date(value*1000).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'});
  const text = (tag,value) => { const el=document.createElement(tag); el.textContent=value; return el; };
  async function api(path, body, key) {
    const response = await fetch(path, {method:body===undefined?'GET':'POST',signal:AbortSignal.timeout(15000),
      headers:body===undefined?{}:{'Content-Type':'application/json','X-CSRF-Token':session?.csrf||'','Idempotency-Key':key||crypto.randomUUID()},
      body:body===undefined?undefined:JSON.stringify(body)});
    const data=await response.json().catch(()=>({}));
    if (!response.ok) throw new Error(typeof data.detail==='string'?data.detail:`Yêu cầu thất bại (HTTP ${response.status})`);
    return data;
  }
  const guard = fn => async () => { try { await fn(); } catch(error) { $('accounts-status').textContent=error.message; } };
  async function authenticate() { session=await api('/api/auth/session'); }
  async function metrics() {
    const version=++metricsVersion;
    const query=new URLSearchParams();
    for (const part of ['since','until']) if ($('metrics-'+part).value) query.set(part,new Date($('metrics-'+part).value+(part==='since'?'T00:00:00+07:00':'T23:59:59+07:00')).getTime()/1000);
    const value=await api('/api/dashboard/metrics?'+query);
    if(version!==metricsVersion)return;
    const number = (v,suffix='') => v===null||v===undefined?'Chưa có dữ liệu':Math.round(v*10)/10+suffix;
    const wait = value.current_wait_seconds;
    const seconds = Math.max(0, Math.round(wait || 0));
    const waiting = wait===null || wait===undefined ? 'Chưa có dữ liệu' : seconds<60 ? `${seconds} giây` : seconds<3600 ? `${Math.floor(seconds/60)} phút ${seconds%60} giây` : `${Math.floor(seconds/3600)} giờ ${Math.floor(seconds%3600/60)} phút`;
    const priority=[
      ['Đang chờ hỗ trợ',value.active.waiting||0,'Khách trong hàng đợi','waiting'],
      ['Đang hỗ trợ',value.active.operator||0,'Tổng đài viên đang trao đổi','operator'],
      ['Cần gọi lại',value.callback,'Trong khoảng thống kê','callback'],
      ['Chờ lâu nhất',waiting,'Trong hàng đợi hiện tại','wait-time'],
    ];
    $('metrics-grid').replaceChildren(...priority.map(([label,v,hint,kind])=>{
      const el=text('div','');el.className=`metric-card metric-primary metric-${kind}${(kind==='waiting'||kind==='callback')&&v>0?' needs-attention':''}`;
      el.append(text('span',label),text('strong',String(v)),text('small',hint));return el;
    }));
    const values=[['Cuộc gọi',value.calls],['Tài khoản đã gọi',value.unique_accounts],['Bot đang hỗ trợ',value.active.bot||0],['Đang kết nối',(value.active.connecting||0)+(value.active.reconnecting||0)],['Đã kết thúc',value.ended],['Tỷ lệ đặt xe',number(value.booking_rate===null?null:value.booking_rate*100,'%')],['Thời lượng phòng TB',number(value.average_duration_seconds,' giây')],['Chặn gọi trùng',value.observations.account_call_active||0],['Admission',`${value.admission.used}/${value.admission.limit}`],['Đang chờ vào phòng',value.admission.by_kind.pending_voice||0],['Lỗi NLU đã ghi',value.provider_errors],['Gián đoạn transcript',value.transcript_gaps],['Latency p50',number(value.latency.p50_ms,' ms')],['Latency p95',number(value.latency.p95_ms,' ms')]];
    $('metrics-extra-grid').replaceChildren(...values.map(([label,v])=>{const el=text('div','');el.className='metric-card';el.append(text('span',label),text('strong',String(v)));return el;}));
    $('metrics-status').textContent=`Cập nhật ${new Date(value.updated_at*1000).toLocaleTimeString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',hour:'2-digit',minute:'2-digit'})}`;
    $('metrics-period').textContent=`Khoảng thống kê: ${time(value.since)} – ${time(value.until)}. Áp dụng cho số cần gọi lại và lịch sử cuộc gọi.`;
    $('metrics-diagnostics').textContent=JSON.stringify({nguon:value.source,thoi_luong:value.duration_source,latency:value.latency,redis:value.redis_transport_ok,hang_doi:value.pending,worker:value.worker_heartbeats.length?value.worker_heartbeats.map(w=>({...w,online:value.updated_at-w.seen_at<=30})): 'Chưa có worker đang gọi được ghi nhận'},null,2);
  }
  async function listAccounts() {
    const version=++listVersion;
    const rows=await api('/api/dashboard/accounts?'+new URLSearchParams({query:$('accounts-query').value,offset,limit:20}));
    if(version!==listVersion)return;
    $('accounts-list').replaceChildren(...rows.items.map(row=>{const button=text('button',`${row.name} · ${row.phone||'Chưa có số'} · ${row.blocked?'Đã khóa':'Hoạt động'}${row.legacy?' · Hồ sơ cũ':''}`);button.type='button';button.className='account-row';button.onclick=guard(async()=>{historyOffset=0;await showAccount(row.account_id);});return button;}));
    $('accounts-prev').disabled=offset===0;$('accounts-next').disabled=offset+20>=rows.total;
    $('accounts-page').textContent=`Trang ${Math.floor(offset/20)+1} · ${rows.total} tài khoản`;
    $('accounts-status').textContent=rows.total?'':'Chưa có tài khoản phù hợp.';
  }
  async function showAccount(id) {
    const version=++detailVersion;
    const value=await api(`/api/dashboard/accounts/${id}?limit=20&offset=${historyOffset}`);
    if(version!==detailVersion)return;
    account=value;$('account-detail').hidden=false;
    $('account-detail-title').textContent=`${value.name} · ${value.phone||'Chưa có số'}`;
    $('account-detail-status').textContent=`${value.account_id} · ${value.legacy?'Hồ sơ cũ, không khôi phục bằng tên/số':'Tài khoản tên và số điện thoại'} · ${value.blocked?'Đã khóa':'Hoạt động'}`;
    $('account-block').textContent=value.blocked?'Mở khóa tài khoản':'Khóa tài khoản';
    const body=$('account-detail-content');body.replaceChildren(text('h3','Lịch sử cuộc gọi'));
    for(const row of value.calls)body.append(text('p',`${time(row.created_at)} · ${row.call_id} · ${row.lifecycle} · ${row.booking_status} · ${row.outcome||'Chưa có kết quả'}`));
    if(!value.calls.length)body.append(text('p','Chưa có cuộc gọi trong trang này.'));
    body.append(text('h3','IP và thiết bị · giữ 30 ngày'));
    for(const row of value.connections)body.append(text('p',`${time(row.created_at)} · ${row.ip} · ${row.agent||'Không có thông tin trình duyệt'}`));
    if(!value.connections.length)body.append(text('p','Chưa có dữ liệu kết nối trong trang này.'));
    body.append(text('h3','Thao tác quản trị'));
    for(const row of value.audit)body.append(text('p',`${time(row.created_at)} · ${row.actor} · ${row.action}`));
    $('account-history-page').textContent=`Trang ${Math.floor(historyOffset/20)+1}`;
    $('account-history-prev').disabled=historyOffset===0;
    $('account-history-next').disabled=Math.max(value.calls.length,value.connections.length,value.audit.length)<20;
  }
  async function stopMonitor() {
    generation++;starting=false;
    const old=monitor, oldRoom=audioRoom;monitor=null;audioRoom=null;
    $('monitor-stop').hidden=true;$('monitor-start').disabled=!selected||selected.lifecycle==='ended';
    $('monitor-audio').replaceChildren();$('monitor-status').textContent='Đã dừng nghe';
    if(oldRoom)await oldRoom.disconnect();
    if(old)await api(`/api/dashboard/monitor/${old.monitor_id}/stop`,{});
  }
  window.pgAdminStop=stopMonitor;
  window.pgAdminSelect = value => {
    if(selected?.call_id!==value?.call_id&&(monitor||starting))stopMonitor().catch(error=>{$('monitor-status').textContent=error.message;});
    selected=value;
    const rows=value?.connections||[], first=rows[0], last=rows.at(-1);
    $('call-connection-info').textContent=value?`Tài khoản: ${value.account_id||'Khách local'} · ${value.snapshot?.name||''} · ${value.snapshot?.phone||''} · IP đầu: ${first?.ip||'Chưa có dữ liệu'} · IP gần nhất: ${last?.ip||'Chưa có dữ liệu'} · ${last?.agent||''}`:'';
    $('monitor-start').disabled=!value||value.lifecycle==='ended'||!!monitor||starting;
    if(value?.lifecycle==='ended'&&monitor)stopMonitor().catch(()=>{});
  };
  $('monitor-start').onclick=async()=>{
    if(!selected||starting||monitor)return;
    const id=selected.call_id, version=++generation;starting=true;$('monitor-start').disabled=true;
    $('monitor-stop').hidden=false;$('monitor-status').textContent='Đang kết nối phiên nghe…';
    let grant, localRoom;
    try {
      await authenticate();
      grant=await api('/api/dashboard/monitor/start/'+id,{});
      if(version!==generation||selected?.call_id!==id){await api(`/api/dashboard/monitor/${grant.monitor_id}/stop`,{});return;}
      monitor=grant;
      const connection=await api(`/api/dashboard/monitor/${grant.monitor_id}/token`,{});
      if(version!==generation||selected?.call_id!==id)return;
      localRoom=new LivekitClient.Room();audioRoom=localRoom;
      localRoom.on(LivekitClient.RoomEvent.TrackSubscribed,track=>{if(track.kind==='audio') {const el=track.attach();el.controls=true;$('monitor-audio').append(el);el.play().catch(()=>{$('monitor-status').textContent='Bấm phát trên thanh audio để nghe.';});}});
      localRoom.on(LivekitClient.RoomEvent.TrackUnsubscribed,track=>track.detach().forEach(el=>el.remove()));
      localRoom.on(LivekitClient.RoomEvent.Disconnected,()=>{if(audioRoom===localRoom)stopMonitor().catch(()=>{});});
      await localRoom.connect(connection.url,connection.token,{peerConnectionTimeout:15000,websocketTimeout:15000});
      if(version!==generation||selected?.call_id!==id){await localRoom.disconnect();return;}
      await localRoom.startAudio().catch(()=>{});
      $('monitor-status').textContent='Chờ worker xác nhận quyền nghe · Không bật micro';
    } catch(error) {
      if(version===generation){await stopMonitor().catch(()=>{});$('monitor-status').textContent=error.message;}
      else if(localRoom)await localRoom.disconnect();
    } finally {if(version===generation){starting=false;$('monitor-start').disabled=!selected||selected.lifecycle==='ended'||!!monitor;}}
  };
  $('monitor-stop').onclick=()=>stopMonitor().catch(error=>{$('monitor-status').textContent=error.message;});
  $('metrics-refresh').onclick=async()=>{try{await authenticate();await metrics();}catch(e){$('metrics-status').textContent=e.message;}};
  $('accounts-search').onclick=guard(async()=>{offset=0;await authenticate();await listAccounts();});
  $('accounts-section').addEventListener('toggle',guard(async()=>{if($('accounts-section').open){await authenticate();await listAccounts();}}));
  $('accounts-query').addEventListener('keydown',e=>{if(e.key==='Enter')$('accounts-search').click();});
  $('accounts-prev').onclick=guard(async()=>{offset=Math.max(0,offset-20);await listAccounts();});
  $('accounts-next').onclick=guard(async()=>{offset+=20;await listAccounts();});
  $('account-history-prev').onclick=guard(async()=>{historyOffset=Math.max(0,historyOffset-20);await showAccount(account.account_id);});
  $('account-history-next').onclick=guard(async()=>{historyOffset+=20;await showAccount(account.account_id);});
  $('account-block').onclick=guard(async()=>{
    if(!account||!confirm(`${account.blocked?'Mở khóa':'Khóa'} tài khoản ${account.name}?`))return;
    $('account-block').disabled=true;
    try{await api(`/api/dashboard/accounts/${account.account_id}/block`,{blocked:!account.blocked});await showAccount(account.account_id);await listAccounts();}
    finally{$('account-block').disabled=false;}
  });
  async function refresh() {
    if(refreshing||$('workspace').hidden)return;
    refreshing=true;
    try{await authenticate();await metrics();}
    catch(error){$('metrics-status').textContent=`Không cập nhật được: ${error.message}. Chỉ số đang hiển thị có thể đã cũ.`;}
    finally{refreshing=false;}
  }
  setInterval(()=>{if(!document.hidden)refresh();},10000);
  // Renewal remains active in background tabs; no renew means automatic revoke.
  let renewing=false;
  setInterval(async()=>{
    if(!monitor||renewing)return;renewing=true;const grant=monitor;
    try{const value=await api(`/api/dashboard/monitor/${grant.monitor_id}/renew`,{});if(monitor===grant&&value.acknowledged)$('monitor-status').textContent='Đang nghe trực tiếp · Không ghi âm';}
    catch(error){if(monitor===grant){await stopMonitor().catch(()=>{});$('monitor-status').textContent=error.message;}}
    finally{renewing=false;}
  },10000);
  window.addEventListener('pagehide',()=>{if(monitor)fetch(`/api/dashboard/monitor/${monitor.monitor_id}/stop`,{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-CSRF-Token':session?.csrf||'','Idempotency-Key':crypto.randomUUID()},body:'{}'}).catch(()=>{});});
  setTimeout(refresh,1000);
})();
