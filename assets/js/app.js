/* Studio Bomi app portal — minimal progressive enhancement
   - GA4 event slot (window.sbTrack): set GA4_MEASUREMENT_ID to enable GA4 loads
   - click tracking (app_download_click / related_app_click / category_click / app_click)
   - app_detail_view on app pages
   - client-side app search & filters (uses /assets/search-index.json)
*/
(function () {
  'use strict';

  // GA4 measurement ID. Leave empty until a GA4 property is connected:
  // with an empty ID no external request is made — events only go to dataLayer + console.
  var GA4_MEASUREMENT_ID = 'G-65MNYLNFN3';

  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  window.gtag = window.gtag || gtag;

  // Load GA4 once, immediately on every page (home, category, list, about ...).
  // gtag('config', ..., { send_page_view: true }) sends the initial page_view by itself,
  // so sbTrack('page_view') must never be called separately (that would double-count).
  function loadGa() {
    if (!GA4_MEASUREMENT_ID || window.__sbGaLoaded) return;
    window.__sbGaLoaded = true;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA4_MEASUREMENT_ID);
    document.head.appendChild(s);
    window.gtag('js', new Date());
    window.gtag('config', GA4_MEASUREMENT_ID, { send_page_view: true });
  }
  loadGa();

  window.sbTrack = function (name, params) {
    params = params || {};
    var payload = Object.assign({ event: name }, params);
    if (GA4_MEASUREMENT_ID) {
      loadGa();
      window.gtag('event', name, params);
      return;
    }
    window.dataLayer.push(payload);
    if (window.console && console.debug) console.debug('[sbTrack]', payload);
  };

  var body = document.body;
  var page = body.getAttribute('data-page') || '';
  var locale = body.getAttribute('data-locale') || 'ko';

  // ---------------------------------------------------------------- detail view
  if (page === 'app') {
    window.sbTrack('app_detail_view', {
      app_slug: body.getAttribute('data-app') || '',
      page_locale: locale,
      page_path: location.pathname
    });
  }

  // ---------------------------------------------------------------- click tracking
  document.addEventListener('click', function (ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest('[data-track]') : null;
    if (!el) return;
    var name = el.getAttribute('data-track');
    if (!name) return;
    var params = { page_locale: locale, page_path: location.pathname };
    if (el.getAttribute('data-app')) params.app_slug = el.getAttribute('data-app');
    if (el.getAttribute('data-cat')) params.category_slug = el.getAttribute('data-cat');
    if (el.getAttribute('data-pos')) params.position = el.getAttribute('data-pos');
    if (el.getAttribute('href')) params.link_url = el.href;
    window.sbTrack(name, params);
  }, true);

  // ---------------------------------------------------------------- dropdowns close on outside click
  document.addEventListener('click', function (ev) {
    document.querySelectorAll('details.lang-menu[open], details.mnav[open]').forEach(function (d) {
      if (!d.contains(ev.target)) d.removeAttribute('open');
    });
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') {
      document.querySelectorAll('details.lang-menu[open], details.mnav[open]').forEach(function (d) {
        d.removeAttribute('open');
      });
    }
  });

  // ---------------------------------------------------------------- tiny i18n for client-rendered parts
  var I18N = {
    ko: { countApps: '앱 {n}개', results: '‘{q}’ 검색 결과 {n}개', empty: '검색 결과가 없어요. 다른 검색어로 찾아보세요.', searchEmpty: '‘{q}’에 맞는 앱을 찾지 못했어요. 다른 검색어로 찾아보거나 전체 앱을 둘러보세요.', detail: '자세히 보기', iconAlt: '{name} 앱 아이콘', live: '출시 완료', review: '심사 중', search: '앱 검색' },
    en: { countApps: '{n} apps', results: '{n} results for “{q}”', empty: 'No apps found. Try a different keyword.', searchEmpty: 'No app matches “{q}”. Try another keyword or browse all apps.', detail: 'Learn more', iconAlt: '{name} app icon', live: 'Live', review: 'In review', search: 'Search' },
    ja: { countApps: 'アプリ {n}個', results: '「{q}」の検索結果 {n}件', empty: '見つかりませんでした。別のキーワードで検索してください。', searchEmpty: '「{q}」に合うアプリが見つかりませんでした。別のキーワードで検索するか、すべてのアプリをご覧ください。', detail: '詳しく見る', iconAlt: '{name} アプリアイコン', live: '配信中', review: '審査中', search: 'アプリ検索' },
    es: { countApps: '{n} apps', results: '{n} resultados para «{q}»', empty: 'No se encontraron apps. Prueba con otra palabra clave.', searchEmpty: 'Ninguna app coincide con «{q}». Prueba otra palabra clave o explora todas las apps.', detail: 'Ver más', iconAlt: 'Icono de {name}', live: 'Disponible', review: 'En revisión', search: 'Buscar apps' }
  };
  function ui() { return I18N[locale] || I18N.ko; }
  function tpl(s, kv) { Object.keys(kv || {}).forEach(function (k) { s = s.replace('{' + k + '}', kv[k]); }); return s; }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function norm(s) { return String(s || '').toLowerCase().normalize('NFC'); }

  var indexPromise = null;
  function loadIndex() {
    if (!indexPromise) {
      indexPromise = fetch('/assets/search-index.json').then(function (r) { return r.json(); }).then(function (d) {
        var bySlug = {};
        d.apps.forEach(function (a) { bySlug[a.slug] = a; });
        return { list: d.apps, bySlug: bySlug };
      }).catch(function () { return { list: [], bySlug: {} }; });
    }
    return indexPromise;
  }

  function cardHTML(app) {
    var u = ui();
    var name = app.name[locale] || app.name.en;
    var badgeCls = app.status === 'live' ? 'badge-live' : 'badge-review';
    return '<article class="app-card" data-slug="' + esc(app.slug) + '" data-status="' + esc(app.status) + '">' +
      '<a class="app-card-link" href="' + esc(app.url[locale]) + '" data-track="app_click" data-app="' + esc(app.slug) + '">' +
      '<div class="app-card-top">' +
      '<img class="app-icon" src="' + esc(app.icon) + '" alt="' + esc(tpl(u.iconAlt, { name: name })) + '" width="60" height="60" loading="lazy" decoding="async">' +
      '<div class="app-card-title"><h3>' + esc(name) + '</h3><p class="app-sub">' + esc(app.sub[locale]) + '</p></div>' +
      '<span class="badge ' + badgeCls + '">' + esc(app.badge[locale]) + '</span>' +
      '</div>' +
      '<p class="app-tagline">' + esc(app.short[locale]) + '</p>' +
      '<div class="app-card-foot"><span class="chip chip-cat">' + esc(app.catName[locale]) + '</span>' +
      '<span class="app-more">' + esc(app.detail[locale]) + ' <span aria-hidden="true">→</span></span></div>' +
      '</a></article>';
  }

  // ---------------------------------------------------------------- apps list: inline search + status filter
  if (page === 'apps') {
    var searchInput = document.getElementById('appSearch');
    var cards = Array.prototype.slice.call(document.querySelectorAll('.app-grid .app-card'));
    var countEl = document.getElementById('resultCount');
    var emptyEl = document.getElementById('emptyState');
    var segs = Array.prototype.slice.call(document.querySelectorAll('[data-status-filter]'));
    var status = 'all';
    var hay = {};
    var ready = false;

    // fallback haystack from visible text until the index arrives
    cards.forEach(function (c) { hay[c.getAttribute('data-slug')] = norm(c.textContent); });

    loadIndex().then(function (idx) {
      idx.list.forEach(function (a) { hay[a.slug] = norm(a.hay); });
      ready = true;
      apply();
    });

    function apply(term) {
      if (typeof term !== 'string') term = searchInput ? searchInput.value : '';
      var q = norm(term.trim());
      var tokens = q ? q.split(/\s+/).filter(Boolean) : [];
      var visible = 0;
      cards.forEach(function (c) {
        var slug = c.getAttribute('data-slug');
        var st = c.getAttribute('data-status');
        var matchStatus = status === 'all' || status === st;
        var matchText = true;
        if (tokens.length) {
          var h = hay[slug] || '';
          matchText = tokens.every(function (tok) { return h.indexOf(tok) !== -1; });
        }
        var show = matchStatus && matchText;
        c.hidden = !show;
        if (show) visible++;
      });
      if (countEl) countEl.textContent = tpl(ui().countApps, { n: visible });
      if (emptyEl) emptyEl.hidden = visible !== 0;
    }

    if (searchInput) {
      var timer = null;
      searchInput.addEventListener('input', function () {
        window.clearTimeout(timer);
        timer = window.setTimeout(function () { apply(); }, 110);
      });
      searchInput.addEventListener('search', function () { apply(); });
      var params = new URLSearchParams(location.search);
      if (params.get('q')) { searchInput.value = params.get('q'); apply(); }
    }
    segs.forEach(function (b) {
      b.addEventListener('click', function () {
        status = b.getAttribute('data-status-filter');
        segs.forEach(function (x) {
          x.classList.toggle('is-active', x === b);
          x.setAttribute('aria-pressed', x === b ? 'true' : 'false');
        });
        apply();
      });
    });
  }

  // ---------------------------------------------------------------- search page
  if (page === 'search') {
    var form = document.getElementById('searchForm');
    var qInput = document.getElementById('searchQuery');
    var resultsEl = document.getElementById('searchResults');
    var countSearch = document.getElementById('searchCount');
    var startEl = document.getElementById('searchStart');
    var emptyWrap = document.getElementById('searchEmpty');
    var emptyText = document.getElementById('searchEmptyText');
    var lastQuery = '';

    function runSearch(raw, fromSubmit) {
      var q = norm(String(raw || '').trim());
      if (qInput && qInput.value !== raw) qInput.value = raw || '';
      if (!q) {
        resultsEl.innerHTML = '';
        if (countSearch) countSearch.textContent = '';
        if (startEl) startEl.hidden = false;
        if (emptyWrap) emptyWrap.hidden = true;
        lastQuery = '';
        return;
      }
      loadIndex().then(function (idx) {
        var tokens = q.split(/\s+/).filter(Boolean);
        var scored = [];
        idx.list.forEach(function (a) {
          var h = norm(a.hay);
          var ok = tokens.every(function (tk) { return h.indexOf(tk) !== -1; });
          if (!ok) return;
          var score = 0;
          tokens.forEach(function (tk) {
            var nameHit = norm(a.name[locale]).indexOf(tk) !== -1 || norm(a.name.en).indexOf(tk) !== -1;
            if (nameHit) score += 10;
            score += Math.min(5, h.split(tk).length - 1);
          });
          scored.push({ a: a, s: score });
        });
        scored.sort(function (x, y) { return y.s - x.s || x.a.order - y.a.order; });
        resultsEl.innerHTML = scored.map(function (x) { return cardHTML(x.a); }).join('');
        if (countSearch) countSearch.textContent = tpl(ui().results, { n: scored.length, q: raw.trim() });
        if (startEl) startEl.hidden = true;
        if (emptyWrap) emptyWrap.hidden = scored.length !== 0;
        if (emptyText) emptyText.textContent = tpl(ui().searchEmpty, { q: raw.trim() });
        var url = location.pathname + '?q=' + encodeURIComponent(raw.trim());
        try { history.replaceState(null, '', url); } catch (e) {}
        if (fromSubmit || lastQuery !== q) {
          window.sbTrack('app_search', { search_term: raw.trim(), results: scored.length, page_locale: locale });
          lastQuery = q;
        }
      });
    }

    if (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        runSearch(qInput ? qInput.value : '', true);
      });
    }
    if (qInput) {
      var st = null;
      qInput.addEventListener('input', function () {
        window.clearTimeout(st);
        st = window.setTimeout(function () { runSearch(qInput.value, false); }, 220);
      });
    }
    var p0 = new URLSearchParams(location.search).get('q');
    if (p0) runSearch(p0, true);
  }
})();
