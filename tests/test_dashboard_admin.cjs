const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const source=fs.readFileSync('src/web/static/js/dashboard_admin.js','utf8');
const tick=async()=>{for(let i=0;i<5;i++)await new Promise(resolve=>setImmediate(resolve));};
class Element {
  constructor(){this.hidden=false;this.disabled=false;this.value='';this.children=[];this.textContent='';this.listeners={};}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}
}
function harness(){
  const nodes=new Map(), get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
  const calls=[],pendingLists=[];let tokenResolve,holdToken=false,holdLists=false,rooms=0;
  let metrics={calls:28,unique_accounts:5,active:{waiting:3,operator:2,bot:4,connecting:1},ended:18,callback:1,booking_rate:.25,average_duration_seconds:45,current_wait_seconds:125,observations:{account_call_active:2},admission:{used:3,limit:4,by_kind:{pending_voice:1}},provider_errors:0,transcript_gaps:0,latency:{p50_ms:null,p95_ms:null},worker_heartbeats:[],updated_at:1800000000,since:1799913600,until:1800000000};
  const context={
    document:{getElementById:get,createElement:()=>new Element(),hidden:false},
    window:{addEventListener(){}},URLSearchParams,AbortSignal,crypto:{randomUUID:()=> 'id'},confirm:()=>true,
    setInterval(){},setTimeout(){},clearTimeout(){},
    LivekitClient:{Room:class{constructor(){rooms++;}on(){}async connect(){}async disconnect(){}async startAudio(){}},RoomEvent:{}},
    fetch:async(path,options)=>{
      calls.push({path,options});let data={};
      if(path==='/api/auth/session')data={csrf:'fixture',email:'operator@example.test'};
      if(path.startsWith('/api/dashboard/metrics?'))data=metrics;
      if(path.includes('/monitor/start/'))data={monitor_id:'monitor-fixture',room_name:'room'};
      if(path.endsWith('/token')){
        if(holdToken)return new Promise(resolve=>tokenResolve=()=>resolve({ok:true,json:async()=>({token:'jwt',url:'ws://fixture'})}));
        data={token:'jwt',url:'ws://fixture'};
      }
      if(path.startsWith('/api/dashboard/accounts?')){
        if(holdLists)return new Promise(resolve=>pendingLists.push(rows=>resolve({ok:true,json:async()=>rows})));
        data={items:[],total:0};
      }
      return {ok:true,json:async()=>data};
    },
  };
  vm.runInNewContext(source,context);
  return {get,context,calls,pendingLists,setMetrics(patch){metrics={...metrics,...patch};},holdToken(){holdToken=true;},resolveToken(){tokenResolve();},holdLists(){holdLists=true;},roomCount:()=>rooms};
}
(async()=>{
  const overview=harness();
  await overview.get('metrics-refresh').onclick();
  const cards=overview.get('metrics-grid').children;
  assert.deepEqual(cards.map(c=>c.children[0].textContent),['Đang chờ hỗ trợ','Đang hỗ trợ','Cần gọi lại','Chờ lâu nhất']);
  assert.deepEqual(cards.map(c=>c.children[1].textContent),['3','2','1','2 phút 5 giây']);
  assert.match(cards[0].className,/needs-attention/);assert.match(cards[2].className,/needs-attention/);
  assert.equal(overview.get('metrics-extra-grid').children.length,14,'secondary metrics remain available outside priority overview');
  assert.ok(overview.get('metrics-extra-grid').children.some(c=>c.children[0].textContent==='Latency p95'&&c.children[1].textContent==='Chưa có dữ liệu'));
  overview.setMetrics({active:{waiting:0,operator:0},callback:0,current_wait_seconds:0});
  await overview.get('metrics-refresh').onclick();
  assert.ok(!overview.get('metrics-grid').children[0].className.includes('needs-attention'));
  assert.ok(!overview.get('metrics-grid').children[2].className.includes('needs-attention'));
  assert.equal(overview.get('metrics-grid').children[3].children[1].textContent,'0 giây');
  overview.setMetrics({current_wait_seconds:null});await overview.get('metrics-refresh').onclick();
  assert.equal(overview.get('metrics-grid').children[3].children[1].textContent,'Chưa có dữ liệu');
  overview.get('metrics-since').value='2026-10-17';overview.get('metrics-until').value='2026-10-17';
  await overview.get('metrics-refresh').onclick();
  const filter=new URLSearchParams(overview.calls.filter(c=>c.path.startsWith('/api/dashboard/metrics?')).at(-1).path.split('?')[1]);
  assert.equal(Number(filter.get('since')),Date.parse('2026-10-17T00:00:00+07:00')/1000);
  assert.equal(Number(filter.get('until')),Date.parse('2026-10-17T23:59:59+07:00')/1000);
  const h=harness();
  h.context.window.pgAdminSelect({call_id:'call-a',lifecycle:'bot',snapshot:{name:'<img onerror=bad>',phone:'0900000000'},connections:[{ip:'198.51.100.1',agent:'fixture'}]});
  assert.match(h.get('call-connection-info').textContent,/<img onerror=bad>/,'untrusted values remain plain text');
  h.holdToken();
  const opening=h.get('monitor-start').onclick();
  await tick();
  assert.equal(h.get('monitor-start').disabled,true);
  await h.context.window.pgAdminStop();
  h.resolveToken();await opening;
  assert.equal(h.roomCount(),0,'late token cannot connect audio after Stop');
  assert.ok(h.calls.some(row=>row.path.endsWith('/stop')),'server grant revoked on Stop');
  assert.equal(h.get('monitor-stop').hidden,true);
  const second=harness();
  second.holdLists();
  second.get('accounts-query').value='old';const old=second.get('accounts-search').onclick();await tick();
  second.get('accounts-query').value='latest';const latest=second.get('accounts-search').onclick();await tick();
  second.pendingLists[1]({items:[{account_id:'latest',name:'Latest',phone:'0900000000',blocked:false}],total:1});await latest;
  second.pendingLists[0]({items:[{account_id:'old',name:'Old',phone:'0900000000',blocked:false}],total:1});await old;
  assert.match(second.get('accounts-list').children[0].textContent,/Latest/,'older search response cannot overwrite newer selection');
  const third=harness();
  third.context.window.pgAdminSelect({call_id:'a',lifecycle:'bot',connections:[]});
  await third.get('monitor-start').onclick();
  assert.equal(third.roomCount(),1);
  third.context.window.pgAdminSelect({call_id:'b',lifecycle:'bot',connections:[]});await tick();
  assert.ok(third.calls.some(row=>row.path.endsWith('/stop')),'changing call stops previous monitor');
  assert.ok(!third.calls.some(row=>row.path.endsWith('/claim')||row.path.endsWith('/transfer')),'monitor never takes ownership');
  console.log('8 groups passed: priority overview, wait states, date filters, plain text metadata, late audio token fencing, Stop revocation, stale account search, call-switch listener cleanup');
})().catch(error=>{console.error(error);process.exitCode=1;});
