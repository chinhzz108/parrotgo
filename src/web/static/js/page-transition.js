/* Presentation only: the destination retains ownership of auth and call setup. */
(() => {
  'use strict';
  const marker = '#parrotgo-arrive';
  const arrivalKey = 'pg-transition';
  const incoming = location.hash === marker || new URL(location.href).searchParams.get(arrivalKey) === 'arrive';
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let overlay, car, busy = false, position;
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const brand = () => document.querySelector('.site-header .brand img, .app-topbar .app-brand img');
  function clear() {
    overlay?.remove();
    overlay = null;
    document.documentElement.classList.remove('pg-transition-enter');
    document.documentElement.classList.remove('pg-transition-active');
    busy = false;
  }
  function create(centered) {
    overlay = document.createElement('div');
    overlay.className = 'pg-transition';
    overlay.setAttribute('role', 'status');
    overlay.setAttribute('aria-label', 'Đang chuyển trang ParrotGo');
    car = document.createElement('div');
    car.className = 'pg-transition-car';
    const img = document.createElement('img');
    img.src = '/static/images/parrotgo-logo.svg';
    img.alt = '';
    car.append(img);
    const road = document.createElement('div');
    road.className = 'pg-transition-road';
    overlay.append(car, road);
    // A root-level layer avoids body flex/grid/transform containing blocks.
    document.documentElement.append(overlay);
    document.documentElement.classList.add('pg-transition-active');
    place(centered ? center() : inLayer(brand().getBoundingClientRect()));
    if (centered) overlay.classList.add('is-visible', 'is-running');
  }
  function inLayer(rect) {
    const layer = overlay.getBoundingClientRect();
    return {left:rect.left - layer.left, top:rect.top - layer.top, width:rect.width};
  }
  function center() {
    const layer = overlay.getBoundingClientRect();
    return {left:(layer.width - 112) / 2, top:(layer.height - 112) / 2, width:112};
  }
  const transform = rect => `translate3d(${rect.left}px, ${rect.top}px, 0) scale(${rect.width / 112})`;
  function place(rect) {
    position = {...rect};
    car.style.transform = transform(rect);
  }
  async function move(rect) {
    if (reduced) { place(rect); return; }
    const animation = car.animate([
      {transform:transform(position)},
      {transform:transform(rect)}
    ], {duration:650,easing:'cubic-bezier(.65,0,.25,1)',fill:'forwards'});
    await animation.finished;
    place(rect);
    animation.cancel();
  }
  if (incoming) {
    document.documentElement.classList.add('pg-transition-enter');
    // Fail open if an external script or resource never finishes loading.
    setTimeout(clear, 6000);
    document.addEventListener('DOMContentLoaded', async () => {
      try {
        const cleanUrl = new URL(location.href);
        cleanUrl.searchParams.delete(arrivalKey);
        if (cleanUrl.hash === marker) cleanUrl.hash = '';
        history.replaceState(history.state, '', cleanUrl.pathname + cleanUrl.search + cleanUrl.hash);
        // Do not let CSS smooth scrolling move the destination while measuring it.
        window.scrollTo({top:0, left:0, behavior:'instant'});
        create(true);
        await Promise.race([document.fonts.ready, sleep(1200)]);
        await sleep(reduced ? 0 : 450);
        if (!overlay) return;
        overlay.classList.remove('is-running');
        document.documentElement.classList.remove('pg-transition-enter');
        const target = brand();
        if (target) await move(inLayer(target.getBoundingClientRect()));
        overlay?.classList.remove('is-visible');
        await sleep(reduced ? 0 : 480);
        if (cleanUrl.hash) {
          const section = document.getElementById(decodeURIComponent(cleanUrl.hash.slice(1)));
          section?.scrollIntoView({behavior: reduced ? 'instant' : 'smooth'});
        }
      } finally { clear(); }
    }, {once:true});
  }
  document.addEventListener('click', async event => {
    const link = event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || link.download || (link.target && link.target !== '_self')) return;
    const url = new URL(link.href, location.href);
    const local = ['localhost', '127.0.0.1'].includes(location.hostname);
    const toCall = document.querySelector('.site-header') && url.hostname === 'call.parrotgo.me' && url.pathname === '/';
    const toLanding = document.querySelector('.app-topbar') && url.hostname === 'c4-app-t016.parrotgo.me' && ['/', '/gioi-thieu'].includes(url.pathname);
    if (!toCall && !toLanding) return;
    if (!brand() || !Element.prototype.animate) return;
    event.preventDefault();
    if (busy) return;
    busy = true;
    if (local) {
      url.protocol = location.protocol;
      url.host = location.host;
      url.pathname = toCall ? '/' : '/gioi-thieu';
    }
    url.searchParams.set(arrivalKey, 'arrive');
    try {
      create(false);
      overlay.getBoundingClientRect();
      overlay.classList.add('is-visible');
      await move(center());
      overlay.classList.add('is-running');
      await sleep(reduced ? 0 : 240);
      location.assign(url.href);
    } catch (_) { clear(); location.assign(url.href); }
  });
  addEventListener('pageshow', event => { if (event.persisted) clear(); });
})();
