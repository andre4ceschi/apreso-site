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


LANG = "it"
EN = json.load(open(os.path.join(CONTENT, "en", "strings.json"), encoding="utf-8"))


def T(s):
    """Testo dell'interfaccia nella lingua della pagina (chiave: il testo italiano)."""
    if LANG == "it":
        return s
    if s not in EN:
        print("  avviso: manca la traduzione di", repr(s[:60]), file=sys.stderr)
    return EN.get(s, s)


def localized(path_it, kind):
    if LANG == "en":
        alt = os.path.join(CONTENT, "en", kind, os.path.basename(path_it))
        if os.path.exists(alt):
            return alt
    return path_it


def load_db(name):
    path = localized(os.path.join(CONTENT, "db", name + ".json"), "db")
    return json.load(open(path, encoding="utf-8"))


def esc(s):
    return html.escape(str(s), quote=False)


def attr(s):
    return html.escape(str(s), quote=True)


NOTION_ID = re.compile(r"(?:notion\.(?:so|com)/(?:[^\s\"#?]*?/)?(?:p/)?)(?:[A-Za-z0-9-]*-)?([0-9a-f]{32})")


def notion_id(url):
    m = NOTION_ID.search(url or "")
    return m.group(1) if m else None


def depth_of(slug):
    return len([x for x in slug.split("/") if x]) + (1 if LANG == "en" else 0)


def rel(from_slug, to_slug):
    prefix = "../" * depth_of(from_slug)
    target = ("en/" if LANG == "en" else "") + to_slug
    if not target:
        return prefix or "./"
    return prefix + target.rstrip("/") + "/"


def asset(from_slug, path):
    return "../" * depth_of(from_slug) + path


def other_lang(from_slug):
    """Indirizzo della stessa pagina nell'altra lingua."""
    prefix = "../" * depth_of(from_slug)
    target = (from_slug if LANG == "en" else "en/" + from_slug).strip("/")
    return prefix + (target + "/" if target else "")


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
    path = localized(os.path.join(CONTENT, "pages", page["file"] + ".md"), "pages")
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
    out = ['<section class="pubs"><h2>⟦Prodotti di ricerca⟧</h2>']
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
        body = "<p>%s</p>" % esc(abstract) if abstract else '<p class="note">⟦Descrizione in preparazione.⟧</p>'
        out.append(details('<span class="it-title">%s</span><span class="it-meta">%s</span>' % (esc(title), meta), body))
    out.append("</div>")
    return "\n".join(out)


def render_corsi(cfg, here):
    rows = load_db(cfg["data"])
    out = ['<div class="items">']
    tipi = {"Talc": "TaLC", "Laboratory": T("Laboratorio"), "Other": T("Orientamento")}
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
    out = []
    for dom in sorted(groups):
        out.append('<h3 class="group">%s</h3><div class="items">' % esc(dom))
        for title, abstract in groups[dom]:
            out.append(details('<span class="it-title">%s</span>' % esc(title), "<p>%s</p>" % esc(abstract)))
        out.append("</div>")
    return "\n".join(out)


def fmt_date(s):
    mesi = MONTHS_EN if LANG == "en" else MESI
    m = re.match(r"([A-Za-z]+) (\d{1,2}), (\d{4})", s or "")
    if m and m.group(1) in MONTHS_EN:
        return "%s %s %s" % (m.group(2), mesi[MONTHS_EN.index(m.group(1))], m.group(3))
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if m:
        return "%d %s %s" % (int(m.group(3)), mesi[int(m.group(2)) - 1], m.group(1))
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
    out = ['<section class="tools"><h2>⟦Catalogo degli strumenti⟧</h2>',
           '<div class="filters" role="search">',
           '<label><span>⟦Cerca⟧</span><input type="search" id="f-q" placeholder="⟦Nome, autore, sigla⟧"></label>',
           '<label><span>⟦Tipo⟧</span><select id="f-tipo"><option value="">⟦Tutti⟧</option>%s</select></label>'
           % "".join('<option value="%s">%s</option>' % (attr(t), esc(T(t))) for t in tipi),
           '<label><span>⟦Ambito⟧</span><select id="f-ambito"><option value="">⟦Tutti⟧</option>%s</select></label>'
           % "".join('<option>%s</option>' % esc(a) for a in ambiti),
           '<p class="note empty" id="f-count" hidden>⟦Nessuno strumento corrisponde ai filtri.⟧</p></div>',
           '<ul class="toollist">']
    for name, fields, tipo, apa, link in rows:
        if apa.strip().upper().startswith("DRAFT"):
            apa = ""
        tags = "".join('<span class="tag">%s</span>' % esc(f) for f in fields)
        body = '<p class="cite"><span>⟦Come citare⟧</span>%s</p>' % inline(apa, here) if apa else ""
        out.append('<li data-tipo="%s" data-ambito="%s">%s</li>' % (
            attr(tipo), attr("|".join(fields)),
            details('<span class="it-title">%s</span><span class="it-meta"><span class="tag tag-type">%s</span>%s</span>'
                    % (esc(name), esc(T(tipo)), tags), body)))
    out.append("</ul></section>")
    out.append(TOOLS_JS)
    return "\n".join(out)


TOOLS_JS = """<script>
(function(){var q=document.getElementById('f-q'),t=document.getElementById('f-tipo'),a=document.getElementById('f-ambito'),c=document.getElementById('f-count');
var items=[].slice.call(document.querySelectorAll('.toollist > li'));
function run(){var s=q.value.trim().toLowerCase(),n=0;items.forEach(function(li){var ok=(!s||li.textContent.toLowerCase().indexOf(s)>-1)&&(!t.value||li.dataset.tipo===t.value)&&(!a.value||li.dataset.ambito.split('|').indexOf(a.value)>-1);li.hidden=!ok;if(ok)n++;});c.hidden=n>0;}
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




# ---------------------------------------------------------------- struttura del sito

RESEARCH = SITE["research_areas"]
PE = "public-engagement"
AREA_FIG = {slug: svg for svg, label, slug in SITE["slides"]}
CAPTIONS = SITE.get("captions", {})
SHORT = {label_slug: label for label, label_slug in SITE["nav"]}
_CHILDREN = {}


def area_children(slug):
    if slug not in _CHILDREN:
        _CHILDREN[slug] = [BY_ID[b[1]] for b in flatten(page_blocks(BY_SLUG[slug])) if b[0] == "page" and b[1] in BY_ID]
    return _CHILDREN[slug]


def pe_groups():
    """Gruppi delle attività di Public Engagement: (etichetta, pagine, singola)."""
    out = []
    for label, ids in SITE["pe_groups"]:
        pages = [BY_ID[i] for i in ids if i in BY_ID]
        if len(pages) == 1:
            out.append((pages[0]["title"], pages, True))
        elif pages:
            out.append((T(label), pages, False))
    return out


def pe_sequence():
    return [p for _, pages, _ in pe_groups() for p in pages]


def short_child(title, label):
    if title.startswith(label + ":"):
        rest = title[len(label) + 1:].strip()
        return rest[:1].upper() + rest[1:]
    return title


def map_label(page):
    t = page["title"]
    if t.startswith("Progetti di ricerca e innovazione:"):
        return "Progetti " + t.split(":", 1)[1].strip()
    if t.startswith("Research and innovation projects:"):
        r = t.split(":", 1)[1].strip()
        return r[:1].upper() + r[1:] + " projects"
    return t


def section_of(slug):
    top = slug.split("/")[0]
    if top in RESEARCH:
        return "ricerca"
    if top == PE:
        return PE
    return top


def sentences(text):
    """Divide un paragrafo in frasi senza spezzare link o grassetti."""
    parts = re.split(r"(?<=[.?!])\s+(?=[A-ZÀ-Ý\"«(])", text)
    out, buf = [], ""
    for p in parts:
        buf = (buf + " " + p).strip() if buf else p
        if buf.count("[") == buf.count("]") and buf.count("(") == buf.count(")") and buf.count("<b>") == buf.count("</b>"):
            out.append(buf)
            buf = ""
    if buf:
        out.append(buf)
    return out


def split_lead(blocks, target=170, limit=330):
    """Prende dal primo paragrafo le frasi d'apertura per l'intestazione; il resto resta nel testo."""
    for i, b in enumerate(blocks):
        if b[0] != "p":
            continue
        ss = sentences(b[1])
        head = ss[0]
        k = 1
        while k < len(ss) and len(plain(head)) < target and len(plain(head + " " + ss[k])) <= limit:
            head += " " + ss[k]
            k += 1
        rest = " ".join(ss[k:])
        new = list(blocks)
        if rest:
            new[i] = ("p", rest)
        else:
            new.pop(i)
        return head, new
    return "", blocks


def lead_text(page, sentences_n=2, limit=380, skip=0):
    for b in flatten(page_blocks(page)):
        if b[0] == "p":
            ss = [plain(s) for s in sentences(b[1])][skip:]
            if not ss:
                return ""
            out = ss[0]
            for p in ss[1:sentences_n]:
                if len(out) + len(p) + 1 > limit:
                    break
                out += " " + p
            return out
    return ""


# ---------------------------------------------------------------- figure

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
        if c != "t" and "#B20726" in attrs.upper():
            c += " hot"
        return '<%s class="%s" style="--k:@@%d@@"%s' % (el, c, k[0], attrs)

    svg = re.sub(r"<(line|path|polyline|polygon|circle|rect|ellipse|text)(\s[^>]*)", tag, svg)
    total = max(k[0], 1)
    svg = re.sub(r"@@(\d+)@@", lambda m: "%d" % round(int(m.group(1)) * 110 / total), svg)
    return svg.replace("<svg ", '<svg class="%s" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid meet" ' % cls, 1)


def plate(slug, cls="plate"):
    return '<figure class="%s">%s<figcaption>%s</figcaption></figure>' % (cls, svg_inline(AREA_FIG[slug]), esc(T(CAPTIONS.get(slug, ""))))


# ---------------------------------------------------------------- mappa del Centro (rete in apertura)

def authors(text):
    head = re.split(r"\(\s*\d{4}", text)[0]
    names = re.findall(r"([A-ZÀ-Ý][A-Za-zÀ-ÿ'\-]+(?: [A-ZÀ-Ý][a-zà-ÿ'\-]+)?),\s*(?:[A-Z]\.)", head)
    if not names:
        names = re.findall(r"([A-ZÀ-Ý][A-Za-zÀ-ÿ'\-]+) [A-Z]{1,3}\b", head)
    return {n.split()[-1] for n in names}


def dominio_theme():
    out = {}
    for a in RESEARCH:
        for c in area_children(a):
            for b in flatten(page_blocks(c)):
                if b[0] == "db" and DBMAP.get(b[1], {}).get("kind") == "articoli":
                    for d in DBMAP[b[1]]["domini"]:
                        out[d] = c
    return out


def coauthor_links(min_shared=4):
    """Temi di aree diverse con coautori in comune (esclusi gli autori presenti in più di metà dei lavori)."""
    rows = [r for r in load_db("articoli") if r[2] and r[2].count(",") >= 1]
    d2t = dominio_theme()
    per_theme, freq = {}, {}
    for d, y, text, doi in rows:
        t = d2t.get(d)
        if not t:
            continue
        au = authors(text)
        for a in au:
            freq[a] = freq.get(a, 0) + 1
        per_theme.setdefault(t["slug"], set()).update(au)
    core = {a for a, n in freq.items() if n > len(rows) / 2}
    slugs = sorted(per_theme)
    links = []
    for i in range(len(slugs)):
        for j in range(i + 1, len(slugs)):
            a, b = slugs[i], slugs[j]
            if a.split("/")[0] == b.split("/")[0]:
                continue
            if len((per_theme[a] - core) & (per_theme[b] - core)) >= min_shared:
                links.append((a, b))
    return links


def map_data(here, focus=None):
    nodes, links, idx = [], [], {}
    order = RESEARCH + [PE]
    for g, a in enumerate(order):
        idx[a] = len(nodes)
        nodes.append({"l": T(SHORT[a]) if a in SHORT else BY_SLUG[a]["title"], "k": "a", "g": g, "h": rel(here, a)})
    d2t = dominio_theme()
    weight = {}
    for r in load_db("articoli"):
        if r[2] and r[2].count(",") >= 1 and r[0] in d2t:
            weight[d2t[r[0]]["slug"]] = weight.get(d2t[r[0]]["slug"], 0) + 1
    for g, a in enumerate(order):
        for c in area_children(a):
            idx[c["slug"]] = len(nodes)
            nodes.append({"l": map_label(c), "k": "p" if a == PE else "t", "g": g, "w": weight.get(c["slug"], 0), "h": rel(here, c["slug"])})
            links.append([idx[a], idx[c["slug"]], 0])
        if a == "tools":
            tipi = {}
            for row in load_db("strumenti"):
                tipi[row[2]] = tipi.get(row[2], 0) + 1
            for tipo, n in sorted(tipi.items(), key=lambda x: -x[1]):
                nodes.append({"l": T(tipo), "k": "s", "g": g, "w": n, "h": rel(here, a)})
                links.append([idx[a], len(nodes) - 1, 0])
    if "tools" in idx:
        for a in RESEARCH:
            if a != "tools":
                links.append([idx["tools"], idx[a], 2])
    for a, b in coauthor_links():
        links.append([idx[a], idx[b], 1])
    data = {"n": nodes, "e": links}
    if focus in idx:
        data["f"] = idx[focus]
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


# ---------------------------------------------------------------- indici e navigazione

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


def pe_index(here):
    out = ['<div class="pe-index">']
    for label, pages, single in pe_groups():
        if single:
            p = pages[0]
            out.append('<div class="pe-group"><h3><a href="%s">%s</a></h3><p>%s</p></div>'
                       % (rel(here, p["slug"]), esc(p["title"]), esc(first_text(p, 150))))
        else:
            items = "".join('<li><a href="%s">%s</a></li>' % (rel(here, p["slug"]), esc(short_child(p["title"], label))) for p in pages)
            out.append('<div class="pe-group"><h3>%s</h3><ul>%s</ul></div>' % (esc(label), items))
    out.append("</div>")
    return "".join(out)


def render_blocks(blocks, here, skip_buttons=True):
    out, pending = [], []

    def flush():
        if pending:
            pg = BY_SLUG.get(here, {})
            if pg.get("kind") == "area" and here == PE:
                out.append('<h2 class="index-title">⟦Attività⟧</h2>')
                out.append(pe_index(here))
            else:
                if pg.get("kind") == "area":
                    out.append('<h2 class="index-title">⟦Temi di ricerca⟧</h2>')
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
                out.append(cols[0])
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
                'loading="lazy" title="⟦Iscrizione alla newsletter⟧" width="100%%" height="320"></iframe>' % m.group(1))
    return '<p><a href="%s" rel="noopener" target="_blank">%s</a></p>' % (attr(src), esc(src))


def breadcrumb(page):
    here = page["slug"]
    parts = ['<a href="%s">⟦Home⟧</a>' % rel(here, "")]
    sec = section_of(here)
    if sec == "ricerca":
        parts.append('<a href="%s#ricerca">⟦Ricerca⟧</a>' % rel(here, ""))
    if page.get("parent"):
        par = BY_SLUG[page["parent"]]
        parts.append('<a href="%s">%s</a>' % (rel(here, par["slug"]), esc(par["title"])))
    return '<nav class="crumbs" aria-label="⟦Percorso⟧">%s</nav>' % '<span class="sep" aria-hidden="true">/</span>'.join(parts)


def ln_link(here, page, label=None):
    label = esc(label or page["title"])
    if page["slug"] == here:
        return '<a href="%s" aria-current="page">%s</a>' % (rel(here, page["slug"]), label)
    return '<a href="%s">%s</a>' % (rel(here, page["slug"]), label)


def localnav(here):
    top = here.split("/")[0]
    if top in RESEARCH:
        items = []
        for a in RESEARCH:
            ap = BY_SLUG[a]
            kids = area_children(a) if a == top else []
            sub = "<ul>%s</ul>" % "".join("<li>%s</li>" % ln_link(here, k) for k in kids) if kids else ""
            items.append('<li class="ln-area%s">%s%s</li>' % (" is-open" if a == top else "", ln_link(here, ap), sub))
        return ('<nav class="localnav" aria-label="⟦Sezione Ricerca⟧"><p class="ln-head">⟦Ricerca⟧</p><ul class="ln-list">%s</ul></nav>'
                % "".join(items))
    if top == PE:
        items = ['<li class="ln-area is-open">%s</li>' % ln_link(here, BY_SLUG[PE], "⟦Panoramica⟧")]
        for label, pages, single in pe_groups():
            if single:
                items.append('<li class="ln-area">%s</li>' % ln_link(here, pages[0]))
            else:
                sub = "".join("<li>%s</li>" % ln_link(here, p, short_child(p["title"], label)) for p in pages)
                items.append('<li class="ln-area ln-group"><span>%s</span><ul>%s</ul></li>' % (esc(label), sub))
        return ('<nav class="localnav" aria-label="⟦Sezione Public Engagement⟧"><p class="ln-head">Public Engagement</p>'
                '<ul class="ln-list">%s</ul></nav>' % "".join(items))
    return ""


def prevnext(page):
    here = page["slug"]
    top = here.split("/")[0]
    seq = area_children(top) if top in RESEARCH else pe_sequence() if top == PE else []
    slugs = [p["slug"] for p in seq]
    if here not in slugs:
        return ""
    i = slugs.index(here)
    words = ("⟦Tema precedente⟧", "⟦Tema successivo⟧") if top in RESEARCH else ("⟦Pagina precedente⟧", "⟦Pagina successiva⟧")
    out = []
    if i > 0:
        p = seq[i - 1]
        out.append('<a class="pn-prev" href="%s"><span>%s</span>%s</a>' % (rel(here, p["slug"]), words[0], esc(p["title"])))
    if i < len(seq) - 1:
        p = seq[i + 1]
        out.append('<a class="pn-next" href="%s"><span>%s</span>%s</a>' % (rel(here, p["slug"]), words[1], esc(p["title"])))
    if not out:
        return ""
    return '<nav class="prevnext" aria-label="⟦Pagine vicine⟧">%s</nav>' % "".join(out)


# ---------------------------------------------------------------- home

def home_parts(page, here):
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
    embed = next((b for b in rest if b[0] == "embed"), None)
    return intro, html_people, embed


def recent_pubs(n=5):
    return [r for r in sorted(load_db("articoli"), key=lambda r: -(r[1] or 0)) if r[3] and r[2].count(",") >= 1][:n]


def render_home(page, here=""):
    intro, html_people, embed = home_parts(page, here)
    ss = sentences(intro[1])
    about = plain(ss[1]) if len(ss) > 1 else plain(ss[0])

    # ricerca: le aree scorrono, la tavola a sinistra si ridisegna
    figs, steps = [], []
    for i, slug in enumerate(RESEARCH):
        pg = BY_SLUG[slug]
        figs.append('<figure class="stage-fig" data-i="%d">%s<figcaption>%s</figcaption></figure>'
                    % (i, svg_inline(AREA_FIG[slug]), esc(T(CAPTIONS.get(slug, "")))))
        kids = area_children(slug)
        themes = "".join('<li><a href="%s">%s</a></li>' % (rel(here, c["slug"]), esc(c["title"])) for c in kids)
        steps.append(
            '<article class="step" data-i="%d" id="area-%s">'
            '<div class="step-fig">%s</div>'
            '<h3><a href="%s">%s</a></h3>'
            '<p class="step-text">%s</p>%s'
            '<a class="more" href="%s">⟦Pagina dell\'area⟧</a>'
            '</article>' % (i, slug, svg_inline(AREA_FIG[slug], "fig fig-inline"), rel(here, slug), esc(pg["title"]),
                            esc(lead_text(pg)), ('<ul class="step-themes">%s</ul>' % themes) if themes else "", rel(here, slug)))

    pe = BY_SLUG[PE]
    recent = []
    for d, y, text, doi in recent_pubs():
        url, label = doi_link(doi)
        recent.append('<li><span class="r-year">%s</span><span class="r-text">%s%s</span></li>' % (
            esc(y), esc(text), (' <a class="doi" href="%s" rel="noopener" target="_blank">%s</a>' % (attr(url), label)) if url else ""))
    ev_page = BY_ID["21c39ba1644b807696a8e2d1b2e99d9a"]
    ev = ['<li><span class="r-year">%s</span><span class="r-text">%s</span></li>' % (esc(fmt_date(data)), esc(nome or name))
          for name, nome, data, abstract in load_db("eventi")[:4]]

    body = [
        hero_html(here),
        '<section class="home-about wrap"><h2 class="sec-title">⟦Il Centro⟧</h2><div class="ha-body"><p>%s</p>'
        '<a class="more" href="%s">⟦Presentazione, composizione e sede⟧</a></div></section>' % (esc(about), rel(here, "centro")),
        '<section class="areas wrap" id="ricerca"><h2 class="sec-title">⟦Aree di ricerca⟧</h2>'
        '<div class="scrolly"><div class="stage" aria-hidden="true">%s</div><div class="steps">%s</div></div></section>'
        % ("".join(figs), "".join(steps)),
        '<section class="home-pe" id="public-engagement"><div class="wrap hp-grid"><div class="hp-text">'
        '<h2 class="sec-title">Public Engagement</h2><p class="hp-lead">%s</p>%s<a class="more" href="%s">⟦Pagina del Public Engagement⟧</a></div>'
        '<div class="hp-fig">%s</div></div></section>'
        % (esc(lead_text(pe, 1)), pe_index(here), rel(here, PE), plate(PE, "plate on-view")),
        '<section class="recent wrap"><div class="recent-col"><h2 class="sec-title">⟦Pubblicazioni recenti⟧</h2><ol class="rlist">%s</ol>'
        '<a class="more" href="%s">⟦Tutte le pubblicazioni⟧</a></div>'
        '<div class="recent-col"><h2 class="sec-title">⟦Eventi⟧</h2><ol class="rlist">%s</ol><a class="more" href="%s">⟦Tutti gli eventi⟧</a></div></section>'
        % ("".join(recent), rel(here, "pubblicazioni"), "".join(ev), rel(here, ev_page["slug"])),
    ]
    if embed:
        body.append('<section class="news"><div class="wrap news-wrap"><div><h2>Newsletter</h2>'
                    '<p>⟦Notizie su eventi, progetti e pubblicazioni del Centro.⟧</p></div>%s</div></section>'
                    % render_embed(embed[1]))
    return "\n".join(body)


def hero_html(here):
    return ('<section class="hero">'
            '<div class="hero-text">'
            '<p class="hero-kicker">⟦Università degli Studi di Verona<br>Dipartimento di Scienze Umane⟧</p>'
            '<h1><span class="h1-name">⟦Centro di Ricerca APRESO⟧</span><span class="h1-sub">Applied Research in Society and Organizations</span></h1>'
            '<p class="hero-lead">⟦Centro di Ricerca e Innovazione dedicato al lavoro, alle organizzazioni e alle trasformazioni '
            'che le nuove tecnologie introducono nei contesti professionali.⟧</p>'
            '</div>'
            '<div class="hero-viz"><canvas id="net" aria-hidden="true"></canvas></div>'
            '</section>')


# ---------------------------------------------------------------- pagine generate: il Centro e le pubblicazioni

def render_centro(page):
    here = page["slug"]
    home = BY_SLUG[""]
    intro, html_people, embed = home_parts(home, here)
    ss = sentences(intro[1])
    f = SITE["footer"]
    head = ('<header class="page-head"><div class="wrap ph-grid"><div class="ph-text">%s<h1>⟦Il Centro⟧</h1><p class="ph-lead">%s</p></div></div></header>'
            % (breadcrumb(page), inline(ss[0], here)))
    body = ('<div class="wrap centro">'
            '<section class="c-sec"><h2 class="sec-title">⟦Presentazione⟧</h2><div class="c-text"><p>%s</p></div></section>'
            '<section class="c-sec" id="composizione"><h2 class="sec-title">⟦Composizione del Centro⟧</h2><div class="groups">%s</div></section>'
            '<section class="c-sec" id="sede"><h2 class="sec-title">⟦Sede e contatti⟧</h2><div class="c-contacts">'
            '<div><p class="c-label">⟦Sede⟧</p><p>%s<br><a href="%s" rel="noopener" target="_blank">%s</a></p></div>'
            '<div><p class="c-label">⟦Posta elettronica⟧</p><p><a href="mailto:%s">%s</a></p></div>'
            '<div><p class="c-label">⟦Canali⟧</p><p>%s</p></div></div></section>'
            '</div>' % (inline(" ".join(ss[1:]), here), html_people, esc(T(f["address"][0])), attr(f["address"][2]), esc(f["address"][1]),
                        attr(f["email"]), esc(f["email"]),
                        "<br>".join('<a href="%s" rel="noopener" target="_blank">%s</a>' % (attr(u), esc(n)) for n, u in f["social"])))
    return head + body


def render_pubblicazioni(page):
    here = page["slug"]
    d2t = dominio_theme()
    rows = [r for r in load_db("articoli") if r[2] and r[2].count(",") >= 1 and r[0] in d2t]
    rows.sort(key=lambda r: (-(r[1] or 0), r[2]))
    years = {}
    for r in rows:
        years.setdefault(r[1], []).append(r)
    used_areas = [a for a in RESEARCH if any(d2t[r[0]]["slug"].split("/")[0] == a for r in rows)]
    blocks = []
    for y in sorted(years, reverse=True):
        items = []
        for d, yy, text, doi in years[y]:
            t = d2t[d]
            area = t["slug"].split("/")[0]
            url, label = doi_link(doi)
            tail = ""
            if url and url not in text:
                tail = ' <a class="doi" href="%s" rel="noopener" target="_blank">%s</a>' % (attr(url), label)
            elif label and not url:
                tail = ' <span class="isbn">%s</span>' % esc(label)
            items.append('<li data-area="%s">%s%s<a class="pub-theme" href="%s">%s</a></li>'
                         % (attr(area), inline(text, here), tail, rel(here, t["slug"]), esc(t["title"])))
        blocks.append('<div class="year-block"><h2 class="year">%s</h2><ol class="publist">%s</ol></div>' % (esc(y), "".join(items)))
    head = ('<header class="page-head"><div class="wrap ph-grid"><div class="ph-text">%s<h1>⟦Pubblicazioni⟧</h1>'
            '<p class="ph-lead">⟦Articoli, capitoli e contributi a convegni del Centro, ordinati per anno. Ogni voce rimanda al tema di ricerca a cui appartiene.⟧</p></div></div></header>'
            % breadcrumb(page))
    filters = ('<div class="filters filters-2" role="search">'
               '<label><span>⟦Cerca⟧</span><input type="search" id="p-q" placeholder="⟦Autore, titolo, rivista⟧"></label>'
               '<label><span>⟦Area di ricerca⟧</span><select id="p-area"><option value="">⟦Tutte⟧</option>%s</select></label>'
               '<p class="note empty" id="p-empty" hidden>⟦Nessuna pubblicazione corrisponde ai filtri.⟧</p></div>'
               % "".join('<option value="%s">%s</option>' % (attr(a), esc(BY_SLUG[a]["title"])) for a in used_areas))
    js = """<script>
(function(){var q=document.getElementById('p-q'),a=document.getElementById('p-area'),e=document.getElementById('p-empty');
var items=[].slice.call(document.querySelectorAll('.publist > li')),blocks=[].slice.call(document.querySelectorAll('.pubs-all .year-block'));
function run(){var s=q.value.trim().toLowerCase(),n=0;items.forEach(function(li){var ok=(!s||li.textContent.toLowerCase().indexOf(s)>-1)&&(!a.value||li.dataset.area===a.value);li.hidden=!ok;if(ok)n++;});
blocks.forEach(function(b){b.hidden=!b.querySelector('li:not([hidden])');});e.hidden=n>0;}
[q,a].forEach(function(x){x.addEventListener('input',run);});})();
</script>"""
    return head + '<div class="wrap"><section class="pubs pubs-all">%s%s</section></div>%s' % (filters, "".join(blocks), js)


SYNTH = [
    {"id": "centro", "slug": "centro", "title": "Il Centro", "kind": "centro"},
    {"id": "pubblicazioni", "slug": "pubblicazioni", "title": "Pubblicazioni", "kind": "pubblicazioni"},
]


# ---------------------------------------------------------------- pagine interne

def render_page(page):
    here = page["slug"]
    kind = page.get("kind", "sub")
    if kind == "home":
        return render_home(page)
    if kind == "centro":
        return render_centro(page)
    if kind == "pubblicazioni":
        return render_pubblicazioni(page)
    blocks = page_blocks(page)
    if kind == "link":
        return ('<div class="wrap linkpage"><img class="link-logo" src="%s" alt="⟦APRESO e Università degli Studi di Verona⟧" width="480" height="75">%s</div>'
                % (asset(here, "assets/logo.png"), render_blocks(blocks, here)))
    if kind == "plain":
        return ('<header class="page-head"><div class="wrap ph-grid"><div class="ph-text">%s<h1>%s</h1></div></div></header>'
                '<div class="wrap"><div class="content">%s</div></div>' % (breadcrumb(page), esc(page["title"]), render_blocks(blocks, here)))
    blocks = flatten(blocks)
    lead, blocks = split_lead(blocks)
    top = here.split("/")[0]
    fig, cls = "", ""
    if kind == "area" and top in AREA_FIG:
        fig, cls = '<div class="ph-fig">%s</div>' % plate(top), " has-fig"
    elif kind == "sub" and (top in RESEARCH or top == PE):
        fig, cls = ('<figure class="ph-map netmap"><canvas aria-hidden="true"></canvas><figcaption>%s</figcaption>'
                    '<script type="application/json">%s</script></figure>'
                    % ("⟦Il tema nella mappa del Centro⟧" if top in RESEARCH else "⟦L'attività nella mappa del Centro⟧", map_data(here, here))), " has-map"
    head = ('<header class="page-head%s"><div class="wrap ph-grid"><div class="ph-text">%s<h1>%s</h1>%s</div>%s</div></header>'
            % (cls, breadcrumb(page), esc(page["title"]),
               ('<p class="ph-lead">%s</p>' % inline(lead, here)) if lead else "", fig))
    content = render_blocks(blocks, here)
    if kind == "sub":
        content += prevnext(page)
    nav = localnav(here)
    return (head + '<div class="wrap page-grid%s">%s<div class="content">%s</div></div>'
            % (" has-nav" if nav else "", ('<aside class="ln-col">%s</aside>' % nav) if nav else "", content))


def description(page):
    if page.get("kind") in ("home", "centro") or "file" not in page:
        return T(SITE["description"])
    t = first_text(page, 180)
    return t or T(SITE["description"])


# ---------------------------------------------------------------- intestazione, menu e piè di pagina

def mega_ricerca(here):
    cols = []
    for a in RESEARCH:
        ap = BY_SLUG[a]
        kids = area_children(a)
        if kids:
            inner = "<ul>%s</ul>" % "".join('<li><a href="%s">%s</a></li>' % (rel(here, k["slug"]), esc(k["title"])) for k in kids)
        else:
            inner = '<p class="pc-text">%s</p>' % esc(first_text(ap, 170))
        cols.append('<div class="pcol"><a class="pc-head" href="%s">%s</a>%s</div>' % (rel(here, a), esc(ap["title"]), inner))
    return '<div class="panel-in panel-4">%s</div>' % "".join(cols)


def mega_pe(here):
    pe = BY_SLUG[PE]
    cols = ['<div class="pcol pcol-intro"><a class="pc-head" href="%s">Public Engagement</a><p class="pc-text">%s</p></div>'
            % (rel(here, PE), esc(lead_text(pe, 1)))]
    for label, pages, single in pe_groups():
        if single:
            p = pages[0]
            cols.append('<div class="pcol"><a class="pc-head" href="%s">%s</a><p class="pc-text">%s</p></div>'
                        % (rel(here, p["slug"]), esc(p["title"]), esc(first_text(p, 140))))
        else:
            items = "".join('<li><a href="%s">%s</a></li>' % (rel(here, p["slug"]), esc(short_child(p["title"], label))) for p in pages)
            cols.append('<div class="pcol"><p class="pc-head pc-plain">%s</p><ul>%s</ul></div>' % (esc(label), items))
    return '<div class="panel-in panel-pe">%s</div>' % "".join(cols)


def site_nav(here):
    sec = section_of(here)

    def link(label, slug):
        cur = ' aria-current="page"' if sec == slug else ""
        return '<li><a class="nav-link" href="%s"%s>%s</a></li>' % (rel(here, slug), cur, esc(label))

    def panel(label, key, inner):
        cur = " is-current" if sec == key else ""
        return ('<li class="has-panel"><button type="button" class="nav-link nav-btn%s" aria-expanded="false" aria-controls="panel-%s">%s</button>'
                '<div class="panel" id="panel-%s">%s</div></li>' % (cur, key, esc(label), key, inner))

    return ('<nav class="site-nav" id="site-nav" aria-label="⟦Menu principale⟧"><ul class="nav-top">%s%s%s%s</ul></nav>'
            % (link("⟦Il Centro⟧", "centro"), panel("⟦Ricerca⟧", "ricerca", mega_ricerca(here)),
               panel("Public Engagement", PE, mega_pe(here)), link("⟦Pubblicazioni⟧", "pubblicazioni")))


def site_foot(here):
    f = SITE["footer"]
    year = date.today().year
    research = "".join('<li><a href="%s">%s</a></li>' % (rel(here, a), esc(BY_SLUG[a]["title"])) for a in RESEARCH)
    pe = ['<li><a href="%s">⟦Panoramica⟧</a></li>' % rel(here, PE)]
    for label, pages, single in pe_groups():
        target = pages[0]
        pe.append('<li><a href="%s">%s</a></li>' % (rel(here, target["slug"]), esc(target["title"] if single else label)))
    social = "".join('<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (attr(u), esc(n)) for n, u in f["social"])
    return ('<footer class="site-foot"><div class="foot-grid">'
            '<div class="foot-id"><p class="foot-name">⟦Centro di Ricerca APRESO⟧</p><p>Applied Research in Society and Organizations<br>'
            '⟦Dipartimento di Scienze Umane<br>Università degli Studi di Verona⟧</p>'
            '<p class="foot-addr"><a href="%s" rel="noopener" target="_blank">%s</a><br><a href="mailto:%s">%s</a></p></div>'
            '<div><p class="foot-label">⟦Il Centro⟧</p><ul><li><a href="%s">⟦Presentazione⟧</a></li><li><a href="%s#composizione">⟦Composizione⟧</a></li>'
            '<li><a href="%s">⟦Pubblicazioni⟧</a></li><li><a href="%s#sede">⟦Sede e contatti⟧</a></li></ul></div>'
            '<div><p class="foot-label">⟦Ricerca⟧</p><ul>%s</ul></div>'
            '<div><p class="foot-label">Public Engagement</p><ul>%s</ul></div>'
            '<div><p class="foot-label">⟦Canali⟧</p><ul>%s</ul></div>'
            '</div><div class="foot-bottom"><span>© %d ⟦Centro di Ricerca APRESO, Università degli Studi di Verona⟧</span>'
            '<a href="%s">Privacy policy</a></div></footer>'
            % (attr(f["address"][2]), esc(f["address"][1]), attr(f["email"]), esc(f["email"]),
               rel(here, "centro"), rel(here, "centro"), rel(here, "pubblicazioni"), rel(here, "centro"),
               research, "".join(pe), social, year, rel(here, "privacy-policy")))


def asset_version(path):
    """Impronta del file, aggiunta all'indirizzo perché il browser non usi copie vecchie."""
    import hashlib
    with open(os.path.join(ROOT, path), "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()[:10]


def layout(page, body):
    here = page["slug"]
    a = lambda p: asset(here, p)
    title = SITE["site_name"] if page.get("kind") == "home" else "%s | APRESO" % page["title"]
    path_it = (here + "/" if here else "")
    canonical = SITE["base_url"] + "/" + ("en/" if LANG == "en" else "") + path_it
    desc = description(page)
    other = "IT" if LANG == "en" else "EN"
    switch = ('<a class="lang-switch" href="%s" hreflang="%s" lang="%s" title="%s">%s</a>'
              % (other_lang(here), other.lower(), other.lower(), "Versione italiana" if LANG == "en" else "English version", other))
    return f"""<!DOCTYPE html>
<html lang="{LANG}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{attr(desc)}">
<link rel="canonical" href="{attr(canonical)}">
<link rel="alternate" hreflang="it" href="{attr(SITE['base_url'] + '/' + path_it)}">
<link rel="alternate" hreflang="en" href="{attr(SITE['base_url'] + '/en/' + path_it)}">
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
<link rel="stylesheet" href="{a('assets/style.css')}?v={asset_version('assets/style.css')}">
<script src="{a('assets/site.js')}?v={asset_version('assets/site.js')}" defer></script>
</head>
<body class="k-{page.get('kind', 'sub')}">
<a class="skip" href="#main">⟦Vai al contenuto⟧</a>
<div class="progress" aria-hidden="true"></div>
<header class="site-head">
<div class="head-row">
<a class="brand" href="{rel(here, '')}"><img src="{a('assets/logo.png')}" alt="⟦APRESO, Università degli Studi di Verona⟧" width="320" height="50"></a>
<button class="menu-button" type="button" aria-expanded="false" aria-controls="site-nav"><span class="mb-lines" aria-hidden="true"></span><span class="visually-hidden">⟦Menu⟧</span></button>
{site_nav(here)}
{switch}
</div>
</header>
<main id="main">
{body}
</main>
{site_foot(here)}
</body>
</html>
"""


# ---------------------------------------------------------------- uscita

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def localize(text):
    return re.sub(r"⟦(.*?)⟧", lambda m: T(m.group(1)), text, flags=re.S)


def build_language(lang, urls):
    global LANG
    LANG = lang
    _CHILDREN.clear()
    if lang == "en":
        titles = json.load(open(os.path.join(CONTENT, "en", "titles.json"), encoding="utf-8"))
        for page in PAGES + SYNTH:
            page["title"] = titles.get(page["id"], page["title"])
    root = os.path.join(OUT, "en") if lang == "en" else OUT
    for page in PAGES + SYNTH:
        html_text = localize(layout(page, render_page(page)))
        target = os.path.join(root, page["slug"], "index.html") if page["slug"] else os.path.join(root, "index.html")
        write(target, html_text)
        for alias in page.get("alias", []):
            write(os.path.join(root, alias, "index.html"),
                  '<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=../%s/">'
                  '<link rel="canonical" href="%s/%s%s/"><title>%s</title>' % (page["slug"], SITE["base_url"], "en/" if lang == "en" else "", page["slug"], esc(page["title"])))
        if page.get("kind") != "link":
            urls.append(SITE["base_url"] + "/" + ("en/" if lang == "en" else "") + (page["slug"] + "/" if page["slug"] else ""))
        print("  ok", ("/en/" if lang == "en" else "/") + page["slug"])


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(OUT, "assets"))
    urls = []
    build_language("it", urls)
    notfound = {"slug": "", "title": "Pagina non trovata", "kind": "plain404", "id": "404"}
    body404 = ('<header class="page-head"><div class="wrap ph-grid"><div class="ph-text"><h1>⟦Pagina non trovata⟧</h1>'
               '<p class="ph-lead">⟦La pagina cercata non esiste o è stata spostata.⟧</p></div></div></header>'
               '<div class="wrap"><div class="content"><p><a class="button" href="/">⟦Torna alla home⟧</a></p></div></div>')
    html404 = localize(layout(notfound, body404)).replace('href="./"', 'href="/"')
    html404 = re.sub(r'(href|src)="(?!https?:|/|#|mailto:)([^"]*)"', r'\1="/\2"', html404)
    write(os.path.join(OUT, "404.html"), html404)
    build_language("en", urls)
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += ["<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (u, SITE["synced"]) for u in urls]
    sitemap.append("</urlset>")
    write(os.path.join(OUT, "sitemap.xml"), "\n".join(sitemap) + "\n")
    write(os.path.join(OUT, "robots.txt"), "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % SITE["base_url"])
    if SITE.get("custom_domain"):
        write(os.path.join(OUT, "CNAME"), SITE["custom_domain"] + "\n")
    write(os.path.join(OUT, ".nojekyll"), "")
    print("Sito costruito in _site: %d pagine in italiano e %d in inglese." % (len(PAGES) + len(SYNTH), len(PAGES) + len(SYNTH)))


if __name__ == "__main__":
    main()
