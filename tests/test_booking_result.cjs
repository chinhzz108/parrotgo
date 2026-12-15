const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const nodes = new Map();
function element(id) {
  if (!nodes.has(id)) nodes.set(id, {hidden:true, textContent:'', style:{},
    classList:{toggle(){},remove(){},add(){}}, remove(){}, addEventListener(){},
    pause(){}, load(){}, removeAttribute(){}});
  return nodes.get(id);
}
const context = {
  document:{getElementById:element, querySelectorAll:()=>[], querySelector:()=>null, addEventListener(){}},
  window:{addEventListener(){}}, location:{search:''}, URLSearchParams,
  setTimeout:fn=>fn(), clearTimeout(){}, clearInterval(){}, fetch:async()=>({ok:true}),
};
const source = fs.readFileSync('src/web/static/js/app.js','utf8').replace(/\}\)\(\);\s*$/, 'globalThis.test = {state, els, saveBookingResult, endCall};})();');
vm.runInNewContext(source,context);
const {state, els, saveBookingResult, endCall} = context.test;
assert.equal(saveBookingResult({booking_status:'confirming',booking_id:'invented'}),false);
assert.equal(saveBookingResult({booking_status:'booked'}),false);
// The internal UUID alone is never accepted or shown as the customer's booking code.
assert.equal(saveBookingResult({booking_status:'booked',booking_id:'synthetic-id'}),false);
assert.equal(saveBookingResult({booking_status:'booked',booking_reference:'synthetic-id'}),false);
state.callActive=true;
saveBookingResult({booking_status:'booked',booking_id:'synthetic-id',booking_reference:'PG-0123456789AB',text:'Đã lưu <script>synthetic</script>'});
assert.equal(element('booking-result-text').textContent,'Đã lưu <script>synthetic</script>');
endCall();
assert.equal(state.callActive,false);
assert.equal(element('booking-result').hidden,false);
assert.equal(element('booking-result-id').textContent,'PG-0123456789AB');
assert.equal(JSON.stringify(state.bookingResult).includes('synthetic-id'),false);
assert.equal(els.screenSetup.style.display,'none');
assert.equal(els.screenActiveCall.style.display,'none');
state.bookingResult=null;
endCall();
assert.equal(els.screenSetup.style.display,'flex');
console.log('Committed result survives disconnect; uncommitted/missing IDs never imply success.');
