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


def articoli_rows(domini):
    return [r for r in load_db("articoli") if r[0] in domini and r[2] and r[2].count(",") >= 1]


def render_articoli(cfg, here):
    rows = articoli_rows(cfg["domini"])
    rows.sort(key=lambda r: -(r[1] or 0))
    if not rows:
        return ""
    years = {}
    for r in rows:
        years.setdefault(r[1], []).append(r)
    out = ['<section class="pubs"><h2>Prodotti di ricerca</h2>',
           '<p class="note">%d contributi pubblicati o presentati tra il %s e il %s.</p>' % (len(rows), min(years), max(years))]
    for y in sorted(years, reverse=True):
        items = []
        for d, yy, text, doi in years[y]:
            url, label = doi_link(doi)
            tail = ""
            if url and url not in text:
                tail = ' <a class="doi" href="%s" rel="noopener" target="_blank">%s</a>' % (attr(url), label)
            elif label and not url:
                tail = ' <span class="isbn">%s</span>' % esc(label)
            items.append("<li>%s%s</li>" % (inline(text, here), tail))
        out.append('<div class="year-block"><h3 class="year">%s</h3><ol class="publist">%s</ol></div>' % (esc(y), "".join(items)))
    out.append("</section>")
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
        meta = "".join('<span>%s</span>' % esc(x) for x in (year, field) if x)
        body = "<p>%s</p>" % esc(abstract) if abstract else '<p class="note">Descrizione in preparazione.</p>'
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(title), meta), body))
    out.append("</div>")
    return "\n".join(out)


def render_corsi(cfg, here):
    rows = load_db(cfg["data"])
    out = ['<div class="items">']
    tipi = {"Talc": "TaLC", "Laboratory": "Laboratorio", "Other": "Orientamento"}
    for r in rows:
        name, title, anno, abstract = r[0], r[1], r[2], r[3]
        tipo = tipi.get(r[4], r[4]) if len(r) > 4 else ""
        meta = "".join('<span>%s</span>' % esc(x) for x in (anno, tipo) if x)
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(title or name), meta),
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

def render_index(pages, here, cls="themes"):
    out = ['<ul class="%s">' % cls]
    for pid, title in pages:
        page = BY_ID.get(pid)
        if not page:
            continue
        out.append('<li><a href="%s"><span class="th-title">%s</span><span class="th-text">%s</span></a></li>'
                   % (attr(rel(here, page["slug"])), esc(page["title"]), esc(first_text(page))))
    out.append("</ul>")
    return "\n".join(out)


def render_blocks(blocks, here, skip_buttons=True):
    out, pending = [], []

    def flush():
        if pending:
            pg = BY_SLUG.get(here, {})
            if pg.get("kind") == "area":
                out.append('<h2 class="index-title">%s</h2>' % ("Le attività" if here == "public-engagement" else "Temi di ricerca"))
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
    return '<nav class="crumbs" aria-label="Percorso">%s</nav>' % '<span class="sep" aria-hidden="true">/</span>'.join(parts)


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
    return ('<aside class="siblings"><p class="sib-head">Altri temi di <a href="%s">%s</a></p><ul>%s</ul></aside>'
            % (rel(here, par["slug"]), esc(par["title"]), "".join(items)))


def svg_inline(name, cls="fig"):
    svg = open(os.path.join(ROOT, "assets", "slides", name), encoding="utf-8").read()
    svg = re.sub(r'<rect width="1600" height="720" fill="#FFFFFF"/>', "", svg, count=1)
    svg = re.sub(r'<svg ([^>]*?)width="1600" height="720"', r'<svg \1', svg, count=1)
    svg = svg.replace('viewBox="0 0 1600 720"', 'viewBox="40 20 1520 690"', 1)
    k = [0]

    def tag(m):
        el, attrs = m.group(1), m.group(2)
        k[0] += 1
        fill = re.search(r'fill="([^"]+)"', attrs)
        stroke = re.search(r'stroke="([^"]+)"', attrs)
        fillv = fill.group(1).upper() if fill else ("#000" if el != "line" else "NONE")
        if el == "text":
            c = "t"
        elif stroke and stroke.group(1) != "none" and fillv in ("NONE", "#FFFFFF", "#FFF"):
            c = "d"
        else:
            c = "f"
        return '<%s class="%s" style="--k:@@%d@@"%s' % (el, c, k[0], attrs)

    svg = re.sub(r"<(line|path|polyline|polygon|circle|rect|ellipse|text)(\s[^>]*)", tag, svg)
    total = max(k[0], 1)
    svg = re.sub(r"@@(\d+)@@", lambda m: "%d" % round(int(m.group(1)) * 110 / total), svg)
    return svg.replace("<svg ", '<svg class="%s" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid meet" ' % cls, 1)


AREA_FIG = {slug: svg for svg, label, slug in SITE["slides"]}
CAPTIONS = SITE.get("captions", {})
SHORT = {label_slug: label for label, label_slug in SITE["nav"]}
HOME_ORDER = ["human-factor-analysis", "organizational-policies-studies", "research-on-hr-functions", "tools", "public-engagement"]


def area_children(slug):
    return [BY_ID[b[1]] for b in flatten(page_blocks(BY_SLUG[slug])) if b[0] == "page" and b[1] in BY_ID]


def area_domini(slug):
    dom = set()
    for child in area_children(slug):
        for b in flatten(page_blocks(child)):
            if b[0] == "db" and DBMAP.get(b[1], {}).get("kind") == "articoli":
                dom.update(DBMAP[b[1]]["domini"])
    return dom


def area_fact(slug):
    if slug == "public-engagement":
        n = sum(len(load_db(x)) for x in ("progetti-europei", "progetti-nazionali", "progetti-regionali"))
        return "%d progetti di ricerca e innovazione europei, nazionali e regionali, %d moduli editoriali e %d eventi" % (
            n, len(load_db("moduli")), len(load_db("eventi")))
    if slug == "tools":
        return "%d strumenti di misura e di intervento, con le indicazioni per citarli" % len(load_db("strumenti"))
    rows = articoli_rows(area_domini(slug))
    years = [r[1] for r in rows if r[1]]
    return "%d contributi scientifici dal %d a oggi" % (len(rows), min(years))


def lead_text(page, sentences=2, limit=380):
    for b in flatten(page_blocks(page)):
        if b[0] == "p":
            parts = re.split(r"(?<=[.?!])\s+", plain(b[1]))
            out = parts[0]
            for p in parts[1:sentences]:
                if len(out) + len(p) + 1 > limit:
                    break
                out += " " + p
            return out if len(out) <= limit + 120 else out[:limit].rsplit(" ", 1)[0] + "…"
    return ""


def render_home(page, here="", variant=None):
    variant = variant or SITE.get("hero", "rete")
    blocks = page_blocks(page)
    intro = next(b for b in blocks if b[0] == "p")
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
    html_people = "".join('<div class="group"><h3>%s</h3><ul class="people">%s</ul></div>' % (
        esc(t), "".join('<li><span class="person">%s</span><span class="role">%s</span></li>' % (n, r) for n, r in m))
        for t, m in groups)

    # aree raccontate con lo scorrimento
    figs, steps = [], []
    for i, slug in enumerate(HOME_ORDER):
        pg = BY_SLUG[slug]
        fig = svg_inline(AREA_FIG[slug])
        cap = CAPTIONS.get(slug, "")
        figs.append('<figure class="stage-fig" data-i="%d">%s<figcaption>%s</figcaption></figure>' % (i, fig, esc(cap)))
        themes = "".join('<li><a href="%s">%s</a></li>' % (rel(here, c["slug"]), esc(c["title"])) for c in area_children(slug))
        steps.append(
            '<article class="step" data-i="%d" id="area-%s">'
            '<div class="step-fig">%s</div>'
            '<h3><a href="%s">%s</a></h3>'
            '<p class="step-text">%s</p>'
            '<p class="step-fact">%s</p>'
            '%s'
            '<a class="more" href="%s">Entra nell\'area</a>'
            '</article>' % (i, slug, svg_inline(AREA_FIG[slug], "fig fig-inline"), rel(here, slug), esc(pg["title"]),
                            esc(lead_text(pg)), esc(area_fact(slug)),
                            ('<ul class="step-themes">%s</ul>' % themes) if themes else "", rel(here, slug)))

    if variant == "sequenza":
        rows = []
        for i, slug in enumerate(HOME_ORDER):
            pg = BY_SLUG[slug]
            themes = "".join('<li><a href="%s">%s</a></li>' % (rel(here, c["slug"]), esc(c["title"])) for c in area_children(slug))
            rows.append('<article class="area-row"><div class="ar-head"><h3><a href="%s">%s</a></h3><p class="step-fact">%s</p></div>'
                        '<div class="ar-body"><p>%s</p>%s<a class="more" href="%s">Entra nell\'area</a></div></article>'
                        % (rel(here, slug), esc(pg["title"]), esc(area_fact(slug)), esc(lead_text(pg)),
                           ('<ul class="step-themes">%s</ul>' % themes) if themes else "", rel(here, slug)))
        areas_html = '<section class="areas wrap" id="aree"><h2 class="sec-title">Aree di ricerca e attività</h2><div class="area-list">%s</div></section>' % "".join(rows)
    else:
        areas_html = ('<section class="areas wrap" id="aree"><h2 class="sec-title">Aree di ricerca e attività</h2>'
                      '<div class="scrolly"><div class="stage" aria-hidden="true">%s</div><div class="steps">%s</div></div></section>'
                      % ("".join(figs), "".join(steps)))

    # domande delle organizzazioni
    questions = [r[3] for r in sorted(load_db("servizi"), key=lambda r: (r[1], r[0]))]
    ra = BY_ID["1c039ba1644b8153b688f7d29a1b06c3"]
    qhtml = "".join('<li%s>%s</li>' % (' class="on"' if i == 0 else "", esc(q)) for i, q in enumerate(questions))

    # pubblicazioni recenti ed eventi
    recent = [r for r in sorted(load_db("articoli"), key=lambda r: -(r[1] or 0)) if r[3] and r[2].count(",") >= 1][:5]
    pubs = []
    for d, y, text, doi in recent:
        url, label = doi_link(doi)
        pubs.append('<li><span class="r-year">%s</span><span class="r-text">%s</span>%s</li>' % (
            esc(y), esc(text), (' <a class="doi" href="%s" rel="noopener" target="_blank">%s</a>' % (attr(url), label)) if url else ""))
    ev = []
    ev_page = BY_ID["21c39ba1644b807696a8e2d1b2e99d9a"]
    for name, nome, data, abstract in load_db("eventi")[:4]:
        ev.append('<li><span class="r-year">%s</span><span class="r-text">%s</span></li>' % (esc(fmt_date(data)), esc(nome or name)))

    embed = next((b for b in rest if b[0] == "embed"), None)
    body = [
        hero_html(variant, here, ra),
        '<section class="about wrap"><p class="about-text">%s</p></section>' % inline(intro[1], here),
        areas_html,
        '<section class="questions"><div class="wrap q-wrap">'
        '<p class="q-kicker">Le domande da cui partono le collaborazioni con aziende, enti pubblici e terzo settore</p>'
        '<ul class="q-list" aria-live="polite">%s</ul>'
        '<a class="q-link" href="%s">Ricerca applicata in collaborazione</a></div></section>'
        % (qhtml, rel(here, ra["slug"])),
        '<section class="recent wrap"><div class="recent-col"><h2 class="sec-title">Pubblicazioni recenti</h2><ol class="rlist">%s</ol></div>'
        '<div class="recent-col"><h2 class="sec-title">Eventi</h2><ol class="rlist">%s</ol><a class="more" href="%s">Tutti gli eventi</a></div></section>'
        % ("".join(pubs), "".join(ev), rel(here, ev_page["slug"])),
        '<section class="composition wrap"><h2 class="sec-title">Composizione del Centro</h2><div class="groups">%s</div></section>' % html_people,
    ]
    if embed:
        body.append('<section class="news"><div class="wrap news-wrap"><div><h2>Newsletter</h2>'
                    '<p>Eventi, progetti e pubblicazioni del Centro, qualche volta l\'anno.</p></div>%s</div></section>'
                    % render_embed(embed[1]))
    return "\n".join(body)


def hero_html(variant, here, ra):
    kicker = '<p class="hero-kicker">Università degli Studi di Verona, Dipartimento di Scienze Umane</p>'
    title = '<h1><span class="h1-name">Centro di Ricerca APRESO</span><span class="h1-sub">Applied Research in Society and Organizations</span></h1>'
    lead = ('<p class="hero-lead">Centro di Ricerca e Innovazione dedicato al lavoro, alle organizzazioni e alle trasformazioni '
            'che le nuove tecnologie introducono nei contesti professionali.</p>')
    links = '<p class="hero-links"><a href="#aree">Le aree di ricerca</a><a href="%s">Lavorare con il Centro</a></p>' % rel(here, ra["slug"])
    text = '<div class="hero-text">%s%s%s%s</div>' % (kicker, title, lead, links)
    if variant == "sequenza":
        figs, nav = [], []
        for i, sl in enumerate(HOME_ORDER):
            pg = BY_SLUG[sl]
            figs.append('<figure class="show-fig%s" data-i="%d">%s<figcaption><a href="%s">%s</a><span>%s</span></figcaption></figure>'
                        % (" on" if i == 0 else "", i, svg_inline(AREA_FIG[sl]), rel(here, sl), esc(pg["title"]), esc(CAPTIONS.get(sl, ""))))
            nav.append('<li><button type="button" data-i="%d"%s>%s</button></li>'
                       % (i, ' aria-current="true"' if i == 0 else "", esc(SHORT.get(sl, pg["title"]))))
        viz = ('<div class="hero-show" aria-label="Tavole delle aree di ricerca"><div class="show-stage">%s</div>'
               '<ol class="show-nav">%s</ol></div>' % ("".join(figs), "".join(nav)))
        return '<section class="hero hero-sequenza">%s%s</section>' % (text, viz)
    if variant == "tavola":
        slug = "research-on-hr-functions"
        viz = ('<figure class="hero-plate">%s<figcaption>Figura. %s</figcaption></figure>'
               % (svg_inline(AREA_FIG[slug]), esc(CAPTIONS.get(slug, ""))))
        return '<section class="hero hero-tavola">%s%s</section>' % (text, viz)
    if variant == "indice":
        thumbs = "".join('<li><a href="%s">%s<span>%s</span></a></li>' % (rel(here, sl), svg_inline(AREA_FIG[sl]), esc(BY_SLUG[sl]["title"]))
                         for sl in HOME_ORDER)
        return '<section class="hero hero-indice"><div class="wrap">%s</div><ul class="plates wrap">%s</ul></section>' % (text, thumbs)
    return ('<section class="hero">%s<div class="hero-viz"><canvas id="net" aria-hidden="true"></canvas>'
            '<p class="viz-note">Una rete di persone e relazioni: la lente rende visibile ciò che si misura.</p></div></section>' % text)


def render_page(page):
    here = page["slug"]
    kind = page.get("kind", "sub")
    if kind == "home":
        return render_home(page)
    blocks = page_blocks(page)
    if kind == "link":
        return ('<div class="wrap linkpage"><img class="link-logo" src="%s" alt="APRESO e Università degli Studi di Verona" width="480" height="75">%s</div>'
                % (asset(here, "assets/logo.png"), render_blocks(blocks, here)))
    area = here.split("/")[0]
    fig = ""
    if area in AREA_FIG and kind in ("area", "sub"):
        fig = '<div class="head-fig">%s</div>' % svg_inline(AREA_FIG[area])
    head = ('<header class="page-head%s"><div class="head-text">%s<h1>%s</h1></div>%s</header>'
            % (" has-fig" if fig else "", breadcrumb(page), esc(page["title"]), fig))
    content = render_blocks(blocks, here)
    if kind != "area" and not content.startswith('<div class="lead">'):
        content = re.sub(r"^<p>", '<p class="lead-p">', content, count=1)
    aside = ""
    if kind == "sub" and page.get("parent"):
        aside = siblings(page)
    elif kind == "area" and here in AREA_FIG:
        aside = ('<aside class="siblings area-aside"><p class="area-fact">%s</p><p class="area-cap">%s</p></aside>'
                 % (esc(area_fact(here)), esc(CAPTIONS.get(here, ""))))
    parts = ['<div class="wrap">', head,
             '<div class="page-body%s"><div class="content">%s</div>%s</div>' % (" with-aside" if aside else "", content, aside),
             "</div>"]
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
    social = "".join('<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (attr(u), esc(n)) for n, u in f["social"])
    year = date.today().year
    desc = description(page)
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{attr(desc)}">
<link rel="canonical" href="{attr(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="APRESO">
<meta property="og:title" content="{attr(title)}">
<meta property="og:description" content="{attr(desc)}">
<meta property="og:url" content="{attr(canonical)}">
<meta property="og:image" content="{SITE['base_url']}/assets/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#B20726">
<link rel="icon" href="{a('assets/favicon.png')}" type="image/png">
<link rel="apple-touch-icon" href="{a('assets/apple-touch-icon.png')}">
<link rel="preload" href="{a('assets/fonts/montserrat-latin-400-normal.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{a('assets/fonts/montserrat-latin-600-normal.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{a('assets/style.css')}">
<script src="{a('assets/site.js')}" defer></script>
</head>
<body class="k-{page.get('kind', 'sub')}">
<a class="skip" href="#main">Vai al contenuto</a>
<div class="progress" aria-hidden="true"></div>
<header class="site-head">
<div class="head-row">
<a class="brand" href="{rel(here, '')}"><img src="{a('assets/logo.png')}" alt="APRESO, Università degli Studi di Verona" width="320" height="50"></a>
<button class="menu-button" type="button" aria-expanded="false" aria-controls="site-nav"><span class="mb-lines" aria-hidden="true"></span><span class="visually-hidden">Menu</span></button>
<nav class="site-nav" id="site-nav" aria-label="Menu principale"><ul>{''.join(nav)}</ul></nav>
</div>
</header>
<main id="main">
{body}
</main>
<footer class="site-foot">
<div class="foot-grid">
<div class="foot-id"><p class="foot-name">Centro di Ricerca APRESO</p><p>Applied Research in Society and Organizations<br>Dipartimento di Scienze Umane, Università degli Studi di Verona</p></div>
<div><p class="foot-label">Dove siamo</p><p><a href="{attr(f['address'][2])}" rel="noopener" target="_blank">{esc(f['address'][1])}</a></p></div>
<div><p class="foot-label">Contatti</p><p><a href="mailto:{attr(f['email'])}">{esc(f['email'])}</a></p></div>
<div><p class="foot-label">Social</p><ul class="foot-social">{social}</ul></div>
</div>
<div class="foot-bottom"><span>© {year} Centro di Ricerca APRESO, Università degli Studi di Verona</span><a href="{rel(here, 'privacy-policy')}">Privacy policy</a></div>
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
    for v in SITE.get("preview_variants", []):
        pv = dict(BY_SLUG[""], slug="prova-" + v)
        html_v = layout(pv, render_home(BY_SLUG[""], pv["slug"], v)).replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1)
        write(os.path.join(OUT, "prova-" + v, "index.html"), html_v)
        print("  ok /prova-" + v)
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
