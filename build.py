#!/usr/bin/env python3
"""Costruisce il sito statico di apreso.org dai contenuti esportati da Notion.

Ingresso:  content/site.json (struttura, menu, mappa delle tabelle),
           content/pages/*.md (contenuto delle pagine Notion, formato Notion),
           content/db/*.json (righe delle tabelle Notion mostrate sul sito).
Uscita:    _site/ (HTML statico pubblicato con GitHub Pages).

Solo libreria standard di Python, nessuna dipendenza.
"""
import html
import json
import os
import re
import shutil
import sys
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
OUT = os.path.join(ROOT, "_site")

SITE = json.load(open(os.path.join(CONTENT, "site.json"), encoding="utf-8"))
PAGES = SITE["pages"]
BY_ID = {p["id"]: p for p in PAGES}
BY_SLUG = {p["slug"]: p for p in PAGES}
DBMAP = SITE["databases"]
BUTTONS = SITE.get("buttons", {})

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]


def load_db(name):
    path = os.path.join(CONTENT, "db", name + ".json")
    return json.load(open(path, encoding="utf-8"))


def esc(s):
    return html.escape(str(s), quote=False)


def attr(s):
    return html.escape(str(s), quote=True)


NOTION_ID = re.compile(r"(?:notion\.(?:so|com)/(?:[^\s\"#?]*?/)?(?:p/)?)(?:[A-Za-z0-9-]*-)?([0-9a-f]{32})")


def notion_id(url):
    m = NOTION_ID.search(url or "")
    return m.group(1) if m else None


def rel(from_slug, to_slug):
    depth = len([x for x in from_slug.split("/") if x])
    prefix = "../" * depth
    if not to_slug:
        return prefix or "./"
    return prefix + to_slug + "/"


def asset(from_slug, path):
    depth = len([x for x in from_slug.split("/") if x])
    return "../" * depth + path


# ---------------------------------------------------------------- testo in linea

TOKEN = re.compile(
    r"\[((?:[^\[\]]|<b>|</b>)+?)\]\(([^)\s]+)\)"      # [testo](url)
    r"|<mention url=\"([^\"]+)\">(.*?)</mention>"      # menzione di pagina
    r"|(</?b>)"                                        # grassetto
    r"|(https?://[^\s<>()]+[^\s<>().,;:])"             # url nudo
)


def link_target(url, here):
    nid = notion_id(url)
    if nid:
        page = BY_ID.get(nid)
        return rel(here, page["slug"]) if page else None
    return url


def inline(text, here):
    out, pos = [], 0
    for m in TOKEN.finditer(text):
        out.append(esc(text[pos:m.start()]))
        pos = m.end()
        if m.group(1) is not None:
            label, url = m.group(1), m.group(2)
            target = link_target(url, here)
            inner = inline(label, here)
            if target is None:
                out.append(inner)
            else:
                ext = target.startswith("http")
                extra = ' rel="noopener" target="_blank"' if ext else ""
                out.append('<a href="%s"%s>%s</a>' % (attr(target), extra, inner))
        elif m.group(3) is not None:
            target = link_target(m.group(3), here)
            label = esc(m.group(4))
            out.append('<a href="%s">%s</a>' % (attr(target), label) if target else label)
        elif m.group(5) is not None:
            out.append("<strong>" if m.group(5) == "<b>" else "</strong>")
        else:
            url = m.group(6)
            out.append('<a href="%s" rel="noopener" target="_blank">%s</a>' % (attr(url), esc(url)))
    out.append(esc(text[pos:]))
    return "".join(out)


def plain(text):
    text = re.sub(r"\[((?:[^\[\]]|<b>|</b>)+?)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"<mention[^>]*>(.*?)</mention>", r"\1", text)
    return re.sub(r"<[^>]+>", "", text).strip()


# ---------------------------------------------------------------- blocchi

def parse(md):
    lines = md.replace("\r\n", "\n").split("\n")
    blocks, i = [], 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line == "<p />":
            i += 1
            continue
        if line.startswith("<columns"):
            depth, j, buf = 1, i + 1, []
            while j < len(lines) and depth:
                t = lines[j].strip()
                if t.startswith("<columns"):
                    depth += 1
                elif t == "</columns>":
                    depth -= 1
                    if depth == 0:
                        break
                buf.append(lines[j])
                j += 1
            cols, cur, cdepth = [], None, 0
            for t in buf:
                s = t.strip()
                if s.startswith("<column") and not s.startswith("<columns") and cdepth == 0:
                    cur = []
                    cdepth = 1
                    continue
                if s == "</column>" and cdepth == 1:
                    cols.append(parse("\n".join(cur)))
                    cur, cdepth = None, 0
                    continue
                if cur is not None:
                    cur.append(t)
            blocks.append(("columns", cols))
            i = j + 1
            continue
        m = re.match(r'<page url="([^"]+)"', line)
        if m:
            title = lines[i + 1].strip() if i + 1 < len(lines) else ""
            blocks.append(("page", notion_id(m.group(1)), title))
            i += 3
            continue
        m = re.match(r'<database url="([^"]+)"', line)
        if m:
            blocks.append(("db", notion_id(m.group(1))))
            while i < len(lines) and "</database>" not in lines[i]:
                i += 1
            i += 1
            continue
        m = re.match(r'<embed source="([^"]+)"', line)
        if m:
            blocks.append(("embed", m.group(1)))
            i += 1
            continue
        m = re.match(r'<image source="([^"]+)"', line)
        if m:
            blocks.append(("image", m.group(1)))
            i += 1
            continue
        if line.startswith("<unknown"):
            m = re.search(r"#([0-9a-f]{32})", line)
            blocks.append(("button", m.group(1) if m else None))
            i += 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            blocks.append(("h3" if level == 3 else "h2", m.group(2)))
            i += 1
            continue
        if line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:])
                i += 1
            blocks.append(("ul", items))
            continue
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(<|#|- )", lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        blocks.append(("p", " ".join(buf)))
    return blocks


def page_blocks(page):
    path = os.path.join(CONTENT, "pages", page["file"] + ".md")
    return parse(open(path, encoding="utf-8").read())


def flatten(blocks):
    """Toglie le colonne che contengono solo pulsanti e restituisce i blocchi in fila."""
    out = []
    for b in blocks:
        if b[0] == "columns":
            for col in b[1]:
                out.extend(flatten(col))
        else:
            out.append(b)
    return out


def first_text(page, limit=190):
    for b in flatten(page_blocks(page)):
        if b[0] == "p":
            t = plain(b[1])
            m = re.match(r"(.{60,}?[.?!])\s", t + " ")
            s = m.group(1) if m else t
            if len(s) > limit:
                s = s[:limit].rsplit(" ", 1)[0] + "…"
            return s
    return ""


# ---------------------------------------------------------------- tabelle

def doi_link(v):
    v = (v or "").strip()
    if not v:
        return None, None
    if v.lower().startswith("isbn"):
        return None, v
    if v.lower().startswith("doi:"):
        v = v[4:].strip()
    if v.startswith("10."):
        v = "https://doi.org/" + v
    if v.startswith("http"):
        label = "DOI" if "doi.org" in v else "Link"
        return v, label
    return None, v


def details(summary_html, body_html, cls="item"):
    return ('<details class="%s"><summary>%s</summary><div class="item-body">%s</div></details>'
            % (cls, summary_html, body_html))


def render_articoli(cfg, here):
    rows = [r for r in load_db("articoli") if r[0] in cfg["domini"] and r[2] and r[2].count(",") >= 1]
    rows.sort(key=lambda r: -(r[1] or 0))
    if not rows:
        return ""
    out = ['<section class="pubs"><h2>Prodotti di ricerca</h2>',
           '<p class="note">%d contributi, dal più recente.</p>' % len(rows)]
    year = None
    for d, y, text, doi in rows:
        if y != year:
            if year is not None:
                out.append("</ol>")
            out.append('<h3 class="year">%s</h3><ol class="publist">' % esc(y))
            year = y
        url, label = doi_link(doi)
        tail = ""
        if url and url not in text:
            tail = ' <a class="doi" href="%s" rel="noopener" target="_blank">%s</a>' % (attr(url), label)
        elif label and not url:
            tail = ' <span class="isbn">%s</span>' % esc(label)
        out.append("<li>%s%s</li>" % (inline(text, here), tail))
    out.append("</ol></section>")
    return "\n".join(out)


def render_servizi(cfg, here):
    rows = load_db("servizi")
    if "pagina" in cfg:
        rows = [r for r in rows if cfg["pagina"] in r[4]]
        order = ["Competenze", "Clima e benessere", "Interventi e politiche",
                 "Tecnologie e fattore umano", "Metodi e strumenti"]
        rows.sort(key=lambda r: (order.index(r[0]) if r[0] in order else 9, r[1]))
    else:
        rows = sorted([r for r in rows if r[0] == cfg["sezione"]], key=lambda r: r[1])
    if not rows:
        return ""
    out = ['<ul class="services">']
    for s, o, nome, dom, pag in rows:
        out.append('<li><span class="svc-name">%s</span><span class="svc-q">%s</span></li>' % (esc(nome), esc(dom)))
    out.append("</ul>")
    return "\n".join(out)


def render_commissione(cfg, here):
    rows = [r for r in load_db("progetti-commissione") if r[0] == cfg["sezione"]]
    rows.sort(key=lambda r: -(r[1] or 0))
    out = ['<div class="items">']
    for s, y, nome, abstract in rows:
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(nome), esc(y)),
                           "<p>%s</p>" % esc(abstract)))
    out.append("</div>")
    return "\n".join(out)


def render_progetti(cfg, here):
    rows = load_db(cfg["data"])
    rows.sort(key=lambda r: -(r[2] if isinstance(r[2], int) else 0))
    out = ['<div class="items">']
    for name, call, year, field, abstract in rows:
        title = call or name
        meta = " · ".join(str(x) for x in (year, field) if x)
        body = "<p>%s</p>" % esc(abstract) if abstract else '<p class="note">Descrizione in preparazione.</p>'
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(title), esc(meta)), body))
    out.append("</div>")
    return "\n".join(out)


def render_corsi(cfg, here):
    rows = load_db(cfg["data"])
    out = ['<div class="items">']
    tipi = {"Talc": "TaLC", "Laboratory": "Laboratorio", "Other": "Orientamento"}
    for r in rows:
        name, title, anno, abstract = r[0], r[1], r[2], r[3]
        tipo = tipi.get(r[4], r[4]) if len(r) > 4 else ""
        meta = " · ".join(x for x in (anno, tipo) if x)
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(title or name), esc(meta)),
                           "<p>%s</p>" % esc(abstract)))
    out.append("</div>")
    return "\n".join(out)


def render_moduli(cfg, here):
    rows = load_db("moduli")
    groups = {}
    for title, dom, abstract in rows:
        groups.setdefault(dom, []).append((title, abstract))
    out = ['<p class="note">%d moduli, raggruppati per ambito.</p>' % len(rows)]
    for dom in sorted(groups):
        out.append('<h3 class="group">%s</h3><div class="items">' % esc(dom))
        for title, abstract in groups[dom]:
            out.append(details('<span class="it-title">%s</span>' % esc(title), "<p>%s</p>" % esc(abstract)))
        out.append("</div>")
    return "\n".join(out)


def fmt_date(s):
    m = re.match(r"([A-Za-z]+) (\d{1,2}), (\d{4})", s or "")
    if m and m.group(1) in MONTHS_EN:
        return "%s %s %s" % (m.group(2), MESI[MONTHS_EN.index(m.group(1))], m.group(3))
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if m:
        return "%d %s %s" % (int(m.group(3)), MESI[int(m.group(2)) - 1], m.group(1))
    return s or ""


def render_eventi(cfg, here):
    rows = load_db("eventi")
    out = ['<div class="items">']
    for name, nome, data, abstract in rows:
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(nome or name), esc(fmt_date(data))),
                           "<p>%s</p>" % esc(abstract)))
    out.append("</div>")
    return "\n".join(out)


def render_strumenti(cfg, here):
    rows = sorted(load_db("strumenti"), key=lambda r: r[0].lower())
    tipi = sorted({r[2] for r in rows if r[2]})
    ambiti = sorted({f for r in rows for f in r[1]})
    out = ['<section class="tools"><h2>Catalogo degli strumenti</h2>',
           '<div class="filters" role="search">',
           '<label><span>Cerca</span><input type="search" id="f-q" placeholder="Nome, autore, sigla"></label>',
           '<label><span>Tipo</span><select id="f-tipo"><option value="">Tutti</option>%s</select></label>'
           % "".join('<option>%s</option>' % esc(t) for t in tipi),
           '<label><span>Ambito</span><select id="f-ambito"><option value="">Tutti</option>%s</select></label>'
           % "".join('<option>%s</option>' % esc(a) for a in ambiti),
           '<p class="note" id="f-count">%d strumenti</p></div>' % len(rows),
           '<ul class="toollist">']
    for name, fields, tipo, apa, link in rows:
        tags = "".join('<span class="tag">%s</span>' % esc(f) for f in fields)
        body = '<p class="cite"><span>Come citare</span>%s</p>' % inline(apa, here) if apa else ""
        out.append('<li data-tipo="%s" data-ambito="%s">%s</li>' % (
            attr(tipo), attr("|".join(fields)),
            details('<span class="it-title">%s</span><span class="it-meta"><span class="tag tag-type">%s</span>%s</span>'
                    % (esc(name), esc(tipo), tags), body)))
    out.append("</ul></section>")
    out.append(TOOLS_JS)
    return "\n".join(out)


TOOLS_JS = """<script>
(function(){var q=document.getElementById('f-q'),t=document.getElementById('f-tipo'),a=document.getElementById('f-ambito'),c=document.getElementById('f-count');
var items=[].slice.call(document.querySelectorAll('.toollist > li'));
function run(){var s=q.value.trim().toLowerCase(),n=0;items.forEach(function(li){var ok=(!s||li.textContent.toLowerCase().indexOf(s)>-1)&&(!t.value||li.dataset.tipo===t.value)&&(!a.value||li.dataset.ambito.split('|').indexOf(a.value)>-1);li.hidden=!ok;if(ok)n++;});c.textContent=n+(n===1?' strumento':' strumenti');}
[q,t,a].forEach(function(e){e.addEventListener('input',run);});})();
</script>"""


def render_link(cfg, here):
    out = ['<ul class="linklist">']
    for title, url in load_db("link"):
        target = rel(here, "") if url in ("/", "") else url
        ext = ' rel="noopener" target="_blank"' if target.startswith("http") else ""
        out.append('<li><a href="%s"%s>%s</a></li>' % (attr(target), ext, esc(title)))
    out.append("</ul>")
    return "\n".join(out)


RENDERERS = {
    "articoli": render_articoli, "servizi": render_servizi, "commissione": render_commissione,
    "progetti": render_progetti, "corsi": render_corsi, "moduli": render_moduli,
    "eventi": render_eventi, "strumenti": render_strumenti, "link": render_link,
}


def render_db(db_id, here):
    cfg = DBMAP.get(db_id)
    if not cfg:
        print("  avviso: tabella non mappata", db_id, file=sys.stderr)
        return ""
    return RENDERERS[cfg["kind"]](cfg, here)


# ---------------------------------------------------------------- pagine

def render_index(pages, here, cls="cards"):
    out = ['<ul class="%s">' % cls]
    for pid, title in pages:
        page = BY_ID.get(pid)
        if not page:
            continue
        out.append('<li><a href="%s"><span class="card-title">%s</span><span class="card-text">%s</span></a></li>'
                   % (attr(rel(here, page["slug"])), esc(page["title"]), esc(first_text(page))))
    out.append("</ul>")
    return "\n".join(out)


def render_blocks(blocks, here, skip_buttons=True):
    out, pending = [], []

    def flush():
        if pending:
            pg = BY_SLUG.get(here, {})
            if pg.get("kind") == "area":
                out.append('<h2 class="index-title">%s</h2>' % ("Attività" if here == "public-engagement" else "Temi di ricerca"))
            out.append(render_index(list(pending), here))
            pending.clear()

    for b in blocks:
        kind = b[0]
        if kind == "page":
            pending.append((b[1], b[2]))
            continue
        flush()
        if kind == "p":
            out.append("<p>%s</p>" % inline(b[1], here))
        elif kind == "h2":
            out.append("<h2>%s</h2>" % inline(b[1].replace("<b>", "").replace("</b>", ""), here))
        elif kind == "h3":
            out.append("<h3>%s</h3>" % inline(b[1].replace("<b>", "").replace("</b>", ""), here))
        elif kind == "ul":
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(x, here) for x in b[1]))
        elif kind == "columns":
            cols = [render_blocks(c, here) for c in b[1]]
            cols = [c for c in cols if c.strip()]
            if len(cols) == 1:
                out.append('<div class="lead">%s</div>' % cols[0])
            elif cols:
                out.append('<div class="cols cols-%d">%s</div>' % (len(cols), "".join('<div class="col">%s</div>' % c for c in cols)))
        elif kind == "db":
            out.append(render_db(b[1], here))
        elif kind == "button":
            if b[1] in BUTTONS:
                label, pid = BUTTONS[b[1]]
                page = BY_ID.get(pid)
                if page:
                    out.append('<p><a class="button" href="%s">%s</a></p>' % (attr(rel(here, page["slug"])), esc(label)))
        elif kind == "embed":
            out.append(render_embed(b[1]))
    flush()
    return "\n".join(out)


def render_embed(src):
    m = re.match(r"https://tally\.so/r/(\w+)", src)
    if m:
        return ('<iframe class="tally" src="https://tally.so/embed/%s?alignLeft=1&amp;hideTitle=1&amp;dynamicHeight=1" '
                'loading="lazy" title="Iscrizione alla newsletter" width="100%%" height="320"></iframe>' % m.group(1))
    return '<p><a href="%s" rel="noopener" target="_blank">%s</a></p>' % (attr(src), esc(src))


def breadcrumb(page):
    here = page["slug"]
    parts = ['<a href="%s">Home</a>' % rel(here, "")]
    if page.get("parent"):
        par = BY_SLUG[page["parent"]]
        parts.append('<a href="%s">%s</a>' % (rel(here, par["slug"]), esc(par["title"])))
    parts.append('<span aria-current="page">%s</span>' % esc(page["title"]))
    return '<nav class="crumbs" aria-label="Percorso">%s</nav>' % ' <span class="sep">/</span> '.join(parts)


def siblings(page):
    here = page["slug"]
    par = BY_SLUG[page["parent"]]
    pages = [b for b in flatten(page_blocks(par)) if b[0] == "page"]
    items = []
    for _, pid, title in pages:
        p = BY_ID.get(pid)
        if not p:
            continue
        if p["slug"] == here:
            items.append('<li class="current"><span>%s</span></li>' % esc(p["title"]))
        else:
            items.append('<li><a href="%s">%s</a></li>' % (rel(here, p["slug"]), esc(p["title"])))
    return ('<aside class="siblings"><h2>Nella stessa area: <a href="%s">%s</a></h2><ul>%s</ul></aside>'
            % (rel(here, par["slug"]), esc(par["title"]), "".join(items)))


def svg_inline(name):
    svg = open(os.path.join(ROOT, "assets", "slides", name), encoding="utf-8").read()
    svg = re.sub(r'<svg ([^>]*?)width="1600" height="720"', r'<svg \1', svg, count=1)
    return svg.replace("<svg ", '<svg role="img" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid meet" ', 1)


def render_home(page):
    here = ""
    blocks = page_blocks(page)
    intro = next(b for b in blocks if b[0] == "p")
    slides = []
    for i, (svg, label, slug) in enumerate(SITE["slides"]):
        slides.append('<a class="slide" href="%s" style="--i:%d">%s<span class="slide-label">%s</span></a>'
                      % (rel(here, slug), i, svg_inline(svg), esc(label)))
    people, rest, mode = [], [], None
    for b in blocks:
        if b is intro:
            continue
        if b[0] == "h2":
            mode = "people"
            continue
        if b[0] in ("embed", "page"):
            mode = "rest"
        (people if mode == "people" else rest).append(b)
    groups = []
    for b in people:
        if b[0] == "h3":
            groups.append((plain(b[1]), []))
        elif b[0] == "columns" and groups:
            for col in b[1]:
                cur = None
                for cb in col:
                    if cb[0] == "p" and cb[1].startswith("["):
                        cur = [inline(cb[1].replace("<b>", "").replace("</b>", ""), here), ""]
                        groups[-1][1].append(cur)
                    elif cb[0] == "p" and cur is not None and not cur[1]:
                        cur[1] = esc(plain(cb[1]))
    html_people = []
    for gtitle, members in groups:
        html_people.append('<div class="group"><h3>%s</h3><ul class="people">%s</ul></div>' % (
            esc(gtitle), "".join('<li><span class="person">%s</span><span class="role">%s</span></li>' % (n, r) for n, r in members)))
    embed = next((b for b in rest if b[0] == "embed"), None)
    areas = [(b[1], b[2]) for b in rest if b[0] == "page" and BY_ID.get(b[1], {}).get("kind") == "area"]
    body = [
        '<h1 class="visually-hidden">APRESO, Centro di Ricerca e Innovazione dell\'Università degli Studi di Verona</h1>',
        '<section class="hero" aria-label="Aree del Centro"><div class="wrap"><div class="slides">%s</div></div></section>' % "".join(slides),
        '<section class="band"><div class="wrap narrow"><p>%s</p></div></section>' % inline(intro[1], here),
        '<section class="wrap areas"><h2>Aree e attività</h2>%s</section>' % render_index(areas, here, "cards cards-5"),
        '<section class="wrap composition"><h2>Composizione del Centro</h2><div class="groups">%s</div></section>' % "".join(html_people),
    ]
    if embed:
        body.append('<section class="band band-news"><div class="wrap narrow"><h2>Newsletter</h2>'
                    '<p>Per ricevere notizie su eventi, progetti e pubblicazioni del Centro.</p>%s</div></section>'
                    % render_embed(embed[1]))
    return "\n".join(body)


def render_page(page):
    here = page["slug"]
    kind = page.get("kind", "sub")
    if kind == "home":
        return render_home(page)
    blocks = page_blocks(page)
    if kind == "link":
        return ('<div class="wrap linkpage"><img class="link-logo" src="%s" alt="APRESO e Università degli Studi di Verona" width="480" height="75">%s</div>'
                % (asset(here, "assets/logo.png"), render_blocks(blocks, here)))
    parts = ['<div class="wrap">', breadcrumb(page), '<header class="page-head"><h1>%s</h1></header>' % esc(page["title"])]
    content = render_blocks(blocks, here)
    if kind == "sub" and not content.startswith('<div class="lead">'):
        content = re.sub(r"^<p>", '<p class="lead-p">', content, count=1)
    parts.append('<div class="content">%s</div>' % content)
    if kind == "sub" and page.get("parent"):
        parts.append(siblings(page))
    parts.append("</div>")
    return "\n".join(parts)


def description(page):
    if page.get("kind") == "home" or "file" not in page:
        return SITE["description"]
    t = first_text(page, 180)
    return t or SITE["description"]


def layout(page, body):
    here = page["slug"]
    a = lambda p: asset(here, p)
    title = SITE["site_name"] if page.get("kind") == "home" else "%s | APRESO" % page["title"]
    canonical = SITE["base_url"] + "/" + (here + "/" if here else "")
    nav = []
    top = here.split("/")[0]
    for label, slug in SITE["nav"]:
        cur = ' aria-current="page"' if top == slug else ""
        nav.append('<li><a href="%s"%s>%s</a></li>' % (rel(here, slug), cur, esc(label)))
    f = SITE["footer"]
    social = " · ".join('<a href="%s" rel="noopener" target="_blank">%s</a>' % (attr(u), esc(n)) for n, u in f["social"])
    year = date.today().year
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{attr(description(page))}">
<link rel="canonical" href="{attr(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="APRESO">
<meta property="og:title" content="{attr(title)}">
<meta property="og:description" content="{attr(description(page))}">
<meta property="og:url" content="{attr(canonical)}">
<meta property="og:image" content="{SITE['base_url']}/assets/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{a('assets/favicon.png')}" type="image/png">
<link rel="apple-touch-icon" href="{a('assets/apple-touch-icon.png')}">
<link rel="preload" href="{a('assets/fonts/montserrat-latin-400-normal.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{a('assets/style.css')}">
</head>
<body class="k-{page.get('kind', 'sub')}">
<a class="skip" href="#main">Vai al contenuto</a>
<header class="site-head">
<div class="wrap head-row">
<a class="brand" href="{rel(here, '')}"><img src="{a('assets/logo.png')}" alt="APRESO, Università degli Studi di Verona" width="320" height="50"></a>
<input type="checkbox" id="menu-toggle" class="menu-toggle" aria-label="Apri il menu">
<label for="menu-toggle" class="menu-button" aria-hidden="true"><span></span><span></span><span></span></label>
<nav class="site-nav" aria-label="Menu principale"><ul>{''.join(nav)}</ul></nav>
</div>
</header>
<main id="main">
{body}
</main>
<footer class="site-foot">
<div class="wrap foot-grid">
<div><h2>Dove siamo</h2><p><a href="{attr(f['address'][2])}" rel="noopener" target="_blank">{esc(f['address'][0])}<br>{esc(f['address'][1])}</a></p></div>
<div><h2>Contatti</h2><p><a href="mailto:{attr(f['email'])}">{esc(f['email'])}</a></p></div>
<div><h2>Social</h2><p>{social}</p></div>
</div>
<div class="wrap foot-bottom"><span>© {year} Centro di Ricerca APRESO, Dipartimento di Scienze Umane, Università degli Studi di Verona</span><a href="{rel(here, 'privacy-policy')}">Privacy policy</a></div>
</footer>
</body>
</html>
"""


# ---------------------------------------------------------------- uscita

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(OUT, "assets"))
    urls = []
    for page in PAGES:
        body = render_page(page)
        html_text = layout(page, body)
        target = os.path.join(OUT, page["slug"], "index.html") if page["slug"] else os.path.join(OUT, "index.html")
        write(target, html_text)
        for alias in page.get("alias", []):
            write(os.path.join(OUT, alias, "index.html"),
                  '<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=../%s/">'
                  '<link rel="canonical" href="%s/%s/"><title>%s</title>' % (page["slug"], SITE["base_url"], page["slug"], esc(page["title"])))
        if page.get("kind") != "link":
            urls.append(SITE["base_url"] + "/" + (page["slug"] + "/" if page["slug"] else ""))
        print("  ok", "/" + page["slug"])
    notfound = {"slug": "", "title": "Pagina non trovata", "kind": "plain", "id": "404"}
    body404 = ('<div class="wrap"><header class="page-head"><h1>Pagina non trovata</h1></header>'
               '<div class="content"><p>La pagina cercata non esiste o è stata spostata.</p>'
               '<p><a class="button" href="/">Torna alla home</a></p></div></div>')
    html404 = layout(notfound, body404).replace('href="./', 'href="/').replace('src="assets/', 'src="/assets/').replace('href="assets/', 'href="/assets/')
    write(os.path.join(OUT, "404.html"), html404)
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += ["<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (u, SITE["synced"]) for u in urls]
    sitemap.append("</urlset>")
    write(os.path.join(OUT, "sitemap.xml"), "\n".join(sitemap) + "\n")
    write(os.path.join(OUT, "robots.txt"), "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % SITE["base_url"])
    if SITE.get("custom_domain"):
        write(os.path.join(OUT, "CNAME"), SITE["custom_domain"] + "\n")
    write(os.path.join(OUT, ".nojekyll"), "")
    print("Sito costruito in _site con %d pagine." % len(PAGES))


if __name__ == "__main__":
    main()
