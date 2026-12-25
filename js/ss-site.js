/*
 * Seth Sanwariya Builders - used by every page.
 * All data comes from SS-Builders-Data.xlsx through update-site.sh. Do not edit it by hand.
 * Listings come from content/properties/properties.json.
 * Phone, email, address and hours come from content/contact.json.
 * WhatsApp uses "whatsapp" from contact.json if you add it, otherwise "phone".
 */
var SS = (function () {
  'use strict';

  var $ = function (s, root) { return (root || document).querySelector(s); };
  var $$ = function (s, root) { return [].slice.call((root || document).querySelectorAll(s)); };
  var digits = function (t) { return String(t).replace(/\D/g, ''); };

  function esc(t) {
    return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
  }
  function getJSON(path) {
    return fetch(path, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(path + ' ' + r.status);
      return r.json();
    });
  }

  /* ---------- Addresses without .html ---------- */
  function hideHtml() { // about.html -> about, index.html -> nothing
    var path = location.pathname.replace(/(\/)index\.html$/, '$1').replace(/\.html$/, '');
    if (path !== location.pathname) history.replaceState(null, '', path + location.search + location.hash);
  }
  if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) hideHtml();
  else fetch('about', { method: 'HEAD' }).then(function (r) { // on this computer: only if the preview server can do it
    if (r.ok) return hideHtml();
    document.addEventListener('click', function (e) {
      var a = e.target.closest('a[href]');
      if (a && a.origin === location.origin && /\/[^\/.]+$/.test(a.pathname)) a.pathname += '.html';
    }, true);
  }).catch(function () {});

  /* ---------- Contact details ---------- */
  var whatsapp = digits($('a[href^="tel:"]').href); // written into the page from Excel; contact.json can replace it
  function waLink(text) { return 'https://wa.me/' + whatsapp + '?text=' + encodeURIComponent(text); }
  function linkWhatsApp(root) {
    $$('[data-wa]', root).forEach(function (a) {
      a.href = waLink(a.getAttribute('data-wa')); a.target = '_blank'; a.rel = 'noopener';
    });
  }
  getJSON('content/contact.json').then(function (c) {
    whatsapp = digits(c.whatsapp || c.phone) || whatsapp;
    ['phone', 'email', 'address', 'hours'].forEach(function (k) {
      if (c[k]) $$('[data-info=' + k + ']').forEach(function (e) { e.textContent = c[k]; });
    });
    if (c.phone) $$('a[href^="tel:"]').forEach(function (a) { a.href = 'tel:+' + digits(c.phone); });
    if (c.email) $$('a[href^="mailto:"]').forEach(function (a) { a.href = 'mailto:' + c.email; });
    if (c.instagram) $$('a.ig').forEach(function (a) { a.href = c.instagram; });
    if (c.address) $$('[data-map]').forEach(function (a) {
      a.href = 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent('Seth Sanwariya Builders, ' + c.address);
    });
    linkWhatsApp();
  }).catch(function () { /* the numbers already in the page stay */ });

  /* ---------- Listings ---------- */
  function lakh(price) { // "₹1.25 Crore" -> 125, "₹95 Lakh" -> 95
    var n = parseFloat(String(price).replace(/[^0-9.]/g, '')) || 0;
    return /crore|cr\b/i.test(price) ? n * 100 : n;
  }
  function slug(t) { return String(t).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }

  var listings = getJSON('content/properties/properties.json').then(function (d) {
    var used = {};
    return d.properties.map(function (p, i) {
      var id = String(p.id || slug(p.title || p.location));
      if (used[id]) id += '-' + (i + 1); // two listings with the same title
      used[id] = true;
      return {
        id: id,
        title: p.title || p.location,
        area: String(p.location || '').split(',')[0].trim(),
        price: p.price, lakh: lakh(p.price), type: p.type || '',
        gaj: Number(p.size_gaj) || 0, sqft: Number(p.size_sqft) || 0,
        text: p.description || '',
        image: p.image || 'images/img_' + (i % 8 + 1) + '.jpg',
        images: p.images || [],
        sample: !p.image // no photo of its own yet
      };
    });
  });

  var num = function (n) { return n.toLocaleString('en-IN'); };
  function size(p) {
    return [p.gaj && num(p.gaj) + ' gaj', p.sqft && num(p.sqft) + ' sq ft'].filter(Boolean).join(', ');
  }
  function url(p) { return 'property-' + encodeURIComponent(p.id); }
  function card(p) {
    return '<a class="listing" href="' + esc(url(p)) + '"><img src="' + esc(p.image) + '" alt="" loading="lazy" width="800" height="600">' +
      '<strong>' + esc(p.price) + '</strong><h3>' + esc(p.title) + '</h3><p>' + esc([p.area, size(p)].filter(Boolean).join(', ')) + '</p></a>';
  }
  function options(select, values) {
    values.forEach(function (v) { select.add(new Option(v, v)); });
  }
  function unique(list, key) {
    return list.map(function (p) { return p[key]; }).filter(function (v, i, a) { return v && a.indexOf(v) === i; }).sort();
  }

  /* Any <select data-areas> or <select data-plots> is filled from the listings */
  listings.then(function (list) {
    $$('select[data-areas]').forEach(function (s) { options(s, unique(list, 'area')); });
    $$('select[data-plots]').forEach(function (s) { options(s, list.map(function (p) { return p.title; })); });
  }).catch(function () {
    $$('[data-needs-listings]').forEach(function (e) {
      e.innerHTML = '<p class="note">The property list did not load. Please refresh the page, or <a href="contact">contact us</a>.</p>';
    });
  });

  /* Properties page */
  var finder = $('.finder');
  if (finder) listings.then(function (list) {
    var f = finder.elements, asked = new URLSearchParams(location.search);
    options(f.type, unique(list, 'type'));
    ['area', 'budget', 'type'].forEach(function (k) { // properties?area=...&budget=...&type=...
      f[k].value = asked.get(k) || '';
      if (f[k].selectedIndex < 0) f[k].value = '';
    });
    function draw() {
      var b = f.budget.value.split('-'), min = Number(b[0]) || 0, max = Number(b[1]) || Infinity;
      var found = list.filter(function (p) {
        return (!f.area.value || p.area === f.area.value) && (!f.type.value || p.type === f.type.value) &&
          p.lakh >= min && p.lakh <= max;
      }).reverse().sort({
        new: function () { return 0; }, // last row in Excel comes first
        low: function (a, c) { return a.lakh - c.lakh; },
        high: function (a, c) { return c.lakh - a.lakh; },
        big: function (a, c) { return c.sqft - a.sqft; }
      }[f.sort.value]);
      $('.count').textContent = found.length + (found.length === 1 ? ' property' : ' properties');
      $('#listings').innerHTML = found.map(card).join('');
      $('#none').hidden = found.length > 0;
    }
    finder.addEventListener('change', draw);
    finder.addEventListener('submit', function (e) { e.preventDefault(); });
    draw();
  }).catch(function () {});

  /* One property. The pages property-P001.html are made by tools/excel_to_site.py */
  var detail = $('#property');
  if (detail) $$('.thumbs button', detail).forEach(function (b, i, all) {
    b.addEventListener('click', function () {
      $('figure > img', detail).src = $('img', b).src;
      all.forEach(function (x) { x.setAttribute('aria-pressed', x === b); });
    });
  });
  if (detail) listings.then(function (list) {
    var id = detail.getAttribute('data-id'), asked = new URLSearchParams(location.search).get('id');
    var p = list.filter(function (x) { return x.id === (id || asked); })[0];
    if (p && !id) return location.replace(url(p)); // old links: property-single.html?id=P001
    var others = list.filter(function (x) { return x !== p; });
    if (!p) {
      detail.innerHTML = '<div class="note"><h1>Choose a property</h1><p>This link does not match a property we have now. Here is what is for sale.</p></div>';
      $('#visit').hidden = true;
      $('.foot').classList.add('no-closing');
      $('#others h2').textContent = 'For sale now';
    } else {
      $('#visit select[data-plots]').value = p.title;
      others = others.filter(function (x) { return x.area === p.area; }).concat(others.filter(function (x) { return x.area !== p.area; })).slice(0, 3);
    }
    $('#others .listings').innerHTML = others.map(card).join('');
    $('#others').hidden = !others.length;
  }).catch(function () {});

  /* Table of price per gaj: <div data-compare>. Shows a few rows, a button opens the rest. */
  var FEW = 4;
  listings.then(function (list) {
    var rate = list.filter(function (p) { return p.gaj && p.lakh; })
      .map(function (p) { return { p: p, r: p.lakh * 1e5 / p.gaj }; }).sort(function (a, b) { return a.r - b.r; });
    var top = rate.length ? rate[rate.length - 1].r : 1;
    $$('[data-compare]').forEach(function (e) {
      e.innerHTML = '<table class="compare"><thead><tr><th scope="col">Property</th><th scope="col">Price</th><th scope="col">Per gaj</th></tr></thead><tbody>' +
        rate.map(function (x, i) {
          return '<tr' + (i < FEW ? '' : ' hidden') + '><td><a href="' + esc(url(x.p)) + '">' + esc(x.p.area) + '</a><small>' + esc(num(x.p.gaj) + ' gaj, ' + x.p.type.toLowerCase()) + '</small></td><td>' + esc(x.p.price) +
            '</td><td>₹' + num(Math.round(x.r)) + '<i style="width:' + (x.r / top * 100).toFixed(1) + '%"></i></td></tr>';
        }).join('') + '</tbody></table>';
      if (rate.length <= FEW) return;
      var b = document.createElement('button'), rest = $$('tbody tr', e).slice(FEW);
      var label = function (open) {
        b.textContent = open ? 'Show fewer' : 'Show all ' + rate.length;
        b.setAttribute('aria-expanded', open);
      };
      b.type = 'button';
      b.className = 'btn outline';
      b.addEventListener('click', function () {
        var open = rest[0].hidden;
        rest.forEach(function (r) { r.hidden = !open; });
        label(open);
        if (!open) b.scrollIntoView({ block: 'center' });
      });
      label(false);
      e.appendChild(b);
    });

    /* Areas page */
    var cards = $('#area-cards');
    if (cards) cards.innerHTML = unique(list, 'area').map(function (a) {
      var here = list.filter(function (p) { return p.area === a; }).sort(function (x, y) { return x.lakh - y.lakh; });
      return '<a class="listing" href="properties?area=' + encodeURIComponent(a) + '"><img src="' + esc(here[0].image) + '" alt="" loading="lazy" width="800" height="600">' +
        '<strong>' + esc(a) + '</strong><p>' + (here.length === 1 ? '1 property, ' : here.length + ' properties, from ') + esc(here[0].price) + '</p></a>';
    }).join('');
  }).catch(function () {});

  /* ---------- Calculators ---------- */
  function money(n) { // 12500000 -> ₹1.25 Crore
    if (n >= 1e7) return '₹' + (n / 1e7).toFixed(2) + ' Crore';
    if (n >= 1e5) return '₹' + (n / 1e5).toFixed(2) + ' Lakh';
    return '₹' + num(Math.round(n));
  }
  var perGaj = { gaj: 1, sqft: 9, sqm: 0.83612736 };
  $$('[data-convert]').forEach(function (f) {
    f.addEventListener('submit', function (e) { e.preventDefault(); });
    f.addEventListener('input', function (e) {
      var from = e.target, gaj = parseFloat(from.value) / perGaj[from.name];
      Object.keys(perGaj).forEach(function (k) {
        if (k !== from.name) f.elements[k].value = gaj >= 0 ? Math.round(gaj * perGaj[k] * 100) / 100 : '';
      });
    });
  });
  function calculator(attr, work) {
    $$('[' + attr + ']').forEach(function (f) {
      var run = function () { f.elements.out.innerHTML = work(function (k) { return parseFloat(f.elements[k].value); }); };
      f.addEventListener('submit', function (e) { e.preventDefault(); });
      f.addEventListener('input', run);
      run();
    });
  }
  calculator('data-rate', function (v) {
    var r = v('price') * 1e5 / v('size');
    if (!(r > 0 && isFinite(r))) return 'Enter a price and a size.';
    return '<strong>₹' + num(Math.round(r)) + ' per gaj</strong>That is ₹' + num(Math.round(r / 9)) + ' per square foot.';
  });
  calculator('data-emi', function (v) {
    var loan = v('loan') * 1e5, m = v('rate') / 1200, n = Math.round(v('years') * 12);
    if (!(loan > 0 && m >= 0 && n > 0)) return 'Enter the loan, the interest rate and the years.';
    var emi = m ? loan * m / (1 - Math.pow(1 + m, -n)) : loan / n;
    return '<strong>₹' + num(Math.round(emi)) + ' a month</strong>In total you pay back ' + money(emi * n) + ', of which ' + money(emi * n - loan) + ' is interest.';
  });

  /* ---------- Forms: turn the answers into a WhatsApp message ---------- */
  $$('form[data-send]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var name = form.elements.name;
      name.value = name.value.trim();
      if (!form.reportValidity()) return;
      var lines = ['Hello Seth Sanwariya Builders, my name is ' + name.value + '.'];
      if (form.dataset.start) lines.push(form.dataset.start);
      $$('select, textarea, input', form).forEach(function (f) {
        if (f !== name && f.value.trim()) lines.push(f.name + ': ' + f.value.trim());
      });
      window.open(waLink(lines.join('\n')), '_blank', 'noopener');
    });
  });

  /* ---------- Phone menu ---------- */
  var burger = $('.burger'), menu = $('.menu');
  function setMenu(open) {
    menu.classList.toggle('open', open);
    burger.setAttribute('aria-expanded', open);
    burger.textContent = open ? 'Close' : 'Menu';
  }
  burger.addEventListener('click', function () { setMenu(!menu.classList.contains('open')); });
  menu.addEventListener('click', function (e) { if (e.target.closest('a')) setMenu(false); });
  var drops = $$('.drop');
  function setDrop(open) { // the one to open, or nothing to close all
    drops.forEach(function (d) {
      d.classList.toggle('open', d === open);
      $('button', d).setAttribute('aria-expanded', d === open);
    });
  }
  drops.forEach(function (d) {
    $('button', d).addEventListener('click', function () { setDrop(d.classList.contains('open') ? null : d); });
  });
  menu.addEventListener('click', function (e) { if (e.target.closest('a')) setDrop(null); });
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.top')) { setMenu(false); setDrop(null); }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var d = $('.drop.open');
    if (d) { setDrop(null); $('button', d).focus(); }
    else if (menu.classList.contains('open')) { setMenu(false); burger.focus(); }
  });

  /* ---------- Small 3D drawings: <span data-draw="plot"> ---------- */
  var colours = { // front, side, top
    white: ['#fff', '#e6e9ec', '#fff'], grey: ['#cfd6da', '#b9bcc2', '#e6e9ec'], dark: ['#164c5c', '#0b3242', '#256f74'],
    accent: ['var(--accent)', 'var(--accent-side)', 'var(--accent)']
  };
  var slab = [0, 0, 0, 80, 5, 80, 'grey'];
  var peg = function (x, z) { return [x, 5, z, 4, 16, 4, 'white']; };
  var pegs = [peg(8, 8), peg(68, 8), peg(8, 68), peg(68, 68)];
  var drawings = { // blocks from back to front: x, y, z, width, height, depth, colour
    plot: [slab, pegs[0], [14, 5, 14, 52, 3, 52, 'accent'], pegs[1], pegs[2], pegs[3]],
    home: [slab, [10, 5, 10, 50, 24, 46, 'white'], [6, 29, 6, 58, 4, 54, 'dark'], [12, 33, 12, 30, 20, 34, 'accent'], [8, 53, 8, 38, 4, 42, 'dark']],
    shop: [slab, [8, 5, 8, 26, 62, 26, 'dark'], [44, 5, 8, 28, 38, 26, 'white'], [8, 5, 44, 26, 30, 26, 'white'], [44, 5, 44, 28, 22, 28, 'accent']],
    sell: [slab, [62, 5, 16, 3, 34, 3, 'dark'], [50, 28, 17, 28, 22, 3, 'accent'], [8, 5, 32, 34, 24, 38, 'white'], [4, 29, 28, 42, 4, 46, 'dark']],
    step1: [slab].concat(pegs),
    step2: [slab, pegs[0], pegs[1], [14, 5, 14, 52, 8, 52, 'accent'], pegs[2], pegs[3]],
    step3: [slab, pegs[0], pegs[1], [14, 5, 14, 52, 8, 52, 'accent'], [18, 13, 18, 42, 22, 42, 'white'], [14, 35, 14, 50, 4, 50, 'dark'], [20, 39, 20, 24, 18, 30, 'white'], [16, 57, 16, 32, 4, 38, 'dark'], pegs[2], pegs[3]]
  };
  function draw(blocks) {
    var X = [], Y = [];
    function pt(x, y, z) {
      var a = (x - z) * .866, b = (x + z) * .5 - y;
      X.push(a); Y.push(b);
      return a.toFixed(1) + ',' + b.toFixed(1);
    }
    var shapes = blocks.map(function (k) {
      var x = k[0], y = k[1], z = k[2], r = x + k[3], t = y + k[4], f = z + k[5], c = colours[k[6]];
      return [[pt(x, y, f), pt(r, y, f), pt(r, t, f), pt(x, t, f)], [pt(r, y, z), pt(r, y, f), pt(r, t, f), pt(r, t, z)], [pt(x, t, z), pt(r, t, z), pt(r, t, f), pt(x, t, f)]]
        .map(function (p, i) { return '<polygon points="' + p.join(' ') + '" style="fill:' + c[i] + '"/>'; }).join('');
    }).join('');
    var l = Math.min.apply(0, X) - 2, u = Math.min.apply(0, Y) - 2;
    var w = Math.max.apply(0, X) - l + 2, h = Math.max.apply(0, Y) - u + 2;
    return '<svg viewBox="' + [l, u, w, h].join(' ') + '" width="' + w + '" height="' + h + '" stroke="#113f50" stroke-width="1.4" stroke-linejoin="round" aria-hidden="true">' + shapes + '</svg>';
  }
  $$('[data-draw]').forEach(function (e) { e.innerHTML = draw(drawings[e.getAttribute('data-draw')]); });

  linkWhatsApp();
  return { $: $, $$: $$, esc: esc, num: num, size: size, url: url, listings: listings, linkWhatsApp: linkWhatsApp };
})();
