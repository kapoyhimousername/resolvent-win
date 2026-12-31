/* report.js: what needs a script. Without it the page shows and prints everything. */
(function () {
  var d = document, root = d.documentElement, calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
  function $(q, el) { return Array.prototype.slice.call((el || d).querySelectorAll(q)); }
  // theme: follows the browser until a click chooses
  var KEY = 'resolvent-report-theme', sys = matchMedia('(prefers-color-scheme:dark)');
  function saved() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  sys.addEventListener('change', function () { if (!saved()) root.dataset.theme = sys.matches ? 'dark' : 'light'; });
  $('.theme').forEach(function (tb) { tb.addEventListener('click', function () {
    var t = root.dataset.theme === 'dark' ? 'light' : 'dark';
    function set() { root.dataset.theme = t; }
    if (d.startViewTransition && !calm) d.startViewTransition(set); else set();
    try { localStorage.setItem(KEY, t); } catch (e) { /* the choice lasts until the page closes */ }
  }); });
  // the three views: one shows at a time, chosen by the address (#domains opens Charts at that section)
  root.classList.add('js');
  var views = $('.view'), at = -1, side = d.querySelector('.side nav'), pill = d.querySelector('.pill');
  function openView(id) {
    var i = views.findIndex(function (v) { return v.id === id || (id && v.querySelector('#' + CSS.escape(id))); });
    if (i < 0) i = 0;
    if (i !== at) {
      if (at >= 0) { root.classList.add('moved'); root.style.setProperty('--dir', i > at ? 1 : -1); }
      at = i;
      views.forEach(function (v, k) { v.classList.toggle('on', k === i); });
      $('[data-view]').forEach(function (e) { if (!e.classList.contains('view')) { var on = e.dataset.view === views[i].dataset.view; e.classList.toggle('on', on); if (e.tagName === 'A') e.setAttribute('aria-current', on); } });
      secs = $('section[id]', views[i]); cur = null;
    }
    return views[i].id !== id && d.getElementById(id);
  }
  function go(id, jump) {
    var section = openView(id);
    if (section && section !== secs[0]) section.scrollIntoView({behavior: jump || calm ? 'auto' : 'smooth'}); else scrollTo({top: 0, behavior: 'auto'});
    requestAnimationFrame(onScroll);
  }
  addEventListener('hashchange', function () { go(decodeURIComponent(location.hash.slice(1))); });
  // a press on the place where the page already is still goes there
  $('a[href^="#"]').forEach(function (a) { a.addEventListener('click', function (e) { if (a.hash === location.hash) { e.preventDefault(); go(a.hash.slice(1)); } }); });
  function mark(link) {
    if (!pill || !link || !link.offsetHeight) return;
    pill.style.setProperty('--py', link.getBoundingClientRect().top - side.getBoundingClientRect().top + 'px');
    pill.style.setProperty('--ph', link.offsetHeight + 'px'); pill.classList.add('set');
  }
  // entrances
  if (!calm && 'IntersectionObserver' in window) {
    $('.chart path').forEach(function (p) { p.setAttribute('pathLength', 1); });
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { io.unobserve(e.target); e.target.classList.add('in'); count(e.target); done(e.target); } });
    }, {rootMargin: '0px 0px -6% 0px'});
    $('.rise').forEach(function (e) { io.observe(e); });
  } else root.classList.remove('go');
  function done(el) { setTimeout(function () { el.classList.remove('rise', 'in'); $('.chart path', el).forEach(function (p) { p.removeAttribute('pathLength'); }); }, 1700); }
  function count(el) {
    $('[data-n]', el).forEach(function (n) {
      n.dataset.end = n.textContent;
      var to = +n.dataset.n, dec = +n.dataset.dec || 0, t0 = performance.now(), node = n.firstChild, end = node.nodeValue;
      (function step(t) {
        var k = Math.min(1, (t - t0) / 800); k = 1 - Math.pow(1 - k, 3);
        if (n.dataset.end === '') return;
        node.nodeValue = k < 1 ? (to * k).toFixed(dec) : end;
        if (k < 1) requestAnimationFrame(step);
      })(t0);
    });
  }
  // floating bar: full near the top and after a scroll up, a pill after a scroll down, hidden on a fast scroll
  var bar = d.querySelector('.bar'), secs = secs || [], links = $('.grp a:not(.vw)'), label = d.getElementById('here'), ring = d.querySelector('.ring');
  var last = scrollY, turn = last, tick = false, tPrev = 0, cur = null, mode = '';
  function setMode(m) { if (m !== mode) { mode = m; bar.classList.toggle('small', m !== 'full'); bar.classList.toggle('hide', m === 'hide'); } }
  function onScroll(now) {
    tick = false;
    var y = scrollY, max = root.scrollHeight - innerHeight, dy = y - last, v = dy / Math.max(8, now - tPrev);
    if (dy > 0 && turn > last) turn = last; if (dy < 0 && turn < last) turn = last;
    if (y < 80 || turn - y > 24) setMode('full');
    else if (v > 2.6 && y < max - 200 && !bar.contains(d.activeElement)) setMode('hide');
    else if (y - turn > 8 && (mode !== 'hide' || v < .2)) setMode('small');
    last = y; tPrev = now;
    ring.style.setProperty('--p', max > 0 ? (y / max).toFixed(3) : 1);
    var here = secs[0]; secs.forEach(function (s) { if (s.getBoundingClientRect().top < innerHeight * .35) here = s; });
    if (max > 0 && y > max - 4) here = secs[secs.length - 1];
    if (here !== cur) { cur = here; links.forEach(function (a) { var on = !!here && a.hash === '#' + here.id; a.classList.toggle('on', on); if (on) { label.textContent = a.textContent; if (side && side.contains(a)) mark(a); } }); }
  }
  addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, {passive: true});
  requestAnimationFrame(onScroll);
  addEventListener('scrollend', function () { if (mode === 'hide') setMode('small'); });
  openView(decodeURIComponent(location.hash.slice(1)));
  if (location.hash) requestAnimationFrame(function () { go(decodeURIComponent(location.hash.slice(1)), true); });
  $('.sheet a').forEach(function (a) { a.addEventListener('click', function () { var s = d.querySelector('.sheet'); if (s.hidePopover) s.hidePopover(); }); });
  // tiles tilt a little toward the pointer
  if (!calm && matchMedia('(hover:hover)').matches) $('.lift').forEach(function (t) {
    t.addEventListener('pointermove', function (e) { var r = t.getBoundingClientRect(); t.style.setProperty('--ry', ((e.clientX - r.left) / r.width - .5) * 5 + 'deg'); t.style.setProperty('--rx', (.5 - (e.clientY - r.top) / r.height) * 5 + 'deg'); });
    t.addEventListener('pointerleave', function () { t.style.removeProperty('--rx'); t.style.removeProperty('--ry'); });
  });
  // one tooltip for every element with a title (the title itself stays for readers without a script)
  var tip = d.createElement('div'); tip.id = 'tip'; tip.setAttribute('role', 'tooltip'); d.body.appendChild(tip);
  $('[title]').forEach(function (e) { e.dataset.tip = e.title; if (!e.getAttribute('aria-label') && !e.textContent.trim()) e.setAttribute('aria-label', e.title); e.removeAttribute('title'); });
  function place(x, y) { var w = tip.offsetWidth, h = tip.offsetHeight; tip.style.transform = 'translate(' + Math.max(8, Math.min(innerWidth - w - 8, x - w / 2)) + 'px,' + (y - h - 14 < 8 ? y + 18 : y - h - 14) + 'px)'; }
  function show(text, x, y) { if (tip.textContent !== text) tip.textContent = text; tip.classList.add('on'); place(x, y); }
  function hide() { tip.classList.remove('on'); }
  d.addEventListener('pointermove', function (e) { if (e.pointerType !== 'mouse') return; var t = e.target.closest && e.target.closest('[data-tip]'); if (t) show(t.dataset.tip, e.clientX, e.clientY); else if (!e.target.closest || !e.target.closest('.chart')) hide(); });
  d.addEventListener('click', function (e) { var t = e.target.closest('[data-tip]'); if (t && !t.closest('th[data-k]')) show(t.dataset.tip, e.clientX, e.clientY); else hide(); });
  addEventListener('scroll', hide, {passive: true});
  d.addEventListener('focusin', function (e) { var t = e.target.closest('[data-tip]'); if (t && t.matches(':focus-visible')) { var r = t.getBoundingClientRect(); show(t.dataset.tip, r.left + r.width / 2, r.top); } else hide(); });
  // charts: a line follows the pointer and the tooltip lists every value there
  $('.chart[data-c]').forEach(function (svg) {
    var c = JSON.parse(svg.dataset.c), x = svg.querySelector('.x'), pts = $('.pt', svg);
    function move(e) {
      var r = svg.getBoundingClientRect(), vx = (e.clientX - r.left) / r.width * c.w, best = 0;
      c.x.forEach(function (p, i) { if (Math.abs(p - vx) < Math.abs(c.x[best] - vx)) best = i; });
      x.setAttribute('x1', c.x[best]); x.setAttribute('x2', c.x[best]); x.style.visibility = 'visible';
      var lines = [c.t[best]];
      c.s.forEach(function (s, k) { var v = s.v[best]; pts[k].style.visibility = v == null ? 'hidden' : 'visible'; if (v != null) { pts[k].setAttribute('cx', c.x[best]); pts[k].setAttribute('cy', s.y[best]); lines.push(s.n + ': ' + v + ' ms'); } });
      show(lines.join('\n'), e.clientX, r.top + 8);
    }
    svg.addEventListener('pointermove', move); svg.addEventListener('pointerdown', move);
    svg.addEventListener('pointerleave', function () { x.style.visibility = 'hidden'; pts.forEach(function (p) { p.style.visibility = 'hidden'; }); hide(); });
  });
  // protocol filter
  $('.pick').forEach(function (b) {
    var table = d.getElementById(b.dataset.for);
    b.addEventListener('click', function (ev) {
      var t = ev.target.closest('button'); if (!t) return;
      $('button', b).forEach(function (x) { x.classList.toggle('on', x === t); x.setAttribute('aria-pressed', x === t); });
      function set() { table.classList.toggle('few', !t.dataset.p && !!d.querySelector('.all[data-for=' + b.dataset.for + ']')); $('tbody tr', table).forEach(function (r) { r.hidden = !!t.dataset.p && r.dataset.proto !== t.dataset.p; }); }
      if (d.startViewTransition && !calm) d.startViewTransition(set); else set();
    });
  });
  // a long ranking shows its first servers until asked for all
  $('.all').forEach(function (b) {
    var table = d.getElementById(b.dataset.for); table.classList.add('few');
    b.addEventListener('click', function () { table.classList.remove('few'); b.remove(); });
  });
  // sorting
  $('table.sort').forEach(function (t) {
    $('th', t).forEach(function (th, i) {
      th.tabIndex = 0;
      function go() {
        var up = th.getAttribute('aria-sort') !== 'ascending', body = t.tBodies[0];
        $('th', t).forEach(function (x) { x.removeAttribute('aria-sort'); }); th.setAttribute('aria-sort', up ? 'ascending' : 'descending');
        $('tr', body).sort(function (a, b) {
          var x = a.cells[i].dataset.v, y = b.cells[i].dataset.v; if (x === y) return 0; if (x === '') return 1; if (y === '') return -1;
          var c = isNaN(+x) || isNaN(+y) ? x.localeCompare(y) : x - y; return up ? c : -c;
        }).forEach(function (r) { body.appendChild(r); });
      }
      th.addEventListener('click', go); th.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    });
  });
  addEventListener('beforeprint', function () {
    views.forEach(function (v) { v.classList.add('on'); });
    root.classList.remove('go'); $('[data-end]').forEach(function (n) { n.textContent = n.dataset.end; n.dataset.end = ''; });
    $('details').forEach(function (x) { x.open = true; }); });
  addEventListener('afterprint', function () { views.forEach(function (v, k) { v.classList.toggle('on', k === at); }); });
})();
