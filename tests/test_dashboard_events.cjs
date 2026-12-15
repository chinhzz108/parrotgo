const fs = require('node:fs');
const assert = require('node:assert/strict');
const source = fs.readFileSync('src/web/static/js/dashboard.js', 'utf8');
const guardCode = source.match(/  function guard\(fn\) \{[\s\S]*?\n  \}/)[0];
const messages = [];
const guard = new Function('message', guardCode + '; return guard;')(text => messages.push(text));
(async () => {
  const event = {data: JSON.stringify({topic:'handoff.requested',call_id:'fixture'})};
  let parsed;
  await guard(async e => {parsed = JSON.parse(e.data);})(event);
  assert.equal(parsed.call_id, 'fixture');
  await guard(async () => {throw new Error('expected failure');})(event);
  assert.deepEqual(messages, ['expected failure']);
  let invoked = false;
  await guard(async () => {invoked = true;})();
  assert.ok(invoked);
  const closeCode = source.match(/  function closeDetail\(\) \{[\s\S]*?\n  \}/)[0];
  const detail = {hidden:false};
  const row = {classList:{remove:name => assert.equal(name,'is-open')},setAttribute:(name,value) => assert.deepEqual([name,value],['aria-pressed','false'])};
  const monitorSelections = [];
  const close = new Function('$','document','clearTimeout','window', `
    let current = {call_id:'finished'}, token = 'claim', dirty = true, selectionVersion = 3, saveTimer = 9;
    ${closeCode}
    closeDetail();
    return {current,token,dirty,selectionVersion};
  `)(() => detail, {querySelectorAll:() => [row]}, timer => assert.equal(timer,9), {pgAdminSelect:value=>monitorSelections.push(value)});
  assert.deepEqual(monitorSelections,[null]);
  assert.deepEqual(close, {current:null,token:'',dirty:false,selectionVersion:4});
  assert.equal(detail.hidden,true);
  const revealCode = source.match(/  function revealDetail\(refresh\) \{[\s\S]*?\n  \}/)[0];
  const navigation = [];
  const viewport = {matchMedia:() => ({matches:false})};
  const reveal = new Function('$','window', revealCode + '; return revealDetail;')(id => ({
    scrollIntoView:options => navigation.push([id,'scroll',options]),
    focus:options => navigation.push([id,'focus',options]),
  }),viewport);
  reveal(false);
  assert.deepEqual(navigation, [['detail','scroll',{block:'start'}],['call-title','focus',{preventScroll:true}]]);
  reveal(true);
  assert.equal(navigation.length,2);
  viewport.matchMedia = () => ({matches:true});
  reveal(false);
  assert.deepEqual(navigation[2],['call-title','focus',{preventScroll:true}]);
  assert.equal(navigation.length,3,'desktop detail selection does not scroll the workspace');
  console.log('7 passed: SSE event forwarding, error handling, no-argument handlers, detail cleanup, hidden detail, manual detail navigation, no scrolling on realtime');
})().catch(error => {console.error(error); process.exitCode = 1;});
