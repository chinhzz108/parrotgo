/* Presentation only: no auth, microphone, network requests or session creation.
   Shared by the landing page, the customer app and the operator dashboard; every landing module below
   runs only when its own markup is present. */
(() => {
  const visibility = () => document.documentElement.classList.toggle('page-hidden', document.hidden);
  document.addEventListener('visibilitychange', visibility);
  visibility();
})();

// Landing interactions, namespaced in one scope. Static markup is complete; these only enhance it.
(() => {
  const root = document.documentElement;
  const reduced = () => !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const $$ = (sel, scope) => [...(scope || document).querySelectorAll(sel)];

  // Mobile menu disclosure.
  (() => {
    const toggle = document.querySelector('.menu-toggle');
    const nav = toggle && document.getElementById(toggle.getAttribute('aria-controls'));
    if (!nav) return;
    root.classList.add('js-nav');
    const set = open => {
      toggle.setAttribute('aria-expanded', String(open));
      nav.classList.toggle('is-open', open);
    };
    toggle.addEventListener('click', () => set(toggle.getAttribute('aria-expanded') !== 'true'));
    nav.addEventListener('click', event => { if (event.target.closest('a')) set(false); });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') { set(false); toggle.focus(); }
    });
  })();

  // Reading progress bar (passive scroll, one frame per update).
  (() => {
    const bar = document.querySelector('.read-progress i');
    if (!bar) return;
    let queued = false;
    const update = () => {
      queued = false;
      const max = root.scrollHeight - window.innerHeight;
      bar.style.setProperty('--progress', max > 0 ? Math.min(1, window.scrollY / max).toFixed(4) : '0');
    };
    window.addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(update); } }, {passive: true});
    update();
  })();

  // One-time section reveals. Content is fully visible without JavaScript or with reduced motion.
  (() => {
    const sections = $$('[data-reveal]').filter(el => el.dataset.reveal);
    if (!sections.length || !window.IntersectionObserver || reduced()) return;
    root.classList.add('js-motion');
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-revealed');
        observer.unobserve(entry.target);
      });
    }, {threshold: 0, rootMargin: '0px 0px -8% 0px'});  // threshold 0: very tall sections still reveal
    sections.forEach(section => observer.observe(section));
  })();

  // Count-up for figures; always ends on the exact text that is in the markup.
  (() => {
    const items = $$('[data-count]');
    if (!items.length || !window.IntersectionObserver || reduced()) return;
    const format = (value, el) => {
      const decimals = Number(el.dataset.decimals || 0);
      const text = value.toLocaleString('vi-VN', {minimumFractionDigits: decimals, maximumFractionDigits: decimals, useGrouping: el.dataset.group === '1'});
      return text + (el.dataset.suffix || '');
    };
    const run = el => {
      const final = el.textContent, target = Number(el.dataset.count), start = performance.now(), dur = 1400;
      const frame = now => {
        const t = Math.min(1, (now - start) / dur);
        if (t >= 1) { el.textContent = final; return; }
        el.textContent = format(target * (1 - Math.pow(1 - t, 3)), el);
        requestAnimationFrame(frame);
      };
      requestAnimationFrame(frame);
    };
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        observer.unobserve(entry.target);
        run(entry.target);
      });
    }, {threshold: 0.5});
    items.forEach(el => observer.observe(el));
  })();

  // Hero walkthrough: illustrative only; plays while visible, pausable and replayable.
  (() => {
    const demo = document.querySelector('[data-demo]');
    if (!demo) return;
    const items = $$('[data-step]', demo);
    const status = demo.querySelector('[data-demo-status]');
    const toggle = demo.querySelector('[data-demo-toggle]');
    const replay = demo.querySelector('[data-demo-replay]');
    const progress = demo.querySelector('.demo-progress i');
    const LAST = 6;
    const labels = ['Đang nghe…', 'Đang hiểu yêu cầu…', 'Đang hỏi thêm thông tin…', 'Đang kiểm tra địa chỉ…', 'Đang xác nhận lại…', 'Khách đã xác nhận', 'Đã lưu yêu cầu'];
    let step = LAST, timer = null, paused = false, visible = false;
    const render = () => {
      items.forEach(el => el.classList.toggle('is-pending', Number(el.dataset.step) > step));
      if (status) status.textContent = labels[step];
      if (progress) progress.style.setProperty('--demo', String(step / LAST));
    };
    const stop = () => { clearTimeout(timer); timer = null; };
    const schedule = () => {
      stop();
      if (paused || !visible || document.hidden || step >= LAST) return;
      timer = setTimeout(() => { step += 1; render(); schedule(); }, step === 0 ? 700 : 1500);
    };
    const setPaused = value => {
      paused = value;
      if (toggle) { toggle.setAttribute('aria-pressed', String(paused)); toggle.textContent = paused ? 'Tiếp tục' : 'Tạm dừng'; }
      schedule();
    };
    if (toggle) toggle.addEventListener('click', () => setPaused(!paused));
    if (replay) replay.addEventListener('click', () => { step = 0; render(); setPaused(false); });
    document.addEventListener('visibilitychange', schedule);
    if (reduced() || !window.IntersectionObserver) { render(); return; }  // final state, no autoplay
    step = 0;
    render();
    new IntersectionObserver(entries => {
      visible = entries[entries.length - 1].isIntersecting;
      schedule();
    }, {threshold: 0.35}).observe(demo);
  })();

  // Scroll storytelling: native scrolling; the step nearest the viewport centre drives the sticky visual.
  (() => {
    const story = document.querySelector('[data-story]');
    const visual = story && story.querySelector('[data-story-visual]');
    if (!visual || !window.IntersectionObserver) return;
    const steps = $$('[data-story-step]', story);
    const count = visual.querySelector('[data-story-count]');
    const bar = visual.querySelector('[data-story-bar]');
    const total = steps.length;
    const pad = n => String(n).padStart(2, '0');
    const activate = n => {
      visual.dataset.active = String(n);
      steps.forEach(el => el.classList.toggle('is-active', Number(el.dataset.storyStep) === n));
      if (count) count.textContent = `${pad(n)} / ${pad(total)}`;
      if (bar) bar.style.transform = `scaleX(${n / total})`;
    };
    root.classList.add('js-story');
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => { if (entry.isIntersecting) activate(Number(entry.target.dataset.storyStep)); });
    }, {rootMargin: '-45% 0px -45% 0px'});
    steps.forEach(el => observer.observe(el));
    activate(Number(visual.dataset.active) || 1);
  })();

  // WAI-ARIA tabs (perspectives and capability explorer): arrows, Home, End; manual selection.
  $$('[data-persp], [data-explorer]').forEach(shell => {
    const tabs = $$('[role="tab"]', shell);
    const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
    if (!tabs.length || panels.some(p => !p)) return;
    const select = (index, focus) => {
      tabs.forEach((tab, i) => {
        const on = i === index;
        tab.setAttribute('aria-selected', String(on));
        tab.tabIndex = on ? 0 : -1;
        panels[i].hidden = !on;
        panels[i].classList.toggle('is-entering', on);
      });
      if (focus) tabs[index].focus();
    };
    tabs.forEach((tab, i) => {
      tab.addEventListener('click', () => select(i, false));
      tab.addEventListener('keydown', event => {
        const last = tabs.length - 1, prev = i === 0 ? last : i - 1, next = i === last ? 0 : i + 1;
        const to = {ArrowRight: next, ArrowDown: next, ArrowLeft: prev, ArrowUp: prev, Home: 0, End: last}[event.key];
        if (to === undefined) return;
        event.preventDefault();
        select(to, true);
      });
    });
  });

  // Operator console: choose a sample task to see its detail.
  (() => {
    const shell = document.querySelector('[data-console]');
    if (!shell) return;
    const buttons = $$('[data-task]', shell);
    const details = $$('[data-detail]', shell);
    const show = id => {
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.task === id)));
      details.forEach(d => { const on = d.dataset.detail === id; d.hidden = !on; d.classList.toggle('is-entering', on); });
    };
    buttons.forEach(b => b.addEventListener('click', () => show(b.dataset.task)));
  })();

  // Architecture: select a component; highlight the main path up to it.
  (() => {
    const shell = document.querySelector('[data-arch]');
    if (!shell) return;
    const nodes = $$('[data-node]', shell);
    const infos = $$('[data-info]', shell);
    const path = $$('.arch-path [data-node]', shell).map(n => n.dataset.node);
    const joins = {maps: 'langgraph', rag: 'langgraph', auth: 'fastapi'};
    const show = id => {
      nodes.forEach(n => n.setAttribute('aria-pressed', String(n.dataset.node === id)));
      infos.forEach(i => { const on = i.dataset.info === id; i.hidden = !on; i.classList.toggle('is-entering', on); });
      const reach = path.indexOf(joins[id] || id);
      $$('.arch-path li', shell).forEach((li, i) => li.classList.toggle('on-path', reach >= 0 && i <= reach));
    };
    nodes.forEach(n => n.addEventListener('click', () => show(n.dataset.node)));
    const current = nodes.find(n => n.getAttribute('aria-pressed') === 'true');
    if (current) show(current.dataset.node);
  })();
})();
