#!/usr/bin/env python3
"""Builds the Smaran reading pages from the app's content feed.

    python3 build/build.py build/library.json

library.json is what the app downloads: the Apps Script feed built from the
"Smaran Content" Google Sheet (ContentSync/Code.gs in smaran-app). The GitHub
Action in .github/workflows/build.yml fetches it and runs this script, so the
site follows the Sheet. Writes index.html, the category pages, read/**,
search/** and sitemap.xml. support.html and privacy.html are kept by hand.
Standard library only.
"""
import html, json, os, re, shutil, sys, unicodedata

SITE = 'https://kewalrshah.github.io/smaran/'  # change here for a custom domain
BASE = '/smaran/'
APP_STORE = 'https://apps.apple.com/au/app/smaran/id6819154672'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
HINDI = json.load(open(os.path.join(HERE, 'hindi.json'), encoding='utf-8'))
ASSET_V = '2'  # bump when assets/site.css or site.js change, so browsers fetch the new files

CATEGORIES = ['Bhagavad Gita', 'Stotra', 'Vedic Mantra', 'Upanishad', 'Darshan Shastra', 'Prayer']  # the app's home order
CATEGORY_HI = {'Bhagavad Gita': 'भगवद्गीता', 'Stotra': 'स्तोत्र', 'Vedic Mantra': 'वैदिक मन्त्र', 'Upanishad': 'उपनिषद्', 'Darshan Shastra': 'दर्शन शास्त्र', 'Prayer': 'प्रार्थना'}
FEATURED = {
    'Stotra': ['Hanuman Chalisa', 'Shiva Tandav Stotra', 'Pandurangashtakam'],
    'Vedic Mantra': ['Gayatri Mantras', 'Purusha Suktam', 'Shri Suktam'],
    'Upanishad': ['Ishavasyam Upanishad', 'Kathopanishad', 'Ganapati Atharvashirsh'],
    'Darshan Shastra': ['Patanjali Yoga Sutras', 'Brahma Sutras', 'Nitishatak'],
    'Prayer': ['Pratah Prarthana', 'Sayam Prarthana', 'Surya Namaskar'],
}
DEVA_DIGITS = str.maketrans('0123456789', '०१२३४५६७८९')

e = lambda s: html.escape(str(s), quote=True)
def hi(s):
    """The app's Hindi for a UI string, title or "Name - Work" credit (English if none)."""
    s = str(s)
    if s in HINDI: return HINDI[s]
    return ' - '.join(HINDI.get(p, p) for p in s.split(' - '))
def num_hi(n): return str(n).translate(DEVA_DIGITS)
def t(en, hi_text=None, tag='span', attrs=''):
    """Text that switches with the language buttons."""
    hi_text = hi(en) if hi_text is None else hi_text
    extra = f' data-hi="{e(hi_text)}"' if hi_text and hi_text != en else ''
    return f'<{tag}{attrs}{extra}>{e(en)}</{tag}>'
def slug(s):
    s = unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode()
    s = re.sub(r"[’'.]", '', s.lower())
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')
def verses_en(n): return '1 verse' if n == 1 else f'{n} verses'
def verses_hi(n): return f'{num_hi(n)} श्लोक'

ICON = {
    'search': '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
    'chev': '<svg width="11" height="18" viewBox="0 0 11 18" fill="none" stroke="#B58A3C" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m2 2 7 7-7 7"/></svg>',
    'small-chev': '<svg width="9" height="14" viewBox="0 0 9 14" fill="none" stroke="#B58A3C" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m2 2 5 5-5 5"/></svg>',
    'link': '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4l1-1"/></svg>',
    'print': '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/></svg>',
}


class Site:
    def __init__(self, library):
        self.texts = library['texts']
        for x in self.texts:
            x['slug'] = slug(x['title'])
            x['category'] = x.get('category') or 'Prayer'
        seen = set()
        for x in self.texts:
            if x['slug'] in seen: x['slug'] += '-' + slug(str(x['id']))
            seen.add(x['slug'])
        self.by_id = {str(x['id']): x for x in self.texts}
        self.by_cat = {c: sorted([x for x in self.texts if x['category'] == c], key=lambda x: self.library_order(x)) for c in CATEGORIES}
        self.pages = []  # (path, priority) for the sitemap

    def library_order(self, x):
        return self.texts.index(x)  # the Library tab's order, as in the app

    def cat_hi(self, c):
        for x in self.by_cat.get(c, []):
            if x.get('categoryDevanagari'): return x['categoryDevanagari']
        return CATEGORY_HI.get(c, c)

    def cat_url(self, c):
        works = self.by_cat.get(c, [])
        if c == 'Bhagavad Gita' and len(works) == 1: return self.url(works[0])
        return BASE + slug(c) + '/'

    def url(self, x, chapter=None):
        u = f"{BASE}read/{x['slug']}/"
        return u + f'{chapter}/' if chapter and chapter != x['chapters'][0]['number'] else u

    # ---------- shell ----------
    def shell(self, path, title, desc, body, active=None, home=False, reading=False):
        canonical = SITE + path.lstrip('/')
        cats = '' if home else '<nav class="cats" aria-label="Categories">' + ''.join(
            f'<a href="{self.cat_url(c)}"{" aria-current=\"page\"" if c == active else ""}>{t(c, self.cat_hi(c))}</a>' for c in CATEGORIES if self.by_cat.get(c)) + '</nav>'
        page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canonical)}">
<meta name="theme-color" content="#04203F">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Smaran">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{SITE}images/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="apple-itunes-app" content="app-id=6819154672">
<link rel="icon" href="{BASE}favicon.png" type="image/png">
<link rel="apple-touch-icon" href="{BASE}apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@1,400;1,500&family=Noto+Serif+Devanagari:wght@500&family=Noto+Sans+Devanagari:wght@400;500&family=Noto+Serif:ital@0;1&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{BASE}assets/site.css?v={ASSET_V}">
</head>
<body class="{'home' if home else ''}{' reading' if reading else ''}">
<header class="top"><div class="wrap{'' if home else ' wide'}">
<a class="brand" href="{BASE}"><img src="{BASE}images/icon.png" alt="" width="30" height="30"><span>Smaran</span></a>
{cats}
<a class="search-link" href="{BASE}search/">{ICON['search']}{t('Search')}</a>
<div class="lang" role="group" aria-label="Language"><button type="button" data-lang="en" aria-pressed="true">English</button><button type="button" class="hi" data-lang="hi" aria-pressed="false" lang="hi">हिन्दी</button></div>
<a class="get-app" href="{APP_STORE}">{t('Get the app', 'ऐप पाएँ', attrs=' class="long"')}{t('Get app', 'ऐप', attrs=' class="short"')}</a>
</div></header>
{body}
<footer><div class="wrap">
<span>© 2026 Smaran</span>
<nav><a href="{BASE}support.html">{t('Support', 'सहायता')}</a><a href="{BASE}privacy.html">{t('Privacy', 'गोपनीयता')}</a><a href="mailto:smaran@kewalshah.com">{t('Contact', 'संपर्क')}</a></nav>
</div></footer>
<script src="{BASE}assets/site.js?v={ASSET_V}" defer></script>
</body>
</html>
'''
        out = os.path.join(ROOT, path.lstrip('/'), 'index.html') if not path.endswith('.html') else os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as f: f.write(page)
        self.pages.append(path)

    def app_band(self, wide=False):
        return f'''<section class="app-band wrap{' wide' if wide else ''}"><div class="box">
<div class="text"><div class="eyebrow">{t('Better in the app', 'ऐप में और भी अच्छा')}</div>
<h2>{t('Bookmarks, offline reading and print-ready PDFs', 'बुकमार्क, बिना इंटरनेट के पढ़ना और प्रिंट के लिए तैयार पीडीएफ')}</h2>
<p>{t('Pick up where you left off, turn sideways for bigger verses while reciting, and keep your library without signal.', 'जहाँ छोड़ा था वहीं से पढ़ें, पाठ करते समय बड़े अक्षरों के लिए फ़ोन घुमाएँ, और बिना सिग्नल के भी अपना पाठ-संग्रह साथ रखें।')}</p></div>
<a class="get-app" href="{APP_STORE}">{t('Get the app', 'ऐप पाएँ')}</a>
</div></section>'''

    def crumbs(self, items):
        parts = []
        for label, label_hi, href in items:
            parts.append(f'<a href="{href}">{t(label, label_hi)}</a>' if href else t(label, label_hi))
        back = ('Home', 'मुख्य पृष्ठ', BASE)
        for label, label_hi, href in items:
            if href: back = (label, label_hi, href)
        backlink = f'<a class="back wrap" href="{back[2]}"><span class="chev">‹</span> {t(back[0], back[1])}</a>'
        return '<nav class="crumbs wrap wide" aria-label="Breadcrumb"><a href="' + BASE + '">' + t('Home', 'मुख्य पृष्ठ') + '</a>' + ''.join('<span class="sep">›</span>' + p for p in parts) + '</nav>' + backlink

    # ---------- home ----------
    def home(self):
        cards = ''
        for c in CATEGORIES:
            works = self.by_cat.get(c, [])
            if not works: continue
            if c == 'Bhagavad Gita' and len(works) == 1:
                g = works[0]
                count_en = f"{len(g['chapters'])} chapters · {sum(len(ch['verses']) for ch in g['chapters'])} verses"
                count_hi = f"{num_hi(len(g['chapters']))} अध्याय · {num_hi(sum(len(ch['verses']) for ch in g['chapters']))} श्लोक"
                examples = [(ch['title'], ch.get('titleDevanagari') or hi(ch['title'])) for ch in g['chapters'][:3]]
                more_en, more_hi = 'Start with Chapter 1', 'अध्याय १ से शुरू करें'
            else:
                count_en = f'{len(works)} works' if len(works) != 1 else '1 work'
                count_hi = f'{num_hi(len(works))} पाठ'
                titles = [w for w in FEATURED.get(c, []) if any(x['title'] == w for x in works)]
                titles += [x['title'] for x in works if x['title'] not in titles]
                examples = [(w, next(x for x in works if x['title'] == w).get('titleDevanagari') or hi(w)) for w in titles[:3]]
                more_en, more_hi = 'Browse all', 'सभी देखें'
            lis = ''.join(f'<li>{t(a, b)}</li>' for a, b in examples)
            cards += f'''<a class="cat-card" href="{self.cat_url(c)}">
<div class="eyebrow">{t(count_en, count_hi)}</div>
<h2>{e(c)}</h2><div class="deva-title" lang="hi">{e(self.cat_hi(c))}</div>
<ul>{lis}</ul>
<span class="more">{t(more_en, more_hi)} <span class="chev">›</span></span></a>
'''
        phone_tiles = ''.join(f'<a class="tile" href="{self.cat_url(c)}"><span class="t">{t(c, self.cat_hi(c))}</span><span class="chev">{ICON["chev"]}</span></a>' for c in CATEGORIES if self.by_cat.get(c))
        body = f'''<main>
<section class="hero"><div class="wrap">
<div class="deva-title" lang="hi">स्मरण</div>
<h1>{t('Read the whole library', 'पूरा पाठ-संग्रह पढ़ें')}</h1>
<p>{t('The Bhagavad Gita, stotras, Vedic mantras, Upanishads and prayers, in Devanagari or English transliteration, with meanings.', 'भगवद्गीता, स्तोत्र, वैदिक मन्त्र, उपनिषद् और प्रार्थनाएँ, देवनागरी या अंग्रेज़ी लिप्यंतरण में, अर्थ सहित।')}</p>
</div></section>
<div class="wrap cat-grid">{cards}</div>
<div class="wrap phone-home"><a class="search-link in-page" href="{BASE}search/">{ICON['search']}{t('Search every verse', 'हर श्लोक में खोजें')}</a>
<div class="tiles">{phone_tiles}</div></div>
</main>
{self.app_band()}
<section class="quote wrap"><p>{t('There is no knowledge for seekers of comfort, and no comfort for seekers of knowledge.', 'सुखार्थिनः कुतो विद्या, कुतो विद्यार्थिनः सुखम्।')}</p></section>'''
        self.shell('/', 'Smaran: the Bhagavad Gita, stotras and mantras to read online',
                   'Read the Bhagavad Gita, stotras, Vedic mantras, Upanishads and prayers in Devanagari or English transliteration, with meanings. Free on the web, with the Smaran app for iPhone.',
                   body, home=True)

    # ---------- category ----------
    def category(self, c):
        works = self.by_cat[c]
        tiles = ''.join(f'''<a class="tile" href="{self.url(x)}"><span class="t">{t(x['title'], x.get('titleDevanagari') or hi(x['title']))}</span><span class="chev">{ICON['chev']}</span></a>''' for x in works)
        body = f'''{self.crumbs([(c, self.cat_hi(c), None)])}
<main class="wrap wide" style="padding-top:20px">
<div class="page-title"><span class="eyebrow">{t(f'{len(works)} works', f'{num_hi(len(works))} पाठ')}</span>
<h1>{e(c)}</h1><div class="deva-title" lang="hi">{e(self.cat_hi(c))}</div></div>
<div class="tiles">{tiles}</div>
</main>
{self.app_band(True)}'''
        self.shell(f'/{slug(c)}/', f'{c} ({self.cat_hi(c)}) · Smaran', f'Read every {c.lower()} in Smaran: {", ".join(x["title"] for x in works[:8])} and more, in Devanagari or English transliteration.', body, active=c)

    # ---------- reader ----------
    def verse_html(self, v, chapter_number=None):
        n = v.get('displayNumber', v['number'])
        vid = f"v{n}" if v['number'] > 0 else f"i{abs(v['number'])}"
        label = t(f'Verse {n}', f'श्लोक {num_hi(n)}', attrs=' class="label"') if n else '<span class="label"></span>'
        deva, eng = v.get('devanagari', ''), v.get('transliteration', '') or v.get('accentedTransliteration', '')
        cd = ce = bool(deva and eng)
        parts = []
        sd, se = v.get('speakerDevanagari', ''), v.get('speakerTransliteration', '')
        if sd: parts.append(f'<div class="speaker d{"" if se else " only"}" lang="sa">{e(sd)}</div>')
        if se: parts.append(f'<div class="speaker e{"" if sd else " only"}">{e(se)}</div>')
        if deva: parts.append(f'<div class="vtext d{"" if cd else " only"}" lang="sa">{e(deva)}</div>')
        if eng: parts.append(f'<div class="vtext e{"" if ce else " only"}">{e(eng)}</div>')
        meaning = ''
        if v.get('meaning'):
            meaning = f'<details><summary>{t("Meaning", "अर्थ")} <span class="chev">›</span></summary><div class="meaning">{e(v["meaning"])}</div></details>'
        copy = f'<button class="copy" type="button" aria-label="Copy link to this verse" title="Copy link to this verse">{ICON["link"]}</button>'
        return f'<article class="verse" id="{vid}"><div class="row">{label}{copy}</div>{"".join(parts)}{meaning}</article>', vid, n

    def credits(self, x, verses):
        if x.get('continuesChapters'):
            runs = []
            for v in verses:
                a = (v.get('author') or '').strip()
                if a: runs.append([a, v, v])
                elif runs: runs[-1][2] = v
            if len(runs) > 1:
                out = []
                for a, f, l in runs:
                    fn, ln = f.get('displayNumber', f['number']), l.get('displayNumber', l['number'])
                    en = (f'Verse {fn}' if fn == ln else f'Verses {fn}–{ln}') + ': ' + a
                    h = (f'श्लोक {num_hi(fn)}' if fn == ln else f'श्लोक {num_hi(fn)}–{num_hi(ln)}') + ': ' + hi(a)
                    out.append((en, h))
                return out
        names, seen = [], set()
        for v in verses:
            for a in (v.get('author') or '').split('\n'):
                a = a.strip()
                if a and a.lower() not in ('unknown', 'अज्ञात') and a not in seen:
                    seen.add(a); names.append(a)
        if not names:
            for v in x['verses'] + [v for ch in x['chapters'] for v in ch['verses']]:
                for a in (v.get('author') or '').split('\n'):
                    a = a.strip()
                    if a and a.lower() not in ('unknown', 'अज्ञात') and a not in seen:
                        seen.add(a); names.append(a)
        return [(a, hi(a)) for a in names] or [('Unknown', 'अज्ञात')]

    def controls(self, has_meaning):
        return f'''<div class="controls" role="toolbar" aria-label="Reading options">
<div class="seg" role="group" aria-label="Script"><button type="button" data-script="d" aria-pressed="true" lang="hi">देवनागरी</button><button type="button" data-script="e" aria-pressed="false">English</button></div>
<button class="icon-btn" type="button" data-size="-1" aria-label="Smaller text" title="Smaller text" style="font-size:13px">A</button><button class="icon-btn" type="button" data-size="1" aria-label="Larger text" title="Larger text" style="font-size:18px">A</button>
{'<button class="pill hide-phone" type="button" data-meanings>' + t('Show all meanings', 'सभी अर्थ दिखाएँ') + '</button>' if has_meaning else ''}
<span class="spacer"></span>
<button class="icon-btn" type="button" data-print aria-label="Print" title="Print">{ICON['print']}</button>
</div>'''

    def sidebar_works(self, x):
        c = x['category']
        items = ''.join(f'''<a class="item" href="{self.url(w)}"{' aria-current="page"' if w is x else ''}><span class="t">{t(w['title'], w.get('titleDevanagari') or hi(w['title']))}</span>{ICON['small-chev']}</a>''' for w in self.by_cat[c])
        return f'''<aside class="side works" aria-label="{e(c)}"><div class="head"><a href="{self.cat_url(c)}">{e(c)}</a><div class="deva-title" lang="hi">{e(self.cat_hi(c))} · {t(f'{len(self.by_cat[c])} works', f'{num_hi(len(self.by_cat[c]))} पाठ')}</div></div>{items}</aside>'''

    def sidebar_chapters(self, x, current):
        rows, part = '', None
        for ch in x['chapters']:
            if ch.get('part') and ch['part'] != part:
                part = ch['part']
                rows += t(ch.get('partTitle') or f'Part {part}', ch.get('partTitleDevanagari') or hi(ch.get('partTitle') or f'Part {part}'), 'div', ' class="part"')
            n = len(ch['verses'])
            rows += f'''<a class="item" href="{self.url(x, ch['number'])}"{' aria-current="page"' if ch is current else ''}><span class="num">{ch['number']}</span><span class="t">{t(ch['title'], ch.get('titleDevanagari') or hi(ch['title']))}<span class="c">{t(verses_en(n), verses_hi(n))}</span></span>{ICON['small-chev']}</a>'''
        return f'''<aside class="side" aria-label="Chapters"><div class="head"><a href="{self.url(x)}">{e(x['title'])}</a><div class="deva-title" lang="hi">{e(x.get('titleDevanagari') or '')}</div></div>{rows}</aside>'''

    def work(self, x):
        c = x['category']
        title_hi = x.get('titleDevanagari') or hi(x['title'])
        if not x['chapters']:
            verses = x['verses']
            self.reader_page(x, None, verses, f"/read/{x['slug']}/", eyebrow=(f'{c} · {verses_en(len(verses))}', f'{self.cat_hi(c)} · {verses_hi(len(verses))}'),
                             h1=(x['title'], title_hi), deva=x.get('titleDevanagari', ''), side=self.sidebar_works(x),
                             crumbs=[(c, self.cat_hi(c), self.cat_url(c) if c != 'Bhagavad Gita' else None), (x['title'], title_hi, None)])
            return
        chs = x['chapters']
        for i, ch in enumerate(chs):
            label_en = f"{ch.get('partTitle', '').split(' · ')[0]} · {ch['title'].split(' · ')[0]}" if ch.get('part') else f"Chapter {ch['number']}"
            label_hi = f"{(ch.get('partTitleDevanagari') or hi(ch.get('partTitle', ''))).split(' · ')[0]} · {(ch.get('titleDevanagari') or hi(ch['title'])).split(' · ')[0]}" if ch.get('part') else f"अध्याय {num_hi(ch['number'])}"
            n = len(ch['verses'])
            nxt = chs[i + 1] if i + 1 < len(chs) else None
            path = self.url(x, ch['number'])[len(BASE) - 1:]
            self.reader_page(x, ch, ch['verses'], path,
                             eyebrow=(f'{label_en} · {verses_en(n)}', f'{label_hi} · {verses_hi(n)}'),
                             h1=(ch['title'], ch.get('titleDevanagari') or hi(ch['title'])), deva=ch.get('titleDevanagari', ''),
                             side=self.sidebar_chapters(x, ch), nxt=nxt,
                             crumbs=([(c, self.cat_hi(c), self.cat_url(c))] if c != 'Bhagavad Gita' else []) + [(x['title'], title_hi, self.url(x) if i else None)] + ([((label_en, label_hi) if c == 'Bhagavad Gita' or ch.get('part') else (ch['title'], ch.get('titleDevanagari') or hi(ch['title']))) + (None,)] if i else []))

    def reader_page(self, x, ch, verses, path, eyebrow, h1, deva, side, crumbs, nxt=None):
        cards, has_meaning = [], False
        for v in verses:
            html_, vid, n = self.verse_html(v)
            cards.append(html_)
            has_meaning = has_meaning or bool(v.get('meaning'))
        credit = self.credits(x, verses)
        heading = ('Authors', 'रचनाकार') if len(credit) > 1 else ('Author', 'रचनाकार')
        card = f'<section class="card">{t(*heading, tag="h2")}<p>' + '<br>'.join(t(a, b) for a, b in credit) + '</p>'
        if x.get('compiler'):
            card += f'{t("Compiler", "संकलनकर्ता", tag="h2")}<p>{t(x["compiler"], hi(x["compiler"]))}</p>'
        card += '</section>'
        extra = ''
        if nxt:
            if x.get('continuesChapters'):
                extra += f'<a class="next" href="{self.url(x, nxt["number"])}">{t("Continue to " + nxt["title"], "आगे बढ़ें: " + (nxt.get("titleDevanagari") or hi(nxt["title"])))} ›</a>'
            else:
                nn = nxt['number']
                extra += f'<a class="next" href="{self.url(x, nn)}">{t(f"Continue to Chapter {nn}", f"अध्याय {num_hi(nn)} पर आगे बढ़ें")} ›</a>'
        if ch and ch.get('relatedTextIDs'):
            links = ''.join(f'<a class="next" href="{self.url(r)}">{t(r["title"], r.get("titleDevanagari") or hi(r["title"]))} ›</a>' for r in (self.by_id.get(str(i)) for i in ch['relatedTextIDs']) if r)
            extra += f'<div class="related">{links}</div>'
        note = ''
        if x['category'] == 'Bhagavad Gita':
            s = 'The English meanings of the Bhagavad Gita are taken from Gita Press, Gorakhpur publications.'
            note = f'<p class="note">{t(s)}</p>'
        by = ''
        if not ch and credit and credit[0][0] != 'Unknown' and len(credit) == 1:
            by = f'<div class="by">{t("by " + credit[0][0], credit[0][1] + " द्वारा")}</div>'
        body = f'''{self.crumbs(crumbs)}
<div class="wrap wide layout">
{side}
<main>
<div class="page-title"><span class="eyebrow">{t(*eyebrow)}</span>
<h1>{t(*h1) if h1[1] != h1[0] and not deva else e(h1[0])}</h1>{f'<div class="deva-title" lang="sa">{e(deva)}</div>' if deva else ''}{by}<p class="app-line">{t('Bookmark verses and read offline in the app.', 'ऐप में श्लोक बुकमार्क करें और बिना इंटरनेट के पढ़ें।')} <a href="{APP_STORE}">{t('Get the app', 'ऐप पाएँ')}</a></p></div>
{self.controls(has_meaning)}
<div class="verses">
{chr(10).join(cards)}
</div>
{card}
{extra}
{note}
</main>
</div>
{self.app_band(True)}'''
        title = (f"{x['title']}: {ch['title']}" if ch and ch['title'] != x['title'] else x['title'])
        dv = x.get('titleDevanagari')
        page_title = f"{title}{' (' + dv + ')' if dv and not ch else ''} · Smaran"
        desc = f"Read {title}{' (' + dv + ')' if dv else ''} in Devanagari or English transliteration{', with meanings' if has_meaning else ''}. {len(verses)} verses."
        self.shell(path, page_title, desc, body, active=x['category'], reading=True)

    # ---------- search ----------
    def search(self):
        works, verses = [], []
        for x in self.texts:
            wi = len(works)
            works.append({'t': x['title'], 'd': x.get('titleDevanagari', ''), 'c': x['category'], 'cd': self.cat_hi(x['category']), 'u': self.url(x)})
            groups = [(None, x['verses'])] if not x['chapters'] else [(ch, ch['verses']) for ch in x['chapters']]
            for ch, vs in groups:
                for v in vs:
                    _, vid, n = self.verse_html(v)
                    where_en = (f"Chapter {ch['number']} · " if ch else '') + (f'Verse {n}' if n else '')
                    where_hi = (f"अध्याय {num_hi(ch['number'])} · " if ch else '') + (f'श्लोक {num_hi(n)}' if n else '')
                    verses.append([wi, self.url(x, ch['number'] if ch else None) + '#' + vid, where_en.strip(' ·'), v.get('devanagari', ''), v.get('transliteration', ''), where_hi.strip(' ·')])
        os.makedirs(os.path.join(ROOT, 'search'), exist_ok=True)
        with open(os.path.join(ROOT, 'search', 'index.json'), 'w', encoding='utf-8') as f:
            json.dump({'works': works, 'verses': verses}, f, ensure_ascii=False, separators=(',', ':'))
        body = f'''<main class="wrap" style="max-width:820px;padding-top:28px">
<div class="page-title"><h1>{t('Search', 'खोजें')}</h1></div>
<label class="search-box">{ICON['search']}<input id="q" type="search" autocomplete="off" autofocus placeholder="Search every verse, in Devanagari or English" data-hi-placeholder="हर श्लोक में खोजें, देवनागरी या अंग्रेज़ी में" aria-label="Search" data-index="{BASE}search/index.json"></label>
<p id="status" class="status" role="status"></p>
<div id="results" class="results"></div>
</main>'''
        self.shell('/search/', 'Search · Smaran', 'Search every verse of the Bhagavad Gita, stotras, Vedic mantras, Upanishads and prayers in Smaran.', body)

    def sitemap(self):
        urls = ['/'] + [p for p in self.pages if p != '/'] + ['/support.html', '/privacy.html']
        lines = ''.join(f'  <url><loc>{SITE}{p.lstrip("/")}</loc></url>\n' for p in dict.fromkeys(urls))
        with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + lines + '</urlset>\n')

    def build(self):
        for d in ['read', 'search'] + [slug(c) for c in CATEGORIES]:
            shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
        self.home()
        for c in CATEGORIES:
            if self.by_cat.get(c) and not (c == 'Bhagavad Gita' and len(self.by_cat[c]) == 1):
                self.category(c)
        for x in self.texts:
            self.work(x)
        self.search()
        self.sitemap()
        return len(self.pages)


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'library.json')
    library = json.load(open(src, encoding='utf-8'))
    if 'texts' not in library or not library['texts']:
        sys.exit('The feed has no texts: ' + json.dumps(library)[:300])
    print(f'Built {Site(library).build()} pages from {len(library["texts"])} works')
