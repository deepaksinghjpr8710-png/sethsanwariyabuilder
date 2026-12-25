/*
 * Seth Sanwariya Builders - home page: 3D plots, numbers and the list of areas.
 * Shows the first six listings. Block size follows the real plot size.
 */
SS.listings.then(function (all) {
  'use strict';
  var $ = SS.$, $$ = SS.$$, esc = SS.esc;
  var P = all.slice(0, 6);
  if (!P.length) return;

  var view = $('.view'), world = $('.world'), tag = $('.tag'), tabs = $('.tabs'), photos = $('.photos'), fold = $('.fold');
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- Building blocks ---------- */
  function el(cls, parent) { var e = document.createElement('div'); e.className = cls; parent.appendChild(e); return e; }
  function box(parent, x, y, z, w, h, d, colour, cls) {
    var g = el('g', parent);
    g.style.transform = 'translate3d(' + x + 'px,' + -y + 'px,' + z + 'px)';
    [[w, h, -h, 'translateZ(' + d / 2 + 'px)', 0], [w, h, -h, 'rotateY(180deg) translateZ(' + d / 2 + 'px)', 0],
      [d, h, -h, 'rotateY(90deg) translateZ(' + w / 2 + 'px)', 1], [d, h, -h, 'rotateY(-90deg) translateZ(' + w / 2 + 'px)', 1],
      [w, d, -d / 2, 'translateY(' + -h + 'px) rotateX(90deg)', 2]].forEach(function (f) {
      el('face' + (cls ? ' ' + cls + ' side' + f[4] : ''), g).style.cssText =
        'width:' + f[0] + 'px;height:' + f[1] + 'px;left:' + -f[0] / 2 + 'px;top:' + f[2] + 'px;transform:' + f[3] + ';background:' + colour[f[4]];
    });
  }
  var base = ['#0f3747', '#0b2d3b', '#1d5c69'], road = ['#2c7f80', '#2c7f80', '#2c7f80'], land = ['#a9b1b8', '#8f98a0', '#ccd2d6'];
  var wall = ['#e6e9ec', '#b9bcc2', '#fff'], roof = ['#cfd4d8', '#a9b1b8', '#e6e9ec'], bush = ['#256f74', '#164c5c', '#2c7f80'];

  box(world, 0, -14, 0, 660, 14, 470, base);
  box(world, 0, 0, 0, 630, 1, 4, road);
  var biggest = Math.max.apply(0, P.map(function (p) { return p.gaj; })) || 1;
  var tops = P.map(function (p, i) {
    var g = el('g', world), x = (i % 3 - 1) * 212, z = i < 3 ? -116 : 116;
    var u = Math.max(.5, Math.sqrt((p.gaj || biggest / 2) / biggest)), s = 186 * u, top = -108;
    g.setAttribute('data-plot', i);
    box(g, x, 0, z, s, 14, s, land, 'land');
    if (/commercial/i.test(p.type)) {
      box(g, x, 14, z, s * .66, 84, s * .6, wall); box(g, x, 98, z, s * .72, 7, s * .66, roof); box(g, x, 30, z + s * .34, s * .6, 6, s * .14, roof);
    } else if (i % 2 && /plot/i.test(p.type)) {
      [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (k) { box(g, x + k[0] * s * .43, 14, z + k[1] * s * .43, 6, 22, 6, wall); });
      box(g, x + s * .24, 14, z - s * .24, 26, 30, 26, bush); top = -20;
    } else {
      box(g, x - 16 * u, 14, z - 16 * u, 104 * u, 44, 96 * u, wall); box(g, x - 16 * u, 58, z - 16 * u, 116 * u, 6, 108 * u, roof);
      box(g, x - 34 * u, 64, z - 22 * u, 64 * u, 36, 70 * u, wall); box(g, x - 34 * u, 100, z - 22 * u, 76 * u, 6, 82 * u, roof);
      box(g, x + 66 * u, 14, z + 62 * u, 24, 28, 24, bush);
    }
    var m = el('g', g);
    m.style.transform = 'translate3d(' + x + 'px,' + top + 'px,' + z + 'px)';
    return m;
  });

  /* ---------- Turning, and the price label that follows the plot ---------- */
  var current = 0, turn = still ? -35 : -95, stopAt = 0;
  function place() {
    world.style.setProperty('--turn', turn + 'deg');
    var v = view.getBoundingClientRect(), m = tops[current].getBoundingClientRect();
    var x = m.left - v.left, y = m.top - v.top, w = tag.offsetWidth, h = tag.offsetHeight;
    var left = Math.max(12, Math.min(v.width - w - 12, x - w / 2)), top = Math.max(8, y - h - 46);
    tag.style.transform = 'translate(' + left + 'px,' + top + 'px)';
    tag.style.setProperty('--line-x', Math.max(10, Math.min(w - 10, x - left)) + 'px');
    tag.style.setProperty('--line-h', Math.max(0, y - top - h) + 'px');
  }
  function follow() { place(); if (performance.now() < stopAt) requestAnimationFrame(follow); else stopAt = 0; }
  function followFor(ms) { var idle = !stopAt; stopAt = performance.now() + ms; if (idle) follow(); }

  /* ---------- Page parts ---------- */
  tabs.innerHTML = P.map(function (p, i) { return '<button type="button" data-i="' + i + '">' + esc(p.area) + '</button>'; }).join('');
  photos.innerHTML = P.map(function (p) { return '<img src="' + esc(p.image) + '" alt="" loading="lazy">'; }).join('');
  fold.innerHTML = P.map(function (p, i) {
    return '<div><h3><button type="button" data-i="' + i + '" aria-controls="area' + i + '">' + esc(p.area) + '<span>' + esc(p.price) + '</span></button></h3>' +
      '<div class="fold-body" id="area' + i + '"><b>' + esc([SS.size(p), p.type].filter(Boolean).join(', ')) + '</b><p>' + esc(p.text) + '</p>' +
      '<div class="btns"><a class="btn" href="' + esc(SS.url(p)) + '">See details</a><a class="btn outline" data-wa="' + esc('Hello Seth Sanwariya Builders, I am interested in ' + p.title + ' (' + p.price + ').') + '">Ask on WhatsApp</a></div></div></div>';
  }).join('');
  SS.linkWhatsApp(fold);

  var gaj = all.map(function (p) { return p.gaj; }).filter(Boolean);
  var cheapest = all.reduce(function (a, b) { return b.lakh && b.lakh < a.lakh ? b : a; });
  var areas = all.map(function (p) { return p.area; }).filter(function (a, i, l) { return l.indexOf(a) === i; });
  $('.numbers').innerHTML = [
    ['properties', all.length], ['areas of Jaipur', areas.length],
    ['gaj', Math.min.apply(0, gaj) + ' to ' + Math.max.apply(0, gaj)], ['lowest price, in ' + cheapest.area, cheapest.price]
  ].map(function (r) { return '<div><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1]) + '</dd></div>'; }).join('');

  function show(i, open) {
    var p = P[current = i];
    $$('[data-plot]', world).forEach(function (g) { g.classList.toggle('on', Number(g.getAttribute('data-plot')) === i); });
    tag.innerHTML = '<strong>' + esc(p.price) + '</strong><span>' + esc(p.area + (p.gaj ? ', ' + SS.num(p.gaj) + ' gaj' : '')) + '</span>';
    $$('button', tabs).forEach(function (b, j) { b.setAttribute('aria-pressed', j === i); });
    $$('img', photos).forEach(function (m, j) { m.classList.toggle('on', j === i); });
    $$('.fold-body', fold).forEach(function (b, j) { b.hidden = !(open && j === i); });
    $$('h3 button', fold).forEach(function (b, j) { b.setAttribute('aria-expanded', open && j === i); });
    $('.hero .btn.light').href = SS.url(p);
    $('#visit select[data-plots]').value = p.title;
    followFor(650);
  }

  tabs.addEventListener('click', function (e) { if (e.target.dataset.i) show(Number(e.target.dataset.i), true); });
  fold.addEventListener('click', function (e) {
    var b = e.target.closest('h3 button');
    if (b) show(Number(b.dataset.i), b.getAttribute('aria-expanded') !== 'true');
  });

  var from = null, moved = 0, intro = !still;
  view.addEventListener('pointerdown', function (e) { from = e.clientX; moved = 0; intro = false; });
  addEventListener('pointermove', function (e) {
    if (from === null) return;
    var d = e.clientX - from;
    moved += Math.abs(d); from = e.clientX; turn += d * .35; place();
  });
  ['pointerup', 'pointercancel'].forEach(function (t) { addEventListener(t, function () { from = null; }); });
  view.addEventListener('click', function (e) {
    var g = e.target.closest('[data-plot]');
    if (g && moved < 6) show(Number(g.getAttribute('data-plot')), true);
  });
  addEventListener('resize', place);

  show(0, true);
  document.fonts.ready.then(place);
  if (intro) (function start() { // one slow turn when the page opens
    var t0 = performance.now();
    requestAnimationFrame(function step(now) {
      if (!intro) return;
      var k = Math.min(1, Math.max(0, (now - t0) / 1600));
      turn = -95 + 60 * (1 - Math.pow(1 - k, 3)); place();
      if (k < 1) requestAnimationFrame(step); else intro = false;
    });
  })();
}).catch(function (e) { console.error(e); });
