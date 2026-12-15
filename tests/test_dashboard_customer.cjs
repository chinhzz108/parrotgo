const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
class Element {
  constructor() { this.children=[]; this.style={}; this.dataset={}; this.textContent=''; }
  get nextElementSibling() { return this.parentNode?.children[this.parentNode.children.indexOf(this)+1]; }
  remove() { if (this.parentNode) this.parentNode.children.splice(this.parentNode.children.indexOf(this),1); }
  append(...nodes) { for (const n of nodes) {n.remove(); n.parentNode=this; this.children.push(n);} }
  insertBefore(node, anchor) {node.remove(); node.parentNode=this; this.children.splice(this.children.indexOf(anchor),0,node);}
  replaceChildren(...nodes) {this.children=[]; this.append(...nodes);}
}
const panel=new Element(), setup=new Element(), active=new Element(), footer=new Element(), actions=new Element(), supportAnchor=new Element();
setup.append(footer); active.append(actions,supportAnchor,panel); active.style.display='none';
active.querySelector=() => actions;
const elements={'dashboard-customer':panel,'screen-active-call':active,'setup-support-anchor':footer,'active-support-anchor':supportAnchor};
let observe, snapshot={lifecycle:'ended', request:{status:'callback'}, invite:{invite_id:'one'}};
const context={
  document:{getElementById:id => elements[id],createElement:() => new Element()},
  window:{addEventListener(){},dispatchEvent(){}},
  MutationObserver:class {constructor(fn){observe=fn;} observe(){}},
  localStorage:{}, CustomEvent:class {}, setInterval(){},
  fetch:async () => ({ok:true,json:async () => snapshot}),
};
let source=fs.readFileSync('src/web/static/js/dashboard_customer.js','utf8');
source=source.replace(/\}\)\(\);\s*$/, 'globalThis.test={readStatus};})();');
vm.runInNewContext(source,context);
(async () => {
  assert.equal(panel.parentNode,setup,'callback panel stays inside setup frame');
  active.style.display='flex'; observe();
  assert.equal(panel.parentNode,active,'panel moves into active frame');
  assert.ok(active.children.indexOf(panel) > active.children.indexOf(actions),'support follows call controls');
  active.style.display='none'; observe();
  assert.equal(panel.parentNode,setup,'panel remains visible after hanging up');
  await context.test.readStatus();
  const controls=panel.children[1], firstButton=controls.children[0];
  assert.equal(controls.children.length,3,'cancel, accept, decline callback');
  assert.equal(panel.hidden,false,'pending callback remains visible');
  await context.test.readStatus();
  assert.equal(controls.children[0],firstButton,'heartbeat preserves focused controls');
  assert.equal(panel.children[0].textContent.split('Có lời mời gọi lại').length,2,'invitation message occurs once');
  snapshot={lifecycle:'ended',request:{status:'closed'}};
  await context.test.readStatus();
  assert.equal(controls.children.length,0,'cancel action disappears when callback request closes');
  assert.equal(panel.hidden,true,'ended call without actions stays hidden');
  snapshot={lifecycle:'bot',request:null};
  await context.test.readStatus();
  assert.equal(controls.children.length,1);
  assert.equal(panel.hidden,false,'active support remains visible');
  assert.equal(controls.children[0].textContent,'Cần tổng đài viên hỗ trợ?');
  assert.equal(panel.children[0].textContent,'','bot support only displays the secondary action');
  console.log('14 passed: placement, callback visibility, stable controls, closed request hidden, active support visible');
})().catch(e => {console.error(e);process.exitCode=1;});
