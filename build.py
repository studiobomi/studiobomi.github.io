#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Studio Bomi — 4-language SEO app portal static site generator (studiobomi.github.io).

Usage:
    python3 build.py                # build the whole site into this repository
    python3 build.py --check        # build and run built-in SEO/JSON-LD/sitemap checks

Data lives in data/site.json + data/apps/*.json (one file per app).
Adding an app: drop data/apps/<slug>.json in, run `python3 build.py`.
"""
import glob
import html
import json
import os
import re
import shutil
import sys
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
APPS_DIR = os.path.join(DATA_DIR, "apps")

# Optional read-only sources for files copied from the legacy TripleHome repository.
SRC_TRIBLEHOME = os.environ.get("SB_TRIPLEHOME_DIR", "/workspace/repos/TripleHome")

with open(os.path.join(DATA_DIR, "site.json"), encoding="utf-8") as _f:
    SITE = json.load(_f)

BASE = SITE["baseUrl"].rstrip("/")
BRAND = SITE["brand"]
EMAIL = SITE["email"]
PLAY_DEV = SITE["playDeveloperUrl"]
TODAY = SITE["updated"]
LOCALES = SITE["locales"]            # ["ko", "en", "ja", "es"]
DEFAULT_LOC = SITE["defaultLocale"]  # "ko"
PREFIX = {"ko": "", "en": "en/", "ja": "ja/", "es": "es/"}
UI = SITE["ui"]
CATS = sorted(SITE["categories"], key=lambda c: c["order"])
CAT_BY_SLUG = {c["slug"]: c for c in CATS}

# ---------------------------------------------------------------------------
# Load apps
# ---------------------------------------------------------------------------

def load_apps():
    apps = []
    for p in sorted(glob.glob(os.path.join(APPS_DIR, "*.json"))):
        with open(p, encoding="utf-8") as f:
            apps.append(json.load(f))
    apps.sort(key=lambda a: a["order"])
    return apps


APPS = load_apps()
APP_BY_SLUG = {a["slug"]: a for a in APPS}
LIVE_COUNT = sum(1 for a in APPS if a["status"] == "live")
REVIEW_COUNT = sum(1 for a in APPS if a["status"] == "review")
TOTAL = len(APPS)

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def esc(s):
    return html.escape(str(s), quote=True)


def strip_md(s):
    return s.replace("**", "")


def md_hl(s):
    """Turn **text** into <span class="grad">text</span> (input escaped)."""
    parts = str(s).split("**")
    out = []
    for i, part in enumerate(parts):
        e = esc(part)
        out.append(f'<span class="grad">{e}</span>' if i % 2 == 1 else e)
    return "".join(out)


def fmt(s, **kw):
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


def clip_desc(desc, maxlen=158):
    """Trim a meta description to a search-friendly length (word boundary for latin, char cut for CJK)."""
    d = " ".join(str(desc).split())
    if len(d) <= maxlen:
        return d
    cut = d[:maxlen - 1]
    if " " in cut[-24:]:
        cut = cut[:cut.rfind(" ")]
    cut = cut.rstrip(" ,;:.-·—-")
    return cut + "…"


def loc_url(loc, rel=""):
    """Absolute URL for a locale + relative path ('', 'apps/', 'apps/slug/', ...)."""
    return f"{BASE}/{PREFIX[loc]}{rel}"


def href(loc, rel=""):
    """Root-relative href for a locale + relative path."""
    return f"/{PREFIX[loc]}{rel}"


def asset(path):
    return "/" + path.lstrip("/")


def app_url(loc, app):
    return loc_url(loc, f"apps/{app['slug']}/")


def app_href(loc, app):
    return href(loc, f"apps/{app['slug']}/")


def cat_href(loc, cat_slug):
    return href(loc, f"category/{cat_slug}/")


def cat_url(loc, cat_slug):
    return loc_url(loc, f"category/{cat_slug}/")


def jdump(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def jsonld_block(data):
    return '<script type="application/ld+json">' + jdump(data) + "</script>"


def play_icon():
    return ('<svg class="ic-play" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">'
            '<path fill="currentColor" d="M4.6 3.2 15 12 4.6 20.8c-.4.3-.6 0-.6-.4V3.6c0-.4.2-.7.6-.4Zm11.6 7.5 2.9 1.8c.6.4.6 1 0 1.4l-2.9 1.8-2.5-2.5 2.5-2.5Z"/></svg>')


def icon(name, size=18):
    paths = {
        "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
        "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z"/>',
        "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
        "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
        "home": '<path d="M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/>',
        "shield": '<path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z"/>',
        "mail": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7 8 6 8-6"/>',
        "doc": '<path d="M7 3h7l5 5v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z"/><path d="M14 3v5h5"/>',
    }
    return (f'<svg class="ic ic-{name}" viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'{paths[name]}</svg>')


# ---------------------------------------------------------------------------
# i18n helpers
# ---------------------------------------------------------------------------

def L(loc, key):
    return UI[loc][key]


def alt_locs(loc):
    return [l for l in LOCALES if l != loc]


LANGS_FOR_BADGE = {"ko": "한국어", "en": "English", "ja": "日本語", "es": "Español"}


# ---------------------------------------------------------------------------
# Head / shell
# ---------------------------------------------------------------------------

def seo_head(loc, *, title, desc, keywords, path_rel, og_image, og_type="website",
             jsonld=None, noindex=False, alternates=True, extra_meta=""):
    """path_rel is the locale-relative path (e.g. '', 'apps/', 'apps/slug/')."""
    canonical = loc_url(loc, path_rel)
    desc = clip_desc(desc)
    og_abs = og_image if og_image.startswith("http") else f"{BASE}/{og_image.lstrip('/')}"
    lines = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        f"<title>{esc(title)}</title>",
        f'<meta name="description" content="{esc(desc)}">',
    ]
    if keywords:
        lines.append(f'<meta name="keywords" content="{esc(", ".join(keywords))}">')
    if noindex:
        lines.append('<meta name="robots" content="noindex, follow">')
    else:
        lines.append('<meta name="robots" content="index, follow, max-image-preview:large">')
    lines.append(f'<link rel="canonical" href="{esc(canonical)}">')
    if alternates:
        for l in LOCALES:
            lines.append(f'<link rel="alternate" hreflang="{l}" href="{esc(loc_url(l, path_rel))}">')
        lines.append(f'<link rel="alternate" hreflang="x-default" href="{esc(loc_url(DEFAULT_LOC, path_rel))}">')
    lines += [
        f'<meta name="theme-color" content="#FAF6EE">',
        f'<meta property="og:site_name" content="{esc(BRAND)}">',
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
        f'<meta property="og:url" content="{esc(canonical)}">',
        f'<meta property="og:image" content="{esc(og_abs)}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{esc(title)}">',
        f'<meta property="og:locale" content="{SITE["ogLocale"][loc]}">',
    ]
    for l in alt_locs(loc):
        lines.append(f'<meta property="og:locale:alternate" content="{SITE["ogLocale"][l]}">')
    lines += [
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(title)}">',
        f'<meta name="twitter:description" content="{esc(desc)}">',
        f'<meta name="twitter:image" content="{esc(og_abs)}">',
        f'<meta name="twitter:image:alt" content="{esc(title)}">',
        '<link rel="icon" href="/favicon.ico" sizes="any">',
        '<link rel="icon" type="image/png" sizes="64x64" href="/assets/brand/favicon-64.png">',
        '<link rel="apple-touch-icon" href="/assets/brand/apple-touch-icon.png">',
        '<link rel="stylesheet" href="/assets/css/style.css">',
    ]
    if extra_meta:
        lines.append(extra_meta)
    if jsonld:
        lines.append(jsonld_block(jsonld))
    return "\n".join(lines)


def lang_menu(loc, path_rel):
    items = []
    for l in LOCALES:
        cur = ' aria-current="true"' if l == loc else ""
        items.append(
            f'<a href="{esc(href(l, path_rel))}" hreflang="{l}"{cur}>'
            f'<span class="lang-code">{l.upper()}</span><span>{esc(SITE["localeNames"][l])}</span></a>'
        )
    short = {"ko": "KO", "en": "EN", "ja": "JA", "es": "ES"}[loc]
    return (
        '<details class="lang-menu">'
        f'<summary aria-label="{esc(L(loc, "language"))}">{icon("globe", 18)}<span class="lang-cur">{short}</span>'
        f'<span class="lang-full">{esc(SITE["localeNames"][loc])}</span></summary>'
        f'<div class="lang-panel">{"".join(items)}</div>'
        "</details>"
    )


def header(loc, path_rel, active=""):
    nav_items = [
        ("apps", href(loc, "apps/"), L(loc, "apps")),
        ("categories", href(loc, "categories/"), L(loc, "categories")),
        ("about", href(loc, "about/"), L(loc, "about")),
        ("contact", href(loc, "contact/"), L(loc, "contact")),
    ]
    nav = "".join(
        f'<a class="nav-link{" is-active" if key == active else ""}" href="{u}">{esc(label)}</a>'
        for key, u, label in nav_items
    )
    mnav = "".join(f'<a href="{u}">{esc(label)}</a>' for _, u, label in nav_items)
    home = href(loc, "")
    return f"""<a class="skip-link" href="#main">{esc(L(loc, "skip"))}</a>
<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="{home}" aria-label="{esc(BRAND)} {esc(L(loc, "home"))}">
      <img class="brand-logo" src="/assets/brand/logo-180.png" alt="" width="40" height="40" loading="eager" decoding="async">
      <span class="brand-text"><strong>{esc(BRAND)}</strong><small>{esc(L(loc, "brandTagline"))}</small></span>
      <span class="brand-pill">{esc(L(loc, "brandPill"))}</span>
    </a>
    <nav class="main-nav" aria-label="{esc(L(loc, "menu"))}">{nav}</nav>
    <div class="header-actions">
      <a class="icon-btn" href="{href(loc, "search/")}" aria-label="{esc(L(loc, "search"))}">{icon("search", 19)}</a>
      {lang_menu(loc, path_rel)}
      <details class="mnav">
        <summary class="icon-btn" aria-label="{esc(L(loc, "menu"))}">{icon("menu", 20)}</summary>
        <nav class="mnav-panel" aria-label="{esc(L(loc, "menu"))}">{mnav}
          <a class="mnav-search" href="{href(loc, "search/")}">{icon("search", 16)} {esc(L(loc, "search"))}</a>
        </nav>
      </details>
    </div>
  </div>
</header>"""


def footer(loc):
    ui = UI[loc]
    cat_links = "".join(
        f'<li><a href="{cat_href(loc, c["slug"])}">{esc(c["i18n"][loc]["name"])}</a></li>' for c in CATS
    )
    priv_links = "".join(
        f'<li><a href="/{a["privacy"]}">{esc(a["i18n"][loc]["name"])}</a></li>' for a in APPS[:5]
    )
    return f"""<footer class="site-footer">
  <div class="container footer-grid">
    <div class="footer-brand">
      <a class="brand brand-light" href="{href(loc, "")}">
        <img class="brand-logo" src="/assets/brand/logo-180.png" alt="" width="40" height="40" loading="eager" decoding="async">
        <strong>{esc(BRAND)}</strong>
      </a>
      <p>{esc(ui["brandTagline"])}</p>
      <a class="footer-mail" href="mailto:{EMAIL}">{icon("mail", 16)} {EMAIL}</a>
    </div>
    <div class="footer-col">
      <h3>{esc(ui["footerExplore"])}</h3>
      <ul>
        <li><a href="{href(loc, "apps/")}">{esc(ui["allApps"])}</a></li>
        {cat_links}
      </ul>
    </div>
    <div class="footer-col">
      <h3>{esc(ui["footerSite"])}</h3>
      <ul>
        <li><a href="{href(loc, "about/")}">{esc(ui["about"])}</a></li>
        <li><a href="{href(loc, "contact/")}">{esc(ui["contact"])}</a></li>
        <li><a href="{href(loc, "search/")}">{esc(ui["search"])}</a></li>
        <li><a href="{href(loc, "privacy-policy/")}">{esc(ui["privacy"])}</a></li>
        <li><a href="{href(loc, "terms/")}">{esc(ui["terms"])}</a></li>
      </ul>
    </div>
    <div class="footer-col">
      <h3>{esc(ui["footerPrivacyAll"])}</h3>
      <ul>
        {priv_links}
        <li><a href="{href(loc, "privacy-policy/")}">{esc(ui["viewAll"])} →</a></li>
      </ul>
    </div>
  </div>
  <div class="container footer-bottom">
    <p>{esc(ui["copyright"])}</p>
    <p class="footer-disc">{esc(ui["footerDisclaimer"])}</p>
  </div>
</footer>"""


def page(loc, path_rel, *, title, desc, keywords, og_image, body_class, body_data="",
         jsonld=None, noindex=False, active="", content="", footer_html=None, extra_meta=""):
    head = seo_head(loc, title=title, desc=desc, keywords=keywords, path_rel=path_rel,
                    og_image=og_image, jsonld=jsonld, noindex=noindex, extra_meta=extra_meta)
    return f"""<!doctype html>
<html lang="{SITE['htmlLang'][loc]}">
<head>
{head}
</head>
<body class="{body_class}"{body_data}>
{header(loc, path_rel, active)}
{content}
{footer_html if footer_html is not None else footer(loc)}
<script src="/assets/js/app.js" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Shared JSON-LD nodes
# ---------------------------------------------------------------------------

def ld_organization(loc):
    desc = {
        "ko": "Studio Bomi는 신앙·학습·퍼즐·반려동물·생산성·일상까지 작은 Android 앱을 만드는 개인 개발 스튜디오입니다.",
        "en": "Studio Bomi is an independent studio making small Android apps for faith, learning, puzzles, pets, productivity and everyday life.",
        "ja": "Studio Bomi は信仰・学習・パズル・ペット・生産性・暮らしまで、小さなAndroidアプリをつくる個人開発スタジオです。",
        "es": "Studio Bomi es un estudio independiente que crea pequeñas apps de Android para fe, aprendizaje, puzles, mascotas, productividad y vida diaria.",
    }[loc]
    return {
        "@type": "Organization",
        "@id": f"{BASE}/#organization",
        "name": BRAND,
        "url": f"{BASE}/",
        "email": EMAIL,
        "description": desc,
        "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/brand/logo-512.png", "width": 512, "height": 512},
        "sameAs": [PLAY_DEV],
    }


def ld_website(loc):
    return {
        "@type": "WebSite",
        "@id": f"{BASE}/#website",
        "name": BRAND,
        "url": f"{BASE}/{PREFIX[loc]}" if PREFIX[loc] else f"{BASE}/",
        "description": SITE["home"][loc]["seoDesc"],
        "inLanguage": SITE["htmlLang"][loc],
        "publisher": {"@id": f"{BASE}/#organization"},
    }


def ld_breadcrumb(items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(items)
        ],
    }


def ld_app_doc(app, loc, full=True):
    b = app["i18n"][loc]
    url = app_url(loc, app)
    node = {
        "@type": "SoftwareApplication",
        "@id": url + "#app",
        "name": b["name"],
        "url": url,
        "operatingSystem": "Android",
        "applicationCategory": app["schemaCategory"],
        "description": b["seoDesc"],
        "image": f"{BASE}/{app['icon']}",
        "inLanguage": "en" if loc == "en" else loc,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW", "availability": "https://schema.org/InStock"},
        "publisher": {"@id": f"{BASE}/#organization"},
        "audience": {"@type": "PeopleAudience", "suggestedMinAge": app["minAge"]},
        "softwareVersion": app["version"],
        "datePublished": app["releaseDate"],
        "dateModified": app["updatedAt"],
    }
    if b["altName"] and b["altName"] != b["name"]:
        node["alternateName"] = b["altName"]
    if app["status"] == "live":
        play = app["playUrl"] + ("&hl=en" if loc == "en" else "")
        node["downloadUrl"] = play
        node["installUrl"] = play
    if full:
        node["featureList"] = [f[1] for f in b["features"]]
        node["isAccessibleForFree"] = True
    return node


def ld_faq(qas, url):
    return {
        "@type": "FAQPage",
        "@id": url + "#faq",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in qas
        ],
    }


def ld_item_list(loc, apps, name):
    return {
        "@type": "ItemList",
        "name": name,
        "numberOfItems": len(apps),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": app_url(loc, a),
             "name": a["i18n"][loc]["name"]}
            for i, a in enumerate(apps)
        ],
    }


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------

def badge(loc, status, long=False):
    if status == "live":
        txt = L(loc, "liveLong") if long else L(loc, "liveShort")
        return f'<span class="badge badge-live">{esc(txt)}</span>'
    txt = L(loc, "reviewLong") if long else L(loc, "reviewShort")
    return f'<span class="badge badge-review">{esc(txt)}</span>'


def play_btn(loc, app, *, size="", pos="", label=None, ghost=False):
    b = app["i18n"][loc]
    label = label or (L(loc, "download") if app["status"] == "live" else L(loc, "viewOnPlay"))
    cls = "btn " + ("btn-ghost" if ghost else "btn-primary") + (" " + size if size else "")
    play = app["playUrl"] + ("&hl=en" if loc == "en" else "")
    return (f'<a class="{cls}" href="{esc(play)}" target="_blank" rel="noopener" '
            f'data-track="app_download_click" data-app="{app["slug"]}" data-pos="{pos or "cta"}" '
            f'aria-label="{esc(b["name"])} — {esc(label)}">{play_icon()}<span>{esc(label)}</span></a>')


def app_card(loc, app, *, show_track="app_click", extra_cls=""):
    b = app["i18n"][loc]
    cat = CAT_BY_SLUG.get(app["categories"][0], CATS[0])
    catname = cat["i18n"][loc]["name"]
    return f"""<article class="app-card{(' ' + extra_cls) if extra_cls else ''}" data-slug="{app['slug']}" data-status="{app['status']}" data-cat="{cat['slug']}">
  <a class="app-card-link" href="{app_href(loc, app)}" data-track="{show_track}" data-app="{app['slug']}">
    <div class="app-card-top">
      <img class="app-icon" src="{asset(app['icon'])}" alt="{esc(fmt(L(loc, 'iconAlt'), name=b['name']))}" width="60" height="60" loading="lazy" decoding="async">
      <div class="app-card-title"><h3>{esc(b['name'])}</h3><p class="app-sub">{esc(b['sub'])}</p></div>
      {badge(loc, app['status'])}
    </div>
    <p class="app-tagline">{esc(b['short'])}</p>
    <div class="app-card-foot">
      <span class="chip chip-cat">{esc(catname)}</span>
      <span class="app-more">{esc(L(loc, 'detail'))} <span aria-hidden="true">→</span></span>
    </div>
  </a>
</article>"""


def app_grid(loc, apps, cls="", track="app_click"):
    return f'<div class="app-grid{" " + cls if cls else ""}">\n' + "\n".join(app_card(loc, a, show_track=track) for a in apps) + "\n</div>"


def cat_card(loc, cat, apps_in_cat):
    ci = cat["i18n"][loc]
    icons = "".join(
        f'<img src="{asset(a["icon"])}" alt="" width="28" height="28" loading="lazy">' for a in apps_in_cat[:4]
    )
    return f"""<a class="cat-card" href="{cat_href(loc, cat['slug'])}" data-track="category_click" data-cat="{cat['slug']}" style="--a:{cat['colors'][0]};--b:{cat['colors'][1]}">
  <span class="cat-emoji" aria-hidden="true">{cat['emoji']}</span>
  <span class="cat-body">
    <span class="cat-head"><strong>{esc(ci['name'])}</strong><span class="cat-count">{esc(fmt(L(loc, 'countApps'), n=len(apps_in_cat)))}</span></span>
    <span class="cat-tagline">{esc(ci['tagline'])}</span>
    <span class="cat-icons" aria-hidden="true">{icons}</span>
  </span>
</a>"""


def apps_in_category(cat_slug):
    return [a for a in APPS if cat_slug in a["categories"]]


def app_screenshots(loc, app):
    return [s.replace("{loc}", loc) for s in app["screenshots"]]


def related_apps(app, n=4):
    out = []
    for slug in app.get("related", []):
        if slug in APP_BY_SLUG and slug != app["slug"] and slug not in [o["slug"] for o in out]:
            out.append(APP_BY_SLUG[slug])
    if len(out) < n:
        cat = app["categories"][0]
        for a in apps_in_category(cat):
            if a["slug"] != app["slug"] and a["slug"] not in [o["slug"] for o in out]:
                out.append(a)
            if len(out) >= n:
                break
    if len(out) < n:
        for a in APPS:
            if a["slug"] != app["slug"] and a["slug"] not in [o["slug"] for o in out]:
                out.append(a)
            if len(out) >= n:
                break
    return out[:n]


# ---------------------------------------------------------------------------
# Home page
# ---------------------------------------------------------------------------

def popular_apps():
    return [a for a in APPS if a["popular"]][:6]


def latest_apps():
    return sorted(APPS, key=lambda a: (a["releaseDate"], a["order"]), reverse=True)[:6]


def featured_apps():
    return [a for a in APPS if a["featured"]]


def recommended_apps(exclude=(), n=3):
    out = []
    for a in APPS:
        if a["slug"] in exclude:
            continue
        if a.get("recommended"):
            out.append(a)
        if len(out) >= n:
            break
    return out


def hero_orbit(loc):
    """App icon constellation for the home hero."""
    picks = ["daily-sudoku", "bible-companion", "daily-pet", "daily-note", "daily-sutra", "daily-greetings", "pixel-art"]
    pos = ["o1", "o2", "o3", "o4", "o5", "o6", "o7"]
    out = []
    for i, slug in enumerate(picks):
        a = APP_BY_SLUG.get(slug)
        if not a:
            continue
        out.append(
            f'<a class="orbit-item {pos[i]}" href="{app_href(loc, a)}" style="--d:{i * 0.45:.2f}s" '
            f'aria-label="{esc(a["i18n"][loc]["name"])}">'
            f'<img src="{asset(a["icon"])}" alt="" width="120" height="120" loading="eager" decoding="async"></a>'
        )
    return '<div class="icon-orbit" aria-hidden="true">' + "".join(out) + "</div>"


def spotlight_card(loc, app):
    b = app["i18n"][loc]
    shots = app_screenshots(loc, app)[:2]
    chips = "".join(f'<span class="chip chip-strong">{esc(c)}</span>' for c in b["chips"])
    imgs = "".join(
        f'<img class="spot-shot spot-shot-{i + 1}" src="{asset(s)}" alt="{esc(fmt(L(loc, "shotAlt"), name=b["name"], n=i + 1))}" width="150" height="267" loading="lazy" decoding="async">'
        for i, s in enumerate(shots)
    )
    return f"""<article class="spot-card" style="--a:{app['colors'][0]};--b:{app['colors'][1]}">
  <div class="spot-copy">
    <div class="spot-head">
      <img class="app-icon" src="{asset(app['icon'])}" alt="{esc(fmt(L(loc, 'iconAlt'), name=b['name']))}" width="56" height="56" loading="lazy">
      <div><span class="spot-badge">{esc(L(loc, 'recTitle'))}</span><h3>{esc(b['name'])}</h3></div>
    </div>
    <p class="spot-tagline">{esc(b['tagline'])}</p>
    <div class="chip-row">{chips}</div>
    <div class="spot-actions">
      {play_btn(loc, app, size="btn-sm", pos="spot")}
      <a class="btn btn-ghost btn-sm" href="{app_href(loc, app)}" data-track="related_app_click" data-app="{app['slug']}">{esc(L(loc, 'detail'))}</a>
    </div>
  </div>
  <div class="spot-shots">{imgs}</div>
</article>"""


def build_home(loc):
    ui = UI[loc]
    hm = SITE["home"][loc]
    path = ""
    url = loc_url(loc, "")
    hl = ui["highlights"]
    hl_html = "".join(
        f'<div class="hl-card"><span class="hl-emoji" aria-hidden="true">{e}</span><div><strong>{esc(t)}</strong><p>{esc(fmt(d, live=LIVE_COUNT, review=REVIEW_COUNT))}</p></div></div>'
        for e, t, d in hl
    )
    pop = popular_apps()
    lat = latest_apps()
    feat = featured_apps()
    rec = recommended_apps(exclude=[a["slug"] for a in feat], n=3)
    cat_cards = "".join(cat_card(loc, c, apps_in_category(c["slug"])) for c in CATS)
    faq = "".join(
        f'<details class="faq-item"{(" open" if i == 0 else "")}><summary>{esc(q)}</summary><p>{esc(fmt(a, total=TOTAL))}</p></details>'
        for i, (q, a) in enumerate(ui["faqHome"])
    )
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            ld_organization(loc),
            ld_website(loc),
            {"@type": "CollectionPage", "@id": url + "#webpage", "url": url, "name": hm["seoTitle"],
             "description": hm["seoDesc"], "inLanguage": SITE["htmlLang"][loc],
             "isPartOf": {"@id": f"{BASE}/#website"}, "about": {"@id": f"{BASE}/#organization"}},
            ld_item_list(loc, APPS, ui["allApps"]),
            ld_faq(ui["faqHome"], url),
        ],
    }
    quick = [
        (href(loc, "apps/"), ui["allApps"]),
        (href(loc, "categories/"), ui["browseCats"]),
        (href(loc, "about/"), ui["about"]),
        (href(loc, "contact/"), ui["contact"]),
        (href(loc, "privacy-policy/"), ui["privacy"]),
        (href(loc, "terms/"), ui["terms"]),
    ]
    quick_html = "".join(f'<a class="quick-link" href="{u}">{esc(t)} {icon("arrow", 14)}</a>' for u, t in quick)

    content = f"""<main id="main">
  <section class="hero">
    <div class="container hero-grid">
      <div class="hero-copy">
        <span class="eyebrow">☁️ {esc(BRAND)} · {esc(ui['brandPill'])}</span>
        <h1>{md_hl(UI[loc]['homeH1'])}</h1>
        <p class="hero-lead">{esc(ui['homeLead'])}</p>
        <form class="hero-search" action="{href(loc, 'search/')}" method="get" role="search">
          {icon('search', 20)}
          <input type="search" name="q" placeholder="{esc(ui['searchPlaceholder'])}" aria-label="{esc(ui['search'])}" autocomplete="off">
          <button type="submit" class="btn btn-primary">{esc(ui['homeSearchButton'])}</button>
        </form>
        <p class="hero-hint">{esc(ui['homeSearchHint'])}</p>
        <div class="hero-stats">
          <div class="stat"><strong>{TOTAL}</strong><span>{esc(ui['statApps'])}</span></div>
          <div class="stat"><strong>{LIVE_COUNT}</strong><span>{esc(ui['statLive'])}</span></div>
          <div class="stat"><strong>{len(LOCALES)}</strong><span>{esc(ui['statLangs'])}</span></div>
        </div>
      </div>
      <div class="hero-visual">{hero_orbit(loc)}</div>
    </div>
  </section>

  <section class="section" id="popular" aria-labelledby="t-popular">
    <div class="container">
      <div class="section-head">
        <div><p class="section-eyebrow">Popular</p><h2 id="t-popular">{esc(ui['popularTitle'])}</h2><p class="section-sub">{esc(ui['popularSub'])}</p></div>
        <a class="section-link" href="{href(loc, 'apps/')}">{esc(ui['viewAll'])} {icon('arrow', 14)}</a>
      </div>
      {app_grid(loc, pop)}
    </div>
  </section>

  <section class="section section-tint" id="latest" aria-labelledby="t-latest">
    <div class="container">
      <div class="section-head">
        <div><p class="section-eyebrow">New</p><h2 id="t-latest">{esc(ui['latestTitle'])}</h2><p class="section-sub">{esc(ui['latestSub'])}</p></div>
        <a class="section-link" href="{href(loc, 'apps/')}">{esc(ui['viewAll'])} {icon('arrow', 14)}</a>
      </div>
      {app_grid(loc, lat)}
    </div>
  </section>

  <section class="section" id="categories" aria-labelledby="t-cats">
    <div class="container">
      <div class="section-head">
        <div><p class="section-eyebrow">Categories</p><h2 id="t-cats">{esc(ui['catTitle'])}</h2><p class="section-sub">{esc(ui['catSub'])}</p></div>
        <a class="section-link" href="{href(loc, 'categories/')}">{esc(ui['viewAll'])} {icon('arrow', 14)}</a>
      </div>
      <div class="cat-grid">{cat_cards}</div>
    </div>
  </section>

  <section class="section section-tint" id="recommended" aria-labelledby="t-rec">
    <div class="container">
      <div class="section-head">
        <div><p class="section-eyebrow">Picks</p><h2 id="t-rec">{esc(ui['recTitle'])}</h2><p class="section-sub">{esc(ui['recSub'])}</p></div>
        <a class="section-link" href="{href(loc, 'apps/')}">{esc(ui['viewAll'])} {icon('arrow', 14)}</a>
      </div>
      <div class="spot-grid">{''.join(spotlight_card(loc, a) for a in feat)}</div>
      {app_grid(loc, rec, 'app-grid-3')}
    </div>
  </section>

  <section class="section" id="search" aria-labelledby="t-search">
    <div class="container">
      <div class="search-banner">
        <div class="search-banner-copy">
          <p class="section-eyebrow">Search</p>
          <h2 id="t-search">{esc(ui['searchTitle'])}</h2>
          <p class="section-sub">{esc(ui['searchSub'])}</p>
          <form class="hero-search" action="{href(loc, 'search/')}" method="get" role="search">
            {icon('search', 20)}
            <input type="search" name="q" placeholder="{esc(ui['searchPlaceholder'])}" aria-label="{esc(ui['search'])}" autocomplete="off">
            <button type="submit" class="btn btn-primary">{esc(ui['homeSearchButton'])}</button>
          </form>
          <div class="chip-row search-chips">
            {"".join(f'<a class="chip chip-link" href="{cat_href(loc, c["slug"])}" data-track="category_click" data-cat="{c["slug"]}">{c["emoji"]} {esc(c["i18n"][loc]["name"])}</a>' for c in CATS)}
          </div>
        </div>
      </div>
    </div>
  </section>

  <section class="section section-tint" id="about" aria-labelledby="t-about">
    <div class="container about-grid">
      <div class="about-copy">
        <p class="section-eyebrow">About</p>
        <h2 id="t-about">{esc(ui['aboutTitle'])}</h2>
        <p class="about-text">{esc(ui['aboutText'])}</p>
        <a class="btn btn-ghost" href="{href(loc, 'about/')}">{esc(ui['aboutMore'])} {icon('arrow', 14)}</a>
        <div class="quick-links"><span class="quick-title">{esc(ui['quickTitle'])}</span>{quick_html}</div>
      </div>
      <div class="hl-grid">{hl_html}</div>
    </div>
  </section>

  <section class="section" id="faq" aria-labelledby="t-faq">
    <div class="container narrow">
      <div class="section-head">
        <div><p class="section-eyebrow">FAQ</p><h2 id="t-faq">{esc(ui['faqTitle'])}</h2></div>
      </div>
      <div class="faq">{faq}</div>
    </div>
  </section>
</main>"""
    return page(loc, path, title=hm["seoTitle"], desc=hm["seoDesc"], keywords=hm["keywords"],
                og_image=f"assets/og/home-{loc}.png", body_class="page-home",
                body_data=' data-page="home"', jsonld=jsonld, active="", content=content)


# ---------------------------------------------------------------------------
# Apps list / category / categories index / search
# ---------------------------------------------------------------------------

def filter_bar(loc, *, current_cat="all"):
    ui = UI[loc]
    chips = f'<a class="chip chip-filter{" is-active" if current_cat == "all" else ""}" href="{href(loc, "apps/")}">{esc(ui["filterAll"])}</a>' + "".join(
        f'<a class="chip chip-filter{" is-active" if current_cat == c["slug"] else ""}" href="{cat_href(loc, c["slug"])}">{c["emoji"]} {esc(c["i18n"][loc]["name"])}</a>'
        for c in CATS
    )
    status = (
        f'<div class="status-filter" role="group" aria-label="{esc(ui["status"])}">'
        f'<button type="button" class="seg is-active" data-status-filter="all">{esc(ui["filterAll"])}</button>'
        f'<button type="button" class="seg" data-status-filter="live">{esc(ui["filterLive"])}</button>'
        f'<button type="button" class="seg" data-status-filter="review">{esc(ui["filterReview"])}</button>'
        f"</div>"
    )
    return f"""<div class="toolbar">
  <div class="toolbar-search">{icon('search', 18)}<input id="appSearch" type="search" placeholder="{esc(ui['searchPlaceholder'])}" aria-label="{esc(ui['search'])}" autocomplete="off"></div>
  {status}
  <div class="chip-row filter-chips">{chips}</div>
</div>"""


def build_apps(loc):
    ui = UI[loc]
    path = "apps/"
    url = loc_url(loc, path)
    title = {"ko": f"전체 앱 — Studio Bomi가 만든 안드로이드 앱 {TOTAL}종", "en": f"All Apps — {TOTAL} Android Apps by Studio Bomi",
             "ja": f"すべてのアプリ — Studio Bomi のAndroidアプリ{TOTAL}種", "es": f"Todas las apps — {TOTAL} apps de Android de Studio Bomi"}[loc]
    desc = ui["appsLead"]
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "@id": url + "#webpage", "url": url, "name": title, "description": desc,
             "inLanguage": SITE["htmlLang"][loc], "isPartOf": {"@id": f"{BASE}/#website"}},
            ld_item_list(loc, APPS, ui["allApps"]),
            ld_breadcrumb([(ui["home"], loc_url(loc, "")), (ui["allApps"], url)]),
        ],
    }
    content = f"""<main id="main">
  <section class="page-hero">
    <div class="container">
      <nav class="breadcrumb" aria-label="Breadcrumb"><a href="{href(loc, '')}">{esc(ui['home'])}</a><span aria-hidden="true">›</span><span aria-current="page">{esc(ui['allApps'])}</span></nav>
      <h1>{esc(ui['appsH1'])}</h1>
      <p class="page-lead">{esc(ui['appsLead'])}</p>
    </div>
  </section>
  <section class="section section-tight">
    <div class="container">
      {filter_bar(loc, current_cat='all')}
      <p class="result-count" id="resultCount">{esc(fmt(ui['countApps'], n=TOTAL))}</p>
      {app_grid(loc, APPS)}
      <p class="empty-state" id="emptyState" hidden>{esc(ui['emptySearch'])}</p>
    </div>
  </section>
</main>"""
    return page(loc, path, title=title, desc=desc, keywords=SITE["home"][loc]["keywords"],
                og_image=f"assets/og/home-{loc}.png", body_class="page-apps",
                body_data=' data-page="apps"', jsonld=jsonld, active="apps", content=content)


def build_category(loc, cat):
    ui = UI[loc]
    ci = cat["i18n"][loc]
    apps = apps_in_category(cat["slug"])
    path = f"category/{cat['slug']}/"
    url = loc_url(loc, path)
    title = {"ko": f"{ci['name']} 앱 — Studio Bomi", "en": f"{ci['name']} Apps — Studio Bomi",
             "ja": f"{ci['name']} のアプリ — Studio Bomi", "es": f"Apps de {ci['name']} — Studio Bomi"}[loc]
    desc = ci["desc"]
    if len(desc) < 70:
        desc = f"{desc} {BRAND}"
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "@id": url + "#webpage", "url": url, "name": title, "description": desc,
             "inLanguage": SITE["htmlLang"][loc], "isPartOf": {"@id": f"{BASE}/#website"}},
            ld_item_list(loc, apps, ci["name"]),
            ld_breadcrumb([(ui["home"], loc_url(loc, "")), (ui["categories"], loc_url(loc, "categories/")), (ci["name"], url)]),
        ],
    }
    others = [c for c in CATS if c["slug"] != cat["slug"]]
    other_cards = "".join(cat_card(loc, c, apps_in_category(c["slug"])) for c in others)
    content = f"""<main id="main">
  <section class="page-hero" style="--a:{cat['colors'][0]};--b:{cat['colors'][1]}">
    <div class="container">
      <nav class="breadcrumb" aria-label="Breadcrumb"><a href="{href(loc, '')}">{esc(ui['home'])}</a><span aria-hidden="true">›</span><a href="{href(loc, 'categories/')}">{esc(ui['categories'])}</a><span aria-hidden="true">›</span><span aria-current="page">{esc(ci['name'])}</span></nav>
      <div class="cat-hero">
        <span class="cat-emoji cat-emoji-lg" aria-hidden="true">{cat['emoji']}</span>
        <div><h1>{esc(ci['name'])}</h1><p class="page-lead">{esc(ci['desc'])}</p></div>
      </div>
    </div>
  </section>
  <section class="section section-tight">
    <div class="container">
      <p class="result-count">{esc(fmt(ui['countApps'], n=len(apps)))}</p>
      {app_grid(loc, apps)}
    </div>
  </section>
  <section class="section section-tint">
    <div class="container">
      <div class="section-head"><div><h2>{esc(ui['otherCats'])}</h2></div><a class="section-link" href="{href(loc, 'categories/')}">{esc(ui['viewAll'])} {icon('arrow', 14)}</a></div>
      <div class="cat-grid">{other_cards}</div>
    </div>
  </section>
</main>"""
    return page(loc, path, title=title, desc=desc, keywords=[ci["name"], cat["slug"], BRAND],
                og_image=f"assets/og/home-{loc}.png", body_class="page-category",
                body_data=' data-page="category"', jsonld=jsonld, active="categories", content=content)


def build_categories(loc):
    ui = UI[loc]
    path = "categories/"
    url = loc_url(loc, path)
    title = {"ko": "카테고리별 앱 — Studio Bomi", "en": "Categories — Studio Bomi Apps",
             "ja": "カテゴリー別アプリ — Studio Bomi", "es": "Categorías — apps de Studio Bomi"}[loc]
    desc = {"ko": "신앙·묵상, 학습·교육, 게임·퍼즐, 반려동물, 생산성·노트, 일상·기록 — Studio Bomi 앱을 6개 카테고리로 나눠 살펴보세요.",
            "en": "Faith & Devotion, Learning & Kids, Games & Puzzles, Pets, Productivity & Notes, Everyday & Lifestyle — browse Studio Bomi apps by 6 categories.",
            "ja": "信仰・黙想、学習・教育、ゲーム・パズル、ペット、生産性・ノート、暮らし・記録 — Studio Bomi のアプリを6つのカテゴリーから探せます。",
            "es": "Fe y devoción, Aprendizaje y niños, Juegos y puzles, Mascotas, Productividad y notas y Vida diaria: explora las apps de Studio Bomi por 6 categorías."}[loc]
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "@id": url + "#webpage", "url": url, "name": title, "description": desc,
             "inLanguage": SITE["htmlLang"][loc], "isPartOf": {"@id": f"{BASE}/#website"}},
            {"@type": "ItemList", "name": ui["categories"], "numberOfItems": len(CATS),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": c["i18n"][loc]["name"], "url": cat_url(loc, c["slug"])} for i, c in enumerate(CATS)]},
            ld_breadcrumb([(ui["home"], loc_url(loc, "")), (ui["categories"], url)]),
        ],
    }
    cards = "".join(cat_card(loc, c, apps_in_category(c["slug"])) for c in CATS)
    content = f"""<main id="main">
  <section class="page-hero">
    <div class="container">
      <nav class="breadcrumb" aria-label="Breadcrumb"><a href="{href(loc, '')}">{esc(ui['home'])}</a><span aria-hidden="true">›</span><span aria-current="page">{esc(ui['categories'])}</span></nav>
      <h1>{esc(ui['browseCats'])}</h1>
      <p class="page-lead">{esc(desc)}</p>
    </div>
  </section>
  <section class="section section-tight">
    <div class="container"><div class="cat-grid cat-grid-lg">{cards}</div></div>
  </section>
</main>"""
    return page(loc, path, title=title, desc=desc, keywords=[ui["categories"], BRAND] + [c["i18n"][loc]["name"] for c in CATS],
                og_image=f"assets/og/home-{loc}.png", body_class="page-category",
                body_data=' data-page="categories"', jsonld=jsonld, active="categories", content=content)


def build_search(loc):
    ui = UI[loc]
    path = "search/"
    title = {"ko": "앱 검색 — Studio Bomi", "en": "Search apps — Studio Bomi", "ja": "アプリ検索 — Studio Bomi", "es": "Buscar apps — Studio Bomi"}[loc]
    desc = ui["searchLead"]
    content = f"""<main id="main">
  <section class="page-hero">
    <div class="container">
      <nav class="breadcrumb" aria-label="Breadcrumb"><a href="{href(loc, '')}">{esc(ui['home'])}</a><span aria-hidden="true">›</span><span aria-current="page">{esc(ui['searchH1'])}</span></nav>
      <h1>{esc(ui['searchH1'])}</h1>
      <p class="page-lead">{esc(ui['searchLead'])}</p>
      <form class="hero-search search-page-form" id="searchForm" action="{href(loc, 'search/')}" method="get" role="search">
        {icon('search', 20)}
        <input id="searchQuery" type="search" name="q" placeholder="{esc(ui['searchPlaceholder'])}" aria-label="{esc(ui['search'])}" autocomplete="off">
        <button type="submit" class="btn btn-primary">{esc(ui['homeSearchButton'])}</button>
      </form>
      <p class="result-count" id="searchCount" aria-live="polite"></p>
    </div>
  </section>
  <section class="section section-tight">
    <div class="container">
      <p class="search-start" id="searchStart">{esc(ui['searchStart'])}</p>
      <div class="app-grid" id="searchResults"></div>
      <div class="empty-state" id="searchEmpty" hidden>
        <p id="searchEmptyText"></p>
        <a class="btn btn-ghost" href="{href(loc, 'apps/')}">{esc(ui['goApps'])} {icon('arrow', 14)}</a>
      </div>
    </div>
  </section>
</main>"""
    return page(loc, path, title=title, desc=desc, keywords=[ui["search"], ui["apps"], BRAND],
                og_image=f"assets/og/home-{loc}.png", body_class="page-search",
                body_data=f' data-page="search" data-locale="{loc}"',
                jsonld=None, noindex=True, active="", content=content)


# ---------------------------------------------------------------------------
# App detail page
# ---------------------------------------------------------------------------

def build_detail(loc, app):
    ui = UI[loc]
    b = app["i18n"][loc]
    path = f"apps/{app['slug']}/"
    url = loc_url(loc, path)
    cat = CAT_BY_SLUG.get(app["categories"][0], CATS[0])
    ci = cat["i18n"][loc]
    shots = app_screenshots(loc, app)
    play = app["playUrl"] + ("&hl=en" if loc == "en" else "")
    privacy_href = "/" + app["privacy"]
    style = f"--a:{app['colors'][0]};--b:{app['colors'][1]}"

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            ld_organization(loc),
            ld_website(loc),
            ld_app_doc(app, loc, full=True),
            ld_faq(b["faqs"], url),
            ld_breadcrumb([
                (ui["home"], loc_url(loc, "")),
                (ui["allApps"], loc_url(loc, "apps/")),
                (ci["name"], cat_url(loc, cat["slug"])),
                (b["name"], url),
            ]),
        ],
    }

    chips = "".join(f'<span class="chip chip-strong">{esc(c)}</span>' for c in b["chips"])
    features = "".join(
        f'<div class="feature"><span class="feat-emoji" aria-hidden="true">{esc(f[0])}</span><div><h3>{esc(f[1])}</h3><p>{esc(f[2])}</p></div></div>'
        for f in b["features"]
    )
    ticks = "".join(f'<li><span class="tick" aria-hidden="true">✓</span><span>{esc(w)}</span></li>' for w in b["forWhom"])
    steps = [f'<li class="step"><div><p>{esc(t)}</p></div></li>' for t in b.get("tips", [])]
    install_steps = "".join(
        f'<li class="step"><div><p>{esc(fmt(s, name=b["name"]))}</p></div></li>' for s in ui["installSteps"]
    )
    strengths_list = "".join(f'<li><span class="tick" aria-hidden="true">✓</span><span>{esc(f[1])}</span></li>' for f in b["features"])
    diffs = "".join(f'<li class="diff-item"><span class="diff-mark" aria-hidden="true">✦</span><span>{esc(d)}</span></li>' for d in b["diffs"])
    faqs = "".join(
        f'<details class="faq-item"{(" open" if i == 0 else "")}><summary>{esc(q)}</summary><p>{esc(a)}</p></details>'
        for i, (q, a) in enumerate(b["faqs"])
    )
    rel = related_apps(app, 4)
    rel_html = app_grid(loc, rel, "app-grid-4", track="related_app_click")
    shot_html = "".join(
        f'<a class="shot" href="{asset(s)}" target="_blank" rel="noopener" aria-label="{esc(fmt(L(loc, "shotAlt"), name=b["name"], n=i + 1))}">'
        f'<img src="{asset(s)}" alt="{esc(fmt(L(loc, "shotAlt"), name=b["name"], n=i + 1))}" width="560" height="996" loading="{"eager" if i < 2 else "lazy"}" decoding="async"></a>'
        for i, s in enumerate(shots)
    )
    review_note = f'<p class="review-note">{esc(ui["reviewNote"])}</p>' if app["status"] != "live" else ""
    status_long = badge(loc, app["status"], long=True)

    info_rows = [
        (ui["category"], f'<a href="{cat_href(loc, cat["slug"])}">{esc(ci["name"])}</a>'),
        (ui["age"], esc(b["audienceLabel"])),
        (ui["langs"], esc(b["langsLabel"])),
        (ui["price"], esc(b["priceLabel"])),
        (ui["version"], esc(app["version"])),
        (ui["updated"], esc(app["updatedAt"])),
        (ui["status"], esc(ui["liveLong"] if app["status"] == "live" else ui["reviewLong"])),
        (ui["developer"], esc(BRAND)),
        (ui["contact"], f'<a href="mailto:{EMAIL}">{EMAIL}</a>'),
        (ui["privacy"], f'<a href="{privacy_href}">{esc(ui["infoPrivacy"])}</a>'),
    ]
    info_dl = "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in info_rows)

    toc = [
        ("#features", ui["features"]),
        ("#problem", ui["problem"]),
        ("#audience", ui["audience"]),
        ("#howto", ui["howto"]),
        ("#strengths", ui["strengths"]),
        ("#diff", ui["diff"]),
        ("#install", ui["install"]),
        ("#faq", ui["faq"]),
        ("#related", ui["related"]),
    ]
    toc_html = "".join(f'<a href="{h}">{esc(t)}</a>' for h, t in toc)

    content = f"""<main id="main" style="{style}">
  <div class="container">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="{href(loc, '')}">{esc(ui['home'])}</a><span aria-hidden="true">›</span>
      <a href="{href(loc, 'apps/')}">{esc(ui['allApps'])}</a><span aria-hidden="true">›</span>
      <a href="{cat_href(loc, cat['slug'])}">{esc(ci['name'])}</a><span aria-hidden="true">›</span>
      <span aria-current="page">{esc(b['name'])}</span>
    </nav>

    <section class="detail-hero" aria-labelledby="app-title">
      <div class="detail-hero-copy">
        <div class="badge-row">{status_long}<a class="chip chip-cat" href="{cat_href(loc, cat['slug'])}">{cat['emoji']} {esc(ci['name'])}</a></div>
        <div class="detail-head">
          <img class="detail-icon" src="{asset(app['icon'])}" alt="{esc(fmt(L(loc, 'iconAlt'), name=b['name']))}" width="96" height="96" loading="eager" decoding="async">
          <div>
            <h1 id="app-title">{esc(b['name'])}</h1>
            <p class="alt-name">{esc(b['altName'])} · {esc(b['sub'])}</p>
          </div>
        </div>
        <p class="detail-tagline">{esc(b['tagline'])}</p>
        <p class="detail-lead">{esc(b['lead'])}</p>
        <div class="meta-pills">
          <span class="pill">🎂 {esc(b['audienceLabel'])}</span>
          <span class="pill">🌐 {esc(b['langsLabel'])}</span>
          <span class="pill">🏷️ {esc(b['priceLabel'])}</span>
          <span class="pill pill-pkg">📦 {esc(app['package'])}</span>
        </div>
        <div class="hero-actions">
          {play_btn(loc, app, size="btn-lg", pos="hero")}
          <a class="btn btn-ghost" href="#shots">{esc(ui['heroScreenshots'])}</a>
          <a class="btn btn-link" href="{privacy_href}">{esc(ui['privacy'])}</a>
        </div>
        {review_note}
      </div>
      <div class="detail-hero-shots" id="shots">
        <div class="shots">{shot_html}</div>
      </div>
    </section>

    <nav class="quick-nav" aria-label="{esc(ui['quickNav'])}">
      <span class="quick-nav-label">{esc(ui['quickNav'])}</span>
      <div class="quick-nav-links">{toc_html}</div>
    </nav>

    <div class="detail-layout">
      <div class="detail-main">
        <section class="panel" id="features" aria-labelledby="h-features">
          <h2 id="h-features">{esc(ui['features'])}</h2>
          <div class="chip-row">{chips}</div>
          <div class="features">{features}</div>
        </section>

        <div class="cta-band" role="complementary">
          <img src="{asset(app['icon'])}" alt="" width="52" height="52" loading="lazy">
          <div class="cta-band-copy"><strong>{esc(ui['midCtaTitle'])}</strong><p>{esc(ui['midCtaText'])}</p></div>
          {play_btn(loc, app, pos="mid")}
        </div>

        <section class="panel" id="problem" aria-labelledby="h-problem">
          <h2 id="h-problem">{esc(ui['problem'])}</h2>
          <p class="problem-text">{esc(b['problem'])}</p>
        </section>

        <section class="panel" id="audience" aria-labelledby="h-audience">
          <h2 id="h-audience">{esc(ui['audience'])}</h2>
          <ul class="tick-list">{ticks}</ul>
        </section>

        <section class="panel" id="howto" aria-labelledby="h-howto">
          <h2 id="h-howto">{esc(ui['howto'])}</h2>
          <ol class="steps">{''.join(steps)}</ol>
        </section>

        <section class="panel" id="strengths" aria-labelledby="h-strengths">
          <h2 id="h-strengths">{esc(ui['strengths'])}</h2>
          <ul class="check-grid">{strengths_list}</ul>
        </section>

        <section class="panel" id="diff" aria-labelledby="h-diff">
          <h2 id="h-diff">{esc(ui['diff'])}</h2>
          <ul class="diff-list">{diffs}</ul>
        </section>

        <section class="panel" id="install" aria-labelledby="h-install">
          <h2 id="h-install">{esc(ui['install'])}</h2>
          <ol class="steps">{install_steps}</ol>
          <div class="install-cta">{play_btn(loc, app, pos="install")}<a class="btn btn-ghost" href="{privacy_href}">{esc(ui['privacy'])}</a></div>
        </section>

        <section class="panel" id="faq" aria-labelledby="h-faq">
          <h2 id="h-faq">{esc(ui['faq'])}</h2>
          <div class="faq">{faqs}</div>
        </section>
      </div>

      <aside class="detail-side" aria-label="{esc(ui['info'])}">
        <div class="side-sticky">
          <section class="panel side-download">
            <div class="side-app">
              <img src="{asset(app['icon'])}" alt="" width="52" height="52" loading="lazy">
              <div><strong>{esc(b['name'])}</strong><span>{esc(b['sub'])}</span></div>
            </div>
            {badge(loc, app['status'])}
            <a class="btn btn-primary btn-block" href="{esc(play)}" target="_blank" rel="noopener" data-track="app_download_click" data-app="{app['slug']}" data-pos="side">{play_icon()}<span>{esc(L(loc, 'download') if app['status'] == 'live' else L(loc, 'viewOnPlay'))}</span></a>
            {review_note}
            <dl class="info-dl">{info_dl}</dl>
          </section>
        </div>
      </aside>
    </div>

    <section class="related" id="related" aria-labelledby="h-related">
      <div class="section-head">
        <div><p class="section-eyebrow">More</p><h2 id="h-related">{esc(ui['related'])}</h2></div>
        <a class="section-link" href="{href(loc, 'apps/')}">{esc(ui['viewAll'])} {icon('arrow', 14)}</a>
      </div>
      {rel_html}
    </section>

    <div class="cta-band cta-band-lg" role="complementary">
      <img src="{asset(app['icon'])}" alt="" width="64" height="64" loading="lazy">
      <div class="cta-band-copy"><strong>{esc(fmt(ui['ctaTitle'], name=b['name']))}</strong><p>{esc(ui['ctaText'])}</p></div>
      {play_btn(loc, app, size="btn-lg", pos="bottom")}
    </div>
  </div>
</main>
<div class="mobile-cta">
  <img src="{asset(app['icon'])}" alt="" width="36" height="36" loading="lazy" decoding="async">
  <div><strong>{esc(b['name'])}</strong><span>{esc(b['priceLabel'])}</span></div>
  {play_btn(loc, app, size="btn-sm", pos="mobile")}
</div>"""
    return page(loc, path, title=b["seoTitle"], desc=b["seoDesc"], keywords=b["keywords"] + [b["name"], BRAND],
                og_image=f"assets/og/{app['slug']}-{loc}.png", body_class="page-detail",
                body_data=f' data-page="app" data-app="{app["slug"]}" data-locale="{loc}"',
                jsonld=jsonld, active="apps", content=content)


# ---------------------------------------------------------------------------
# Static pages (about / contact / privacy-policy / terms)
# ---------------------------------------------------------------------------

def build_static(loc, key):
    pg = SITE["pages"][key][loc]
    ui = UI[loc]
    path = {"about": "about/", "contact": "contact/", "privacy": "privacy-policy/", "terms": "terms/"}[key]
    url = loc_url(loc, path)
    crumbs = [(ui["home"], loc_url(loc, "")), (pg["h1"], url)]
    if key == "privacy":
        pg_type = "WebPage"
    elif key == "about":
        pg_type = "AboutPage"
    elif key == "contact":
        pg_type = "ContactPage"
    else:
        pg_type = "WebPage"
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            ld_organization(loc),
            {"@type": pg_type, "@id": url + "#webpage", "url": url, "name": pg["seoTitle"], "description": pg["seoDesc"],
             "inLanguage": SITE["htmlLang"][loc], "isPartOf": {"@id": f"{BASE}/#website"}},
            ld_breadcrumb(crumbs),
        ],
    }
    sections = []
    for sec in pg["sections"]:
        body = ""
        if sec.get("appList"):
            rows = "".join(
                f'<a class="priv-item" href="/{a["privacy"]}"><img src="{asset(a["icon"])}" alt="" width="40" height="40" loading="lazy">'
                f'<span><strong>{esc(a["i18n"][loc]["name"])}</strong><small>{esc(a["i18n"][loc]["altName"])} · {esc(a["i18n"][loc]["sub"])}</small></span>'
                f'{icon("doc", 16)}</a>'
                for a in APPS
            )
            body += f'<div class="priv-list">{rows}</div>'
        for p in sec.get("paras", []):
            body += f"<p>{esc(p)}</p>"
        if sec.get("list"):
            body += "<ul class=\"bullet-list\">" + "".join(f"<li>{esc(x)}</li>" for x in sec["list"]) + "</ul>"
        sections.append(f'<section class="panel"><h2>{esc(sec["h2"])}</h2>{body}</section>')
    links_html = ""
    if pg.get("links"):
        parts = []
        for label, target in pg["links"]:
            if target == "@developer":
                u = PLAY_DEV + ("&hl=en" if loc == "en" else "")
                parts.append(f'<a class="quick-link" href="{esc(u)}" target="_blank" rel="noopener">{esc(label)} {icon("arrow", 14)}</a>')
            else:
                parts.append(f'<a class="quick-link" href="{href(loc, target)}">{esc(label)} {icon("arrow", 14)}</a>')
        links_html = f'<div class="quick-links static-links">{"".join(parts)}</div>'

    contact_card = ""
    if key == "contact":
        contact_card = f"""<div class="contact-card">
  <span class="contact-ico" aria-hidden="true">{icon('mail', 26)}</span>
  <div><span class="contact-label">{esc(ui['emailLabel'])}</span><a class="contact-mail" href="mailto:{EMAIL}">{EMAIL}</a></div>
  <a class="btn btn-primary" href="mailto:{EMAIL}">{esc(ui['emailBtn'])}</a>
</div>"""
    updated = f'<p class="page-updated">{esc(ui["updatedLabel"])} · {esc(TODAY)}</p>' if key in ("terms", "privacy") else ""
    content = f"""<main id="main">
  <section class="page-hero">
    <div class="container">
      <nav class="breadcrumb" aria-label="Breadcrumb"><a href="{href(loc, '')}">{esc(ui['home'])}</a><span aria-hidden="true">›</span><span aria-current="page">{esc(pg['h1'])}</span></nav>
      <h1>{esc(pg['h1'])}</h1>
      <p class="page-lead">{esc(pg['lead'])}</p>
      {updated}
    </div>
  </section>
  <section class="section section-tight">
    <div class="container narrow">
      {contact_card}
      {''.join(sections)}
      {links_html}
    </div>
  </section>
</main>"""
    title = pg["seoTitle"]
    if BRAND not in title:
        title = f"{title} | {BRAND}"
    return page(loc, path, title=title, desc=pg["seoDesc"],
                keywords=[pg["h1"], BRAND] + SITE["home"][loc]["keywords"][:6],
                og_image=f"assets/og/home-{loc}.png", body_class=f"page-static page-{key}",
                body_data=f' data-page="{key}"', jsonld=jsonld, active=key if key in ("about", "contact") else "", content=content)


# ---------------------------------------------------------------------------
# 404 page (static, root)
# ---------------------------------------------------------------------------

def build_404():
    ui = UI["ko"]
    content = f"""<main id="main">
  <section class="notfound">
    <div class="container narrow center">
      <img class="notfound-logo" src="/assets/brand/logo-180.png" alt="" width="96" height="96">
      <p class="notfound-code">404</p>
      <h1>{esc(ui['notFoundTitle'])}</h1>
      <p class="page-lead">{esc(ui['notFoundText'])}</p>
      <div class="notfound-actions">
        <a class="btn btn-primary" href="/">{esc(ui['backHome'])}</a>
        <a class="btn btn-ghost" href="/apps/">{esc(ui['goApps'])}</a>
      </div>
      <p class="notfound-langs"><a href="/en/">English</a> · <a href="/ja/">日本語</a> · <a href="/es/">Español</a></p>
    </div>
  </section>
</main>"""
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(ui['notFoundTitle'])} (404) — {esc(BRAND)}</title>
<meta name="description" content="{esc(ui['notFoundText'])}">
<meta name="robots" content="noindex, follow">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="64x64" href="/assets/brand/favicon-64.png">
<link rel="stylesheet" href="/assets/css/style.css">
</head>
<body class="page-404">
<a class="skip-link" href="#main">{esc(ui['skip'])}</a>
<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="/" aria-label="{esc(BRAND)} {esc(ui['home'])}">
      <img class="brand-logo" src="/assets/brand/logo-180.png" alt="" width="40" height="40" loading="eager" decoding="async">
      <span class="brand-text"><strong>{esc(BRAND)}</strong><small>{esc(ui['brandTagline'])}</small></span>
    </a>
    <div class="header-actions">
      <a class="icon-btn" href="/search/" aria-label="{esc(ui['search'])}">{icon('search', 19)}</a>
      <details class="lang-menu"><summary aria-label="{esc(ui['language'])}">{icon('globe', 18)}<span class="lang-cur">KO</span><span class="lang-full">한국어</span></summary>
        <div class="lang-panel"><a href="/" hreflang="ko"><span class="lang-code">KO</span><span>한국어</span></a><a href="/en/" hreflang="en"><span class="lang-code">EN</span><span>English</span></a><a href="/ja/" hreflang="ja"><span class="lang-code">JA</span><span>日本語</span></a><a href="/es/" hreflang="es"><span class="lang-code">ES</span><span>Español</span></a></div>
      </details>
    </div>
  </div>
</header>
{content}
<footer class="site-footer">
  <div class="container footer-bottom footer-bottom-simple">
    <p>{esc(ui['copyright'])}</p>
    <p class="footer-disc">{esc(ui['footerDisclaimer'])}</p>
  </div>
</footer>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Search index
# ---------------------------------------------------------------------------

def build_search_index():
    items = []
    for a in APPS:
        cat = CAT_BY_SLUG.get(a["categories"][0], CATS[0])
        entry = {
            "slug": a["slug"], "icon": asset(a["icon"]), "order": a["order"],
            "status": a["status"], "cat": cat["slug"],
            "catName": {l: cat["i18n"][l]["name"] for l in LOCALES},
            "url": {l: app_href(l, a) for l in LOCALES},
            "name": {l: a["i18n"][l]["name"] for l in LOCALES},
            "sub": {l: a["i18n"][l]["sub"] for l in LOCALES},
            "short": {l: a["i18n"][l]["short"] for l in LOCALES},
            "badge": {l: (UI[l]["liveShort"] if a["status"] == "live" else UI[l]["reviewShort"]) for l in LOCALES},
            "detail": {l: UI[l]["detail"] for l in LOCALES},
            "hay": " ".join(
                [a["slug"], a["package"], a["i18n"]["ko"]["name"], a["i18n"]["en"]["name"],
                 a["i18n"]["ja"]["name"], a["i18n"]["es"]["name"]]
                + [a["i18n"][l]["altName"] for l in LOCALES]
                + [a["i18n"][l]["sub"] for l in LOCALES]
                + [kw for l in LOCALES for kw in a["i18n"][l]["keywords"]]
                + [cat["i18n"][l]["name"] for l in LOCALES]
            ).lower(),
        }
        items.append(entry)
    return {"apps": items}


# ---------------------------------------------------------------------------
# sitemap / robots / copied files
# ---------------------------------------------------------------------------

def all_page_entries():
    """Every indexable localized page: (loc, path_rel, lastmod, priority, changefreq, group)."""
    out = []
    for loc in LOCALES:
        out.append((loc, "", TODAY, "1.0", "daily", ("home",)))
        out.append((loc, "apps/", TODAY, "0.9", "weekly", ("apps",)))
        out.append((loc, "categories/", TODAY, "0.8", "weekly", ("categories",)))
        for c in CATS:
            out.append((loc, f"category/{c['slug']}/", TODAY, "0.8", "weekly", ("cat", c["slug"])))
        for a in APPS:
            out.append((loc, f"apps/{a['slug']}/", a["updatedAt"], "0.9", "weekly", ("app", a["slug"])))
        for key, rel in (("about", "about/"), ("contact", "contact/"), ("privacy", "privacy-policy/"), ("terms", "terms/")):
            out.append((loc, rel, TODAY, "0.5", "monthly", ("static", key)))
    return out


def build_sitemap():
    rows = []
    for loc, rel, lastmod, prio, freq, group in all_page_entries():
        loc_links = "".join(
            f'    <xhtml:link rel="alternate" hreflang="{l}" href="{esc(loc_url(l, rel))}"/>\n' for l in LOCALES
        ) + f'    <xhtml:link rel="alternate" hreflang="x-default" href="{esc(loc_url(DEFAULT_LOC, rel))}"/>\n'
        rows.append(
            "  <url>\n"
            f"    <loc>{esc(loc_url(loc, rel))}</loc>\n"
            f"{loc_links}"
            f"    <lastmod>{lastmod}</lastmod>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            f"    <priority>{prio}</priority>\n"
            "  </url>"
        )
    # legacy privacy pages (single-language bilingual HTML, indexed)
    for a in APPS:
        rows.append(
            "  <url>\n"
            f"    <loc>{esc(loc_url(DEFAULT_LOC, a['privacy']))}</loc>\n"
            f"    <lastmod>{a['updatedAt']}</lastmod>\n"
            "    <changefreq>yearly</changefreq>\n"
            "    <priority>0.3</priority>\n"
            "  </url>"
        )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(rows) + "\n</urlset>\n")


def build_robots():
    return ("User-agent: *\n"
            "Allow: /\n"
            "Disallow: /data/\n"
            "Disallow: /build.py\n"
            "Disallow: /templates/\n"
            "\n"
            f"Sitemap: {BASE}/sitemap.xml\n")


def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)
    return full


def copy_legacy_files():
    """app-ads.txt, version.json and *-privacy.html copied from the TripleHome source (read-only)."""
    copied = []

    def read_src(name):
        for d in (SRC_TRIBLEHOME, ROOT):
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p
        return None

    for name in ("app-ads.txt", "version.json"):
        p = read_src(name)
        if not p:
            raise SystemExit(f"missing source file: {name}")
        dst = os.path.join(ROOT, name)
        if os.path.abspath(p) != os.path.abspath(dst):
            shutil.copyfile(p, dst)
            copied.append(name)
    for a in APPS:
        name = a["privacy"]
        p = read_src(name)
        if not p:
            print("WARN missing privacy html:", name)
            continue
        with open(p, encoding="utf-8") as f:
            html_doc = f.read()
        html_doc = html_doc.replace("https://chungjaehong.github.io/TripleHome/", f"{BASE}/")
        write(name, html_doc)
        copied.append(name)
    return copied


# ---------------------------------------------------------------------------
# Build all
# ---------------------------------------------------------------------------

def build_all():
    written = []

    def out(rel, text):
        written.append(write(rel, text))

    for loc in LOCALES:
        out(f"{PREFIX[loc]}index.html", build_home(loc))
        out(f"{PREFIX[loc]}apps/index.html", build_apps(loc))
        out(f"{PREFIX[loc]}categories/index.html", build_categories(loc))
        out(f"{PREFIX[loc]}search/index.html", build_search(loc))
        for c in CATS:
            out(f"{PREFIX[loc]}category/{c['slug']}/index.html", build_category(loc, c))
        for a in APPS:
            out(f"{PREFIX[loc]}apps/{a['slug']}/index.html", build_detail(loc, a))
        for key, rel in (("about", "about"), ("contact", "contact"), ("privacy", "privacy-policy"), ("terms", "terms")):
            out(f"{PREFIX[loc]}{rel}/index.html", build_static(loc, key))
    out("404.html", build_404())
    out("sitemap.xml", build_sitemap())
    out("robots.txt", build_robots())
    out("assets/search-index.json", json.dumps(build_search_index(), ensure_ascii=False, separators=(",", ":")))
    copied = copy_legacy_files()
    return written, copied


# ---------------------------------------------------------------------------
# Built-in verification (python3 build.py --check)
# ---------------------------------------------------------------------------

def verify():
    errors = []
    warnings = []
    html_files = [p for p in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)]
    titles = {}
    descs = {}
    canon = {}
    urls_in_sitemap = set()
    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    if len(locs) != len(set(locs)):
        dup = [u for u in set(locs) if locs.count(u) > 1]
        errors.append(f"sitemap duplicate URLs: {dup[:5]}")
    urls_in_sitemap = set(locs)

    for p in html_files:
        rel = os.path.relpath(p, ROOT)
        if rel.endswith("404.html") or rel.endswith("-privacy.html") or rel.endswith("googlef6f9fa069c02bb7b.html"):
            continue
        t = open(p, encoding="utf-8").read()
        m = re.search(r"<title>(.*?)</title>", t, re.S)
        title = html.unescape(m.group(1)) if m else ""
        m = re.search(r'<meta name="description" content="([^"]*)"', t)
        desc = html.unescape(m.group(1)) if m else ""
        m = re.search(r'<link rel="canonical" href="([^"]*)"', t)
        c = m.group(1) if m else ""
        h1s = re.findall(r"<h1[ >]", t)
        noindex = 'name="robots" content="noindex' in t
        # JSON-LD validity
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
            try:
                data = json.loads(block)
                if "@context" not in data:
                    errors.append(f"{rel}: JSON-LD missing @context")
            except Exception as e:
                errors.append(f"{rel}: invalid JSON-LD: {e}")
        if len(h1s) != 1:
            errors.append(f"{rel}: h1 count = {len(h1s)}")
        if not noindex:
            if title in titles:
                errors.append(f"{rel}: duplicate title with {titles[title]}")
            titles[title] = rel
            if desc in descs:
                errors.append(f"{rel}: duplicate description with {descs[desc]}")
            descs[desc] = rel
            if c in canon:
                errors.append(f"{rel}: duplicate canonical with {canon[c]}")
            canon[c] = rel
            if c not in urls_in_sitemap:
                errors.append(f"{rel}: canonical not in sitemap: {c}")
            # hreflang
            alts = dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"', t))
            for l in LOCALES + ["x-default"]:
                if l not in alts:
                    errors.append(f"{rel}: missing hreflang {l}")
            # description length
            if not (60 <= len(desc) <= 220):
                warnings.append(f"{rel}: description length {len(desc)}")
            if not (10 <= len(title) <= 90):
                warnings.append(f"{rel}: title length {len(title)}: {title}")
        # images alt
        for img in re.findall(r"<img [^>]*>", t):
            if "alt=" not in img:
                errors.append(f"{rel}: <img> without alt: {img[:80]}")
        # internal links & assets exist
        for hrefv in re.findall(r'(?:href|src)="(/[^"#?]*)"', t):
            if hrefv.startswith("//"):
                continue
            target = os.path.join(ROOT, hrefv.lstrip("/"))
            if hrefv.endswith("/"):
                target = os.path.join(target, "index.html")
            if not os.path.isfile(target):
                errors.append(f"{rel}: broken internal link {hrefv}")
        # lazy loading on images
        for img in re.findall(r"<img [^>]*>", t):
            if "loading=" not in img and "eager" not in img:
                errors.append(f"{rel}: <img> without loading attr: {img[:60]}")

    # hreflang symmetry for all localized pages
    for loc, rel, *_ in all_page_entries():
        for l in LOCALES:
            p = os.path.join(ROOT, PREFIX[l], rel, "index.html")
            if not os.path.isfile(p):
                errors.append(f"missing page: {PREFIX[l]}{rel}")
    # privacy files
    for a in APPS:
        p = os.path.join(ROOT, a["privacy"])
        if not os.path.isfile(p):
            errors.append("missing privacy html: " + a["privacy"])
        else:
            t = open(p, encoding="utf-8").read()
            if "chungjaehong.github.io" in t:
                warnings.append(a["privacy"] + ": still mentions chungjaehong.github.io")
    print(f"checked {len(html_files)} html files, {len(urls_in_sitemap)} sitemap URLs")
    if warnings:
        print(f"{len(warnings)} warnings:")
        for w in warnings[:40]:
            print("  -", w)
    if errors:
        print(f"{len(errors)} ERRORS:")
        for e in errors[:60]:
            print("  ✗", e)
        return 1
    print("ALL CHECKS PASSED")
    return 0


def main():
    written, copied = build_all()
    print(f"built {len(written)} files (+ {len(copied)} copied)")
    if "--check" in sys.argv:
        sys.exit(verify())


if __name__ == "__main__":
    main()
