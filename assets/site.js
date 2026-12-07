// Smaran reading site: language (English or Hindi), script (Devanagari or English), text size,
// copy a verse link, print, and search. Choices are remembered on this device only.
(function () {
  var store = {
    get: function (k) { try { return localStorage.getItem('smaran.' + k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem('smaran.' + k, v); } catch (e) {} }
  };
  var root = document.documentElement, body = document.body;

  // Language: every element with data-hi swaps its text; data-en keeps the English.
  function setLang(lang) {
    root.lang = lang === 'hi' ? 'hi' : 'en';
    document.querySelectorAll('[data-hi]').forEach(function (el) {
      if (!el.hasAttribute('data-en')) el.setAttribute('data-en', el.textContent);
      el.textContent = lang === 'hi' ? el.getAttribute('data-hi') : el.getAttribute('data-en');
    });
    document.querySelectorAll('[data-hi-placeholder]').forEach(function (el) {
      if (!el.hasAttribute('data-en-placeholder')) el.setAttribute('data-en-placeholder', el.placeholder);
      el.placeholder = lang === 'hi' ? el.getAttribute('data-hi-placeholder') : el.getAttribute('data-en-placeholder');
    });
    document.querySelectorAll('.lang button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.lang === lang)); });
    store.set('lang', lang);
  }
  document.querySelectorAll('.lang button').forEach(function (b) {
    b.addEventListener('click', function () { setLang(b.dataset.lang); if (window.smaranSearch) window.smaranSearch(); });
  });
  if (store.get('lang') === 'hi') setLang('hi');

  // Script: Devanagari or English transliteration.
  function setScript(s) {
    body.classList.remove('script-d', 'script-e');
    body.classList.add('script-' + s);
    document.querySelectorAll('[data-script]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.script === s)); });
    store.set('script', s);
  }
  if (document.querySelector('[data-script]')) {
    setScript(store.get('script') === 'e' ? 'e' : 'd');
    document.querySelectorAll('[data-script]').forEach(function (b) { b.addEventListener('click', function () { setScript(b.dataset.script); }); });
  }

  // Text size, in steps, within the app's range.
  var size = Number(store.get('size')) || 0;
  function applySize() { if (size) root.style.setProperty('--verse-size', size + 'px'); else root.style.removeProperty('--verse-size'); }
  applySize();
  document.querySelectorAll('[data-size]').forEach(function (b) {
    b.addEventListener('click', function () {
      var now = size || parseFloat(getComputedStyle(root).getPropertyValue('--verse-size')) || 22;
      size = Math.max(14, Math.min(34, now + Number(b.dataset.size) * 2));
      store.set('size', size); applySize();
    });
  });

  // Show or hide every meaning at once.
  document.querySelectorAll('[data-meanings]').forEach(function (b) {
    b.addEventListener('click', function () {
      var all = document.querySelectorAll('.verse details');
      var open = Array.prototype.some.call(all, function (d) { return !d.open; });
      all.forEach(function (d) { d.open = open; });
    });
  });

  document.querySelectorAll('[data-print]').forEach(function (b) { b.addEventListener('click', function () { window.print(); }); });

  // Copy a link to one verse.
  document.querySelectorAll('.copy').forEach(function (b) {
    b.addEventListener('click', function () {
      var url = location.href.split('#')[0] + '#' + b.closest('.verse').id;
      var done = function () { b.setAttribute('title', root.lang === 'hi' ? 'लिंक कॉपी हो गया' : 'Link copied'); b.classList.add('done'); setTimeout(function () { b.classList.remove('done'); }, 1500); };
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () { location.hash = b.closest('.verse').id; });
      else location.hash = b.closest('.verse').id;
    });
  });

  // Search: loads the index only on the search page.
  var input = document.getElementById('q');
  if (!input) return;
  var data = null, out = document.getElementById('results'), status = document.getElementById('status');
  function fold(s) { // lower case, accents removed (ṁ → m), with a map back to the original positions
    var text = '', map = [];
    for (var i = 0; i < s.length; i++) {
      var f = s[i].normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
      for (var j = 0; j < f.length; j++) { text += f[j]; map.push(i); }
    }
    return { text: text, map: map };
  }
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function snippet(s, q) {
    var f = fold(s), at = f.text.indexOf(q);
    if (at < 0) return null;
    var start = f.map[at], end = f.map[at + q.length - 1] + 1;
    return esc(s.slice(0, start)) + '<mark>' + esc(s.slice(start, end)) + '</mark>' + esc(s.slice(end));
  }
  var hi = function () { return root.lang === 'hi'; };
  function run() {
    var raw = input.value.trim();
    var q = fold(raw).text;
    history.replaceState(null, '', raw ? '?q=' + encodeURIComponent(raw) : location.pathname);
    if (!data) return;
    if (q.length < 2) { out.innerHTML = ''; status.textContent = ''; return; }
    var works = data.works.filter(function (w) { return fold(w.t).text.indexOf(q) >= 0 || fold(w.d || '').text.indexOf(q) >= 0; });
    var verses = [], total = 0;
    data.verses.forEach(function (v) {
      var dv = snippet(v[3], q), en = dv ? null : snippet(v[4], q);
      if (dv || en) { total++; if (verses.length < 200) verses.push({ v: v, html: dv || en, d: !!dv }); }
    });
    var html = '';
    if (works.length) {
      html += '<h2 class="eyebrow">' + (hi() ? 'शीर्षक' : 'Titles') + '</h2>';
      works.forEach(function (w) { html += '<a class="result" href="' + w.u + '"><span class="t">' + esc(hi() && w.d ? w.d : w.t) + '</span><span class="r">' + esc(hi() ? w.cd : w.c) + '</span></a>'; });
    }
    if (verses.length) {
      html += '<h2 class="eyebrow">' + (hi() ? 'श्लोक' : 'Verses') + ' · ' + total + '</h2>';
      verses.forEach(function (r) {
        var w = data.works[r.v[0]];
        html += '<a class="result" href="' + r.v[1] + '"><span class="t">' + esc(hi() && w.d ? w.d : w.t) + '</span><span class="r">' + esc(hi() ? r.v[5] : r.v[2]) + '</span><span class="x' + (r.d ? ' d' : '') + '">' + r.html + '</span></a>';
      });
    }
    out.innerHTML = html;
    status.textContent = works.length || verses.length ? (total > verses.length ? (hi() ? 'पहले २०० श्लोक दिखाए गए हैं' : 'Showing the first 200 verses') : '') : (hi() ? 'कोई परिणाम नहीं' : 'No results');
  }
  window.smaranSearch = run;
  var timer;
  input.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(run, 120); });
  var initial = new URLSearchParams(location.search).get('q');
  if (initial) input.value = initial;
  status.textContent = hi() ? 'खोज तैयार हो रही है…' : 'Getting search ready…';
  fetch(input.dataset.index).then(function (r) { return r.json(); }).then(function (d) { data = d; status.textContent = ''; run(); })
    .catch(function () { status.textContent = hi() ? 'खोज अभी उपलब्ध नहीं है' : 'Search isn’t available right now'; });
})();
