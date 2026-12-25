(function() {
  'use strict';
  async function loadJSON(path) {
    try {
      const r = await fetch(path);
      if (!r.ok) return null;
      return await r.json();
    } catch (e) { return null; }
  }
  function setText(sel, val) {
    if (!val) return;
    const els = document.querySelectorAll(sel);
    els.forEach(el => {
      if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') el.value = val;
      else el.innerHTML = val;
    });
  }
  function setAttr(sel, attr, val) {
    if (!val) return;
    document.querySelectorAll(sel).forEach(el => el.setAttribute(attr, val));
  }
  async function init() {
    const hero = await loadJSON('content/hero-about.json');
    if (hero) {
      setText('[data-cms="heroTitle"]', hero.heroTitle);
      setText('[data-cms="heroSubtitle"]', hero.heroSubtitle);
      setText('[data-cms="aboutTitle"]', hero.aboutTitle);
      setText('[data-cms="aboutDesc"]', hero.aboutDesc);
    }
    const contact = await loadJSON('content/contact.json');
    if (contact) {
      setText('[data-cms="address"]', contact.address);
      setText('[data-cms="phone"]', contact.phone);
      setText('[data-cms="email"]', contact.email);
      setText('[data-cms="hours"]', contact.hours);
      setAttr('[data-cms="phoneLink"]', 'href', 'tel:' + contact.phone.replace(/[^0-9]/g, ''));
      setAttr('[data-cms="emailLink"]', 'href', 'mailto:' + contact.email);
    }
    const props = await loadJSON('content/properties/properties.json');
    if (props && Array.isArray(props.properties)) {
      const slider = document.querySelector('.property-slider-new');
      const template = document.getElementById('property-template');
      if (slider && template) {
        slider.innerHTML = '';
        props.properties.forEach((p, i) => {
          const clone = template.cloneNode(true);
          clone.classList.remove('d-none');
          clone.id = '';
          clone.setAttribute('data-aos', 'fade-up');
          clone.setAttribute('data-aos-delay', String(i * 100));
          const img = clone.querySelector('[data-cms="property-image"]');
          if (img) img.setAttribute('src', p.image || 'images/img_' + (i % 8 + 1) + '.jpg');
          const price = clone.querySelector('[data-cms="property-price"]');
          if (price) price.textContent = p.price;
          const loc = clone.querySelector('[data-cms="property-location"]');
          if (loc) loc.textContent = p.location;
          const city = clone.querySelector('[data-cms="property-city"]');
          if (city) city.textContent = p.city || 'Jaipur, Rajasthan';
          const sizeGaj = clone.querySelector('[data-cms="property-size-gaj"]');
          if (sizeGaj) sizeGaj.textContent = p.size_gaj || '';
          const sizeSqft = clone.querySelector('[data-cms="property-size-sqft"]');
          if (sizeSqft) sizeSqft.textContent = p.size_sqft || '';
          const typeBadge = clone.querySelector('.card-badge-new');
          if (typeBadge && p.type) typeBadge.textContent = p.type;
          const link = clone.querySelector('a');
          if (link) link.setAttribute('href', 'property-single.html');
          slider.appendChild(clone);
        });

        setTimeout(() => {
          const sliderInstance = tns({
            container: '.property-slider-new',
            mode: 'carousel',
            speed: 600,
            gutter: 20,
            items: 3,
            autoplay: true,
            autoplayTimeout: 4000,
            autoplayHoverPause: true,
            autoplayResetOnVisibility: false,
            autoplayButtonOutput: false,
            controls: false,
            nav: false,
            mouseDrag: true,
            touch: true,
            swipeAngle: 45,
            preventMotionWhenStopped: true,
            responsive: {
              0: { items: 1, gutter: 12 },
              700: { items: 2, gutter: 16 },
              900: { items: 2, gutter: 20 },
              1200: { items: 3, gutter: 20 }
            }
          });
          const sliderEl = document.querySelector('.property-slider-new');
          if (sliderEl) {
            sliderEl.tns = sliderInstance;
            AOS.refresh();
          }
        }, 100);
      }
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();