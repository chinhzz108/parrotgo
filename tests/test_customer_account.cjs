const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const source=fs.readFileSync('src/web/static/js/customer_account.js','utf8');
const app=fs.readFileSync('src/web/static/js/app.js','utf8');
async function harness(account=null,health={production:true,customer_auth_enabled:true},failure=null) {
  const nodes=new Map(),calls=[],events={};
  const el=id=>{
    if(!nodes.has(id)) nodes.set(id,{value:'',hidden:false,disabled:false,textContent:'',attrs:{},listeners:{},
      focus(){this.focused=true;},setAttribute(k,v){this.attrs[k]=v;},getAttribute(k){return this.attrs[k];},
      addEventListener(k,fn){this.listeners[k]=fn;},classList:{toggle(){}},replaceChildren(){},append(){}});
    return nodes.get(id);
  };
  const context={document:{getElementById:el,createElement:()=>({})},window:{addEventListener(k,fn){events[k]=fn;}},
    sessionStorage:{},setInterval(){},setTimeout,clearTimeout,AbortController,AbortSignal,crypto:{randomUUID:()=> 'test-message'},
    fetch:async(url,options)=>{
      calls.push({url,options});
      if(failure?.url===url) throw failure.error;
      if(url==='/api/health') return {ok:true,json:async()=>health};
      if(url.endsWith('/session')) return {ok:!!account,status:account?200:401,json:async()=>account||{detail:'Expired'}};
      if(url.endsWith('/contact')) account={...JSON.parse(options.body),completed:true,csrf:'test-csrf'};
      return {ok:true,json:async()=>({})};
    }};
  vm.runInNewContext(source,context);
  for(let i=0;i<6;i++) await new Promise(setImmediate);
  return {el,calls,events,window:context.window};
}
(async()=>{
  const tokenError=new Function(app.match(/  async function liveKitTokenError\(response\) \{[\s\S]*?\n  \}/)[0]+';return liveKitTokenError')();
  for(const status of [401,403,429,500,503]) {
    const e=await tokenError({status,json:async()=>{throw Error('private');}});
    assert.equal(e.status,status);assert.ok(!e.message.includes('private'));
  }
  assert.match((await tokenError({status:403,json:async()=>({detail:'CSRF invalid'})})).message,/CSRF invalid/);
  const guest=await harness();
  assert.equal(guest.el('btn-call-start').disabled,false);
  guest.el('input-name').value=' Guest ';guest.el('input-phone').value=' +84 (900) 000-000 ';
  const result=await guest.window.pgPrepareCall();
  assert.equal(result.name,'Guest');assert.equal(result.phone,'0900000000');
  const contact=guest.calls.find(c=>c.url.endsWith('/contact'));
  assert.equal(contact.options.headers['X-Customer-Request'],'1');
  await guest.window.pgPrepareCall();
  assert.equal(guest.calls.filter(c=>c.url.endsWith('/contact')).length,1);
  guest.el('input-name').value='Changed';await guest.window.pgPrepareCall();
  assert.equal(guest.calls.filter(c=>c.url.endsWith('/contact')).length,2);
  for(const [phone,message] of [['','đủ 10'],['090','đủ 10'],['09000000000','đúng 10'],['abcdefghi0','chữ số'],['1900000000','bằng 0']]) {
    guest.el('input-phone').value=phone;assert.equal(await guest.window.pgPrepareCall(),null);
    assert.ok(guest.el('phone-error').textContent.includes(message));assert.equal(guest.el('input-phone').focused,true);
  }
  guest.el('input-phone').value='0900000000';guest.el('input-phone').listeners.input();
  assert.equal(guest.el('phone-error').hidden,true);
  guest.el('input-name').value=' ';assert.equal(await guest.window.pgPrepareCall(),null);
  assert.equal(guest.el('input-name').focused,true);
  const local=await harness(null,{production:false,customer_auth_enabled:false});
  local.el('input-name').value='Local';local.el('input-phone').value='0900000000';
  assert.ok(await local.window.pgPrepareCall());assert.ok(!local.calls.some(c=>c.url.includes('customer-auth')));
  for(const health of [{production:true,customer_auth_enabled:false},{}]) assert.equal((await harness(null,health)).window.pgAuthRequired,true);
  const member=await harness({name:'Member',phone:'0900000000',completed:true,csrf:'x'});
  assert.equal(member.el('input-name').value,'Member');await member.window.pgPrepareCall();
  assert.ok(!member.calls.some(c=>c.url.endsWith('/contact')));
  const blocked=await harness({name:'Blocked',phone:'0900000000',completed:true,blocked:true});
  await assert.rejects(blocked.window.pgPrepareCall(),/khóa/);
  for(const error of [Error('Network unavailable'),Object.assign(Error('timeout'),{name:'AbortError'})]) {
    const failed=await harness(null,undefined,{url:'/api/health',error});
    failed.el('input-name').value='Retry';failed.el('input-phone').value='0900000000';
    assert.equal(await failed.window.pgPrepareCall(),null);assert.equal(failed.window.pgAuthRequired,true);
    assert.equal(failed.el('input-name').value,'Retry');assert.equal(failed.el('call-error').hidden,false);
    assert.ok(!failed.calls.some(c=>c.url.endsWith('/contact')));
  }
  member.window.pgTextOpen=true;
  member.events['parrotgo:lifecycle']({detail:{call_id:'fixture',lifecycle:'bot'}});
  assert.equal(member.el('customer-text-form').hidden,false);member.el('toggle-text').onclick();
  member.events['parrotgo:lifecycle']({detail:{call_id:'fixture',lifecycle:'bot'}});
  assert.equal(member.el('customer-text-form').hidden,true);
  member.events['parrotgo:lifecycle']({detail:{call_id:'fixture',lifecycle:'ended'}});
  assert.equal(member.el('toggle-text').hidden,true);
  console.log('PASS: HTTP errors, contact create/reuse/edit, validation, offline, production guard, blocked, network/timeout, text lifecycle');
})().catch(e=>{console.error(e);process.exitCode=1;});
