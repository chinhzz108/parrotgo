const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('src/web/static/js/app.js','utf8');
const section=(from,to)=>source.slice(source.indexOf(from),source.indexOf(to,source.indexOf(from)));
const nodes=new Map();
const el=id=>{
  if(!nodes.has(id)) nodes.set(id,{hidden:false,textContent:'',attrs:{},setAttribute(k,v){this.attrs[k]=v;},focus(){this.focused=true;},classList:{remove(){}}});
  return nodes.get(id);
};
(async()=>{
  let release,prepared=0,started=0;
  const context={document:{getElementById:el},els:{btnCallStart:el('start'),inputName:el('name'),inputPhone:el('phone')},state:{callActive:false},
    window:{pgPrepareCall:async()=>{prepared++;return new Promise(resolve=>{release=resolve;});}},
    cancelVoiceReservation:async()=>{},startCall:async()=>{started++;}};
  vm.createContext(context);
  vm.runInContext(section('  let startingCall = false;','  async function startCall({name, phone})')+'\nglobalThis.submit=submitCall;',context);
  const event={preventDefault(){}};
  const first=context.submit(event);await context.submit(event);
  assert.equal(prepared,1);assert.equal(context.els.btnCallStart.disabled,true);
  release({name:'Test',phone:'0900000000'});await first;
  assert.equal(started,1);assert.equal(context.els.btnCallStart.disabled,false);
  context.window.pgPrepareCall=async()=>{throw Error('Network');};await context.submit(event);
  assert.equal(el('call-error').textContent,'Network');assert.equal(el('call-error').focused,true);
  assert.equal(context.els.btnCallStart.disabled,false);
  context.window.pgPrepareCall=async()=>null;await context.submit(event);assert.equal(started,1);
  for(const failure of [null,Error('NotAllowedError'),Error('NotFoundError')]) {
    const published=[];
    const room={localParticipant:{setMicrophoneEnabled:async()=>{if(failure)throw failure;},publishData:async payload=>published.push(JSON.parse(new TextDecoder().decode(payload)))}};
    const ctx={state:{lkRoom:room,callActive:true,micMuted:false,isTerminal:false},document:{getElementById:el},
      els:{btnMicToggle:el('mic'),micLabel:el('label')},audioCtx:true,TextEncoder,setTimeout,clearTimeout,
      updateSubtitle(){},setCallVisualState(){}};
    vm.createContext(ctx);
    vm.runInContext('let microphoneUpdate=Promise.resolve();\n'+section('  function syncLiveKitMicrophone()','  async function liveKitTokenError')+'\nglobalThis.sync=syncLiveKitMicrophone;',ctx);
    await ctx.sync();
    assert.equal(ctx.state.micMuted,!!failure);
    assert.equal(el('mic-text-fallback').hidden,!failure);
    if(!failure) assert.deepEqual(published,[{type:'input_mode',typed:false}]);
  }
  // A permission request resolving after hangup must close the microphone.
  let finish;const updates=[];
  const room={localParticipant:{setMicrophoneEnabled:enabled=>{updates.push(enabled);return enabled?new Promise(r=>{finish=r;}):Promise.resolve();},publishData:async()=>{}}};
  const late={state:{lkRoom:room,callActive:true,micMuted:false},document:{getElementById:el},audioCtx:true,TextEncoder,setTimeout,clearTimeout};
  vm.createContext(late);
  vm.runInContext('let microphoneUpdate=Promise.resolve();\n'+section('  function syncLiveKitMicrophone()','  async function liveKitTokenError')+'\nglobalThis.sync=syncLiveKitMicrophone;',late);
  const opening=late.sync();await new Promise(setImmediate);late.state.callActive=false;finish();await opening;
  assert.deepEqual(updates,[true,false]);
  // The fallback only opens the existing conversation and signals typed input.
  let fallback; const signals=[];
  const textContext={state:{callActive:true,lkRoom:{localParticipant:{publishData:async payload=>signals.push(JSON.parse(new TextDecoder().decode(payload)))}}},window:{},TextEncoder,
    document:{getElementById:id=>id==='mic-text-fallback'?{addEventListener:(_,fn)=>{fallback=fn;}}:id==='call-setup-form'?{addEventListener(){}}:el(id)},submitCall(){}};
  vm.createContext(textContext);
  vm.runInContext(section('  function setupListeners()','    // End Call Button')+'\n}\nsetupListeners();',textContext);
  fallback();
  assert.equal(textContext.window.pgTextOpen,true);
  assert.equal(el('customer-text-form').hidden,false);assert.equal(el('customer-text').focused,true);
  assert.deepEqual(signals,[{type:'input_mode',typed:true}]);
  // Repeated hangup/start must share cleanup and wait for the voice worker.
  let finishDelete, deletes=0;
  const cleanup={state:{voiceReservation:'old-room'},window:{pgAccount:{csrf:'x'}},AbortSignal,Date,
    setTimeout:fn=>setImmediate(fn),fetch:async()=>{
      deletes++;
      if(deletes===1) return new Promise(resolve=>{finishDelete=()=>resolve({ok:true,json:async()=>({released:false})});});
      return {ok:true,json:async()=>({released:true})};
    }};
  vm.createContext(cleanup);
  vm.runInContext(section('  let reservationCleanup = null;','  function saveBookingResult')+'\nglobalThis.cleanup=cancelVoiceReservation;',cleanup);
  const ending=cleanup.cleanup(), sameEnding=cleanup.cleanup();
  assert.equal(deletes,1);assert.equal(cleanup.state.voiceReservation,'old-room');
  finishDelete();await Promise.all([ending,sameEnding]);
  assert.equal(deletes,2);assert.equal(cleanup.state.voiceReservation,null);
  cleanup.state.voiceReservation='retry-room';cleanup.fetch=async()=>{throw Error('Network');};
  await assert.rejects(cleanup.cleanup(),/Network/);
  assert.equal(cleanup.state.voiceReservation,'retry-room');
  cleanup.fetch=async()=>({ok:true,json:async()=>({released:true})});
  await cleanup.cleanup();assert.equal(cleanup.state.voiceReservation,null);
  // A token arriving after immediate hangup is cleaned up, never connected/restored.
  const lateToken={state:{callActive:false},window:{LivekitClient:{},pgAccount:{}},AbortSignal,testContext:{},
    fetch:async()=>({ok:true,json:async()=>({room_name:'late-room',access_token:'test-access'})}),
    cancelVoiceReservation:async()=>{lateToken.cancelled=lateToken.state.voiceReservation;lateToken.state.voiceReservation=null;}};
  vm.createContext(lateToken);
  const tokenStart=section('  async function startLiveKitCall({ name, phone })',"    console.log('🚀 [LiveKit]");
  vm.runInContext(tokenStart+'\n}\nglobalThis.start=startLiveKitCall;',lateToken);
  await lateToken.start({name:'Test',phone:'0900000000'});
  assert.equal(lateToken.cancelled,'late-room');assert.equal(lateToken.state.voiceReservation,null);
  console.log('PASS: single submit, preparation errors, invalid form, microphone allowed/denied/missing, late permission cleanup');
})().catch(e=>{console.error(e);process.exitCode=1;});
