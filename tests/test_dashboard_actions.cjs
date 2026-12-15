const fs = require('node:fs');
const assert = require('node:assert/strict');
const source = fs.readFileSync('src/web/static/js/dashboard.js','utf8');
// Exercise the same action presentation code used after every detail refresh.
const presentation = source.slice(source.indexOf('    const owned = c.owner_email'), source.indexOf('    if (owned && !token'));
function view(call, paused = false) {
  const nodes = new Map();
  const $ = id => { if (!nodes.has(id)) nodes.set(id, {}); return nodes.get(id); };
  const inputs = [];
  const field = name => { const node = $(name); inputs.push(node); return node; };
  field('pickup_now').checked = true;
  new Function('c','email','device','paused','$','field','form',presentation)(
    call,'operator@example.test','device-one',paused,$,field,{elements:inputs});
  return $;
}
const base = {owner_email:'operator@example.test',owner_device:'device-one',booking_status:'collecting'};
const waiting = view({...base,lifecycle:'waiting'});
assert.equal(waiting('claim').hidden,false);
assert.equal(waiting('finish').hidden,true);
const active = view({...base,lifecycle:'operator'});
assert.equal(active('finish').hidden,false);
assert.equal(active('operator-text-form').hidden,false);
assert.equal(active('confirm-booking').hidden,false);
assert.equal(active('modify-booking').hidden,true);
const booked = view({...base,lifecycle:'operator',booking_status:'booked'});
assert.equal(booked('confirm-booking').hidden,true);
assert.equal(booked('modify-booking').hidden,false);
assert.equal(booked('cancel-booking').hidden,false);
const foreign = view({...base,lifecycle:'operator',owner_device:'other'});
assert.equal(foreign('transfer').hidden,false);
assert.equal(foreign('finish').hidden,true);
assert.equal(foreign('operator-text-form').hidden,true);
const callback = view({...base,lifecycle:'ended',request:{status:'callback'}});
assert.equal(callback('invite').hidden,false);
assert.equal(callback('close-request').hidden,false);
assert.equal(view({...base,lifecycle:'waiting'},true)('claim').hidden,true);
console.log('5 groups passed: waiting, owned operator, booked actions, other device, callback and pause');
