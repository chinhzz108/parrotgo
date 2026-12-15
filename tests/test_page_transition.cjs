const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/web/static/js/page-transition.js', 'utf8');
function setup(page, {reduced = true, width = 390, height = 664, offsetLeft = 0, offsetTop = 0} = {}) {
  const listeners = {}, assigned = [], animations = [], rootChildren = [], replacements = [], scrolls = [];
  const classes = () => ({add(){}, remove(){}});
  const element = () => ({style:{}, classList:classes(), setAttribute(){}, append(){}, remove(){},
    getBoundingClientRect() {
      if (this.className === 'pg-transition-car') throw Error('Do not mix animated client rects with layer coordinates');
      return this.className === 'pg-transition' ? {left:offsetLeft, top:offsetTop, width, height} : {left:24,top:18,width:32,height:32};
    },
    animate(frames, options) {
      const record = {frames, options, element:this}; animations.push(record);
      return {finished:Promise.resolve(), cancel(){record.committed = record.element.style.transform;}};
    }
  });
  const location = new URL(page);
  location.assign = url => assigned.push(url);
  const landing = page.includes('gioi-thieu') || page.includes('c4-app');
  const document = {
    documentElement:{classList:classes(), append:node=>rootChildren.push(node)},
    body:{append(){throw Error('Overlay must not inherit body layout');}}, fonts:{ready:Promise.resolve()},
    createElement:element, getElementById:()=>({scrollIntoView:options=>scrolls.push(options)}),
    addEventListener:(name, callback) => listeners[name] = callback,
    querySelector: selector => selector.includes('img') ? element() :
      selector === '.site-header' ? (landing ? element() : null) :
      selector === '.app-topbar' ? (!landing ? element() : null) : null
  };
  vm.runInNewContext(source, {location, document, URL, Element:{prototype:{animate(){}}},
    history:{state:null,replaceState:(_,unused,url)=>replacements.push(url)},
    window:{scrollTo:options=>scrolls.push(options)}, matchMedia:()=>({matches:reduced}),
    // Intentionally different from the visible layer: mobile browser chrome.
    innerWidth:980, innerHeight:900,
    setTimeout: (fn, ms)=>{if(ms<6000) fn();}, addEventListener(){}});
  async function click(href, options = {}) {
    let prevented = false;
    const link = {href, target:options.target || '', download:''};
    const {target, ...eventOptions} = options;
    await listeners.click({target:{closest:()=>link}, button:0, preventDefault(){prevented=true;}, ...eventOptions});
    return {prevented, assigned};
  }
  return {click, listeners, animations, rootChildren, replacements, scrolls};
}
(async () => {
  let result = await setup('https://c4-app-t016.parrotgo.me/').click('https://call.parrotgo.me/');
  assert.equal(new URL(result.assigned[0]).searchParams.get('pg-transition'), 'arrive');
  result = await setup('https://call.parrotgo.me/').click('https://c4-app-t016.parrotgo.me/#cach-su-dung');
  assert.equal(result.prevented, true);
  assert.equal(new URL(result.assigned[0]).hash, '#cach-su-dung');
  result = await setup('http://localhost:8000/').click('https://c4-app-t016.parrotgo.me/');
  assert.equal(new URL(result.assigned[0]).pathname, '/gioi-thieu');
  assert.equal(new URL(result.assigned[0]).host, 'localhost:8000');
  result = await setup('http://localhost:8000/gioi-thieu').click('https://call.parrotgo.me/');
  assert.equal(new URL(result.assigned[0]).pathname, '/');
  for (const options of [{ctrlKey:true}, {target:'_blank'}]) {
    result = await setup('https://call.parrotgo.me/').click('https://c4-app-t016.parrotgo.me/', options);
    assert.equal(result.prevented, false);
  }
  result = await setup('https://call.parrotgo.me/').click('https://example.com/');
  assert.equal(result.prevented, false);
  console.log('7 transition routing checks passed');
  for (const [width,height] of [[390,664],[390,844],[844,390]]) {
    const motion = setup('https://c4-app-t016.parrotgo.me/', {reduced:false,width,height,offsetLeft:5,offsetTop:7});
    await motion.click('https://call.parrotgo.me/');
    const animation = motion.animations[0];
    assert.equal(animation.frames[0].transform, `translate3d(19px, 11px, 0) scale(${32/112})`);
    assert.equal(animation.frames[1].transform, `translate3d(${(width-112)/2}px, ${(height-112)/2}px, 0) scale(1)`);
    assert.equal(animation.committed, animation.frames[1].transform);
    assert.deepEqual(Object.keys(animation.frames[0]), ['transform']);
    assert.equal(motion.rootChildren.length, 1);
  }
  const arrival = setup('https://c4-app-t016.parrotgo.me/?pg-transition=arrive#cach-su-dung', {reduced:false});
  await arrival.listeners.DOMContentLoaded();
  assert.equal(arrival.replacements[0], '/#cach-su-dung');
  assert.equal(arrival.scrolls[0].behavior, 'instant');
  assert.equal(arrival.animations[0].frames[0].transform, 'translate3d(139px, 276px, 0) scale(1)');
  assert.equal(arrival.animations[0].frames[1].transform, `translate3d(24px, 18px, 0) scale(${32/112})`);
  assert.equal(arrival.animations[0].committed, arrival.animations[0].frames[1].transform);
  console.log('4 mobile geometry/arrival checks passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
