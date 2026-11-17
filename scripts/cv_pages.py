#!/usr/bin/env python3
"""Rebuild the pages of the site that follow the CV.

Usage: python3 scripts/cv_pages.py <cv.docx>

Reads the CV (the Word file on Google Drive) and rewrites, in src/pages/:
- research.html: peer-reviewed publications (in press, then by year),
  additional publications, manuscripts under review, research in progress;
- press.html: the CV's Media Appearances and Articles (op-eds), by year;
- teaching.html: the two tables only (terms of The Social Construction of
  Mental Illness, and other courses taught as instructor). The course
  description and reading-list links above them are written by hand and kept.
Run scripts/build_site.py afterwards. The home page is never touched.

What is kept from the pages as they are:
- the wording of titles: the CV uses title case, the site sentence case. A
  title already on the site keeps its site wording (matched on its letters
  and digits, ignoring case). A new title is put in sentence case by rule and
  listed under "new titles" in the output, so its casing can be checked;
- the descriptor of a press item already on the site (Coverage, Interview,
  Op-Ed), matched on its link. New items are "Op-Ed" when they come from the
  CV's Articles and "Coverage" otherwise.

Prints what changed. Uses the Python standard library only.
"""
import html
import pathlib
import re
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ROOT / "src" / "pages"
ME = "Ahuvia, I."

# CV headings -> where they go
RESEARCH_SECTIONS = ["Peer-Reviewed Publications", "Additional Publications",
                     "Manuscripts Under Review", "Research in Progress"]
ADDITIONAL_KINDS = {"Book Chapters": "Book chapters", "Research Reports": "Reports",
                    "Brief Communications": "Letters"}
STOP = {"Presentations", "Public Engagement", "Teaching", "Mentorship"}

# Words kept capitalised when a new title is put in sentence case
PROPER = {"American", "America", "Americans", "Illinois", "Rumpelstiltskin", "Reddit", "TikTok",
          "Instagram", "YouTube", "Facebook", "Google", "Black", "Latino", "Latina", "Latinx",
          "Hispanic", "Asian", "Jewish", "Muslim", "Christian", "English", "British", "Europe",
          "European", "Canada", "Canadian", "Finland", "Finnish", "Australia", "Australian",
          "Oxford", "Harvard", "Northwestern", "Chicago", "Boston", "Medicaid", "Medicare",
          "Bayesian"}
PHRASES = ["United States", "United Kingdom", "World Trade Center", "Mental Health America",
           "New York", "Stony Brook", "Project Relate", "Project Body Neutrality"]


# ---------------------------------------------------------------- reading the CV

def cv_lines(docx):
    """The CV as a list of lines; each line is a list of (italic, text) runs."""
    xml = zipfile.ZipFile(docx).read("word/document.xml").decode("utf-8")
    lines = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        line = []
        for r in re.findall(r"<w:r[ >].*?</w:r>", p, re.S):
            italic = bool(re.search(r'<w:i/>|<w:i w:val="(?:1|true)"/>', r))
            for piece in re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>|(<w:br\b[^>]*/>|<w:cr/>)|(<w:tab/>)", r, re.S):
                if piece[1]:
                    lines.append(line)
                    line = []
                elif piece[2]:
                    line.append((italic, "\t"))
                else:
                    line.append((italic, html.unescape(piece[0])))
        lines.append(line)
    return [l for l in lines if "".join(t for _, t in l).strip()]


def text(line):
    return "".join(t for _, t in line)


def sections(lines):
    """{heading: [lines]} for the headings this script uses."""
    wanted = RESEARCH_SECTIONS + list(ADDITIONAL_KINDS) + ["Articles", "Media Appearances", "Teaching"]
    out, current = {}, None
    for line in lines:
        t = text(line).strip()
        if t in wanted:
            current = t
            out[current] = []
        elif t in STOP or t in {"Invited Talks", "Mentorship"}:
            current = None
        elif current:
            out[current].append(line)
    return out


# ---------------------------------------------------------------- cleaning text

URL = re.compile(r"https?://\S+")


def strip_markers(s):
    return re.sub(r"^[\s*†‡◊°§¶#✝?]+", "", s)


def norm_key(s):
    return re.sub(r"[^a-z0-9]", "", html.unescape(re.sub(r"<[^>]+>", "", s)).lower())


def authors_html(a):
    a = re.sub(r"\s+,", ",", a.strip())  # "Walubita ,T." -> "Walubita, T."
    a = re.sub(r",(?=[A-Z])", ", ", a)
    a = re.sub(r"\b([A-Z][\w'’-]+) ([A-Z]\.)", r"\1, \2", a)  # "Schleider J." -> "Schleider, J."
    a = re.sub(r",? and (?=[A-Z][\w'’-]+, [A-Z]\.)", ", & ", a)
    a = re.sub(r"(?<=\.) & ", ", & ", a)
    if "&" not in a and a.count(".,") >= 1:
        a = re.sub(r", (?=[^,]+, [A-Z]\.(?: ?[A-Z]\.)*$)", ", & ", a)
    a = html.escape(a, quote=False)
    return a.replace(ME, f"<b>{ME}</b>")


def dashes(s):
    s = re.sub(r"(?<=[0-9])-(?=[e0-9])", "–", s)  # page ranges
    return s.replace(" - ", " – ")


def sentence_case(title):
    keep = set()
    for ph in PHRASES:
        for m in re.finditer(re.escape(ph), title):
            keep.update(range(m.start(), m.end()))
    out, pos, start = [], 0, True
    for word in re.split(r"(\s+)", title):
        if word.isspace() or not word:
            out.append(word)
            pos += len(word)
            continue
        letters = re.sub(r"[^A-Za-z]", "", word)
        if pos in keep or re.sub(r"[^\w]", "", word) in PROPER:
            new = word
        else:
            # each part of a hyphenated word: acronyms (U.S., COVID-19, CDI-2-SF, LGBTQ+) keep
            # their capitals, ordinary words lose their initial capital (the first word of the
            # title or of a subtitle keeps its own)
            parts = word.split("-")
            new = "-".join(part if (start and i == 0) or sum(c.isupper() for c in part) > 1
                           or re.sub(r"[^A-Za-z]", "", part) == "I"
                           else re.sub(r"[A-Z](?=[a-z])", lambda c: c.group().lower(), part, count=1)
                           for i, part in enumerate(parts))
        out.append(new)
        pos += len(word)
        start = word.endswith((":", "?", "!")) or bool(re.match(r"^[“\"(]?$", word))
    return "".join(out)


def link_label(url, kind):
    if "doi.org" in url:
        return "DOI"
    if "psyarxiv" in url or "osf.io/preprints" in url:
        return "Preprint"
    if "osf.io" in url:
        return "OSF"
    return {"report": "Report"}.get(kind, "Article")


def links_html(urls, kind="article"):
    return " · ".join(f'<a href="{html.escape(u)}">{link_label(u, kind)}</a>' for u in urls)


# ---------------------------------------------------------------- the site's current wording

def site_titles():
    titles = {}
    for name in ("research.html", "press.html"):
        page = (PAGES / name).read_text(encoding="utf-8")
        for t in re.findall(r'<div class="entry-title">(.*?)</div>', page):
            titles[norm_key(t)] = t
    return titles


def site_press_kinds():
    page = (PAGES / "press.html").read_text(encoding="utf-8")
    return {href: kind for href, kind in re.findall(r'<a href="([^"]+)">[^<]*</a> · [^·<]+ · ([^<]+)</div>', page)}


class Titles:
    def __init__(self):
        self.known = site_titles()
        self.new = []

    def __call__(self, cv_title):
        cv_title = cv_title.strip()
        if cv_title.endswith(".") and not re.search(r"\b[A-Z]\.[A-Z]\.$", cv_title):  # keep "U.K."
            cv_title = cv_title[:-1]
        key = norm_key(cv_title)
        if key in self.known:
            return self.known[key]
        t = sentence_case(cv_title).replace("'", "’")
        t = html.escape(re.sub(r"(?<=\b\d{4})-(?=\d{4}\b)", "–", t), quote=False)  # year ranges
        t = re.sub(r'"(.*?)"', r"“\1”", t)
        self.new.append(t)
        return t


# ---------------------------------------------------------------- parsing citations

CITE = re.compile(r"^(?P<authors>.+?)\s*\((?P<when>\d{4}|in press|under review|in preparation)[^)]*\)\.\s*(?P<rest>.*)$", re.S)


def parse_citation(line):
    """authors, when, title, venue (plain), urls."""
    raw = text(line).replace("\t", " ")
    lead = len(raw) - len(strip_markers(raw))
    m = CITE.match(raw[lead:])
    if not m:
        raise ValueError(f"cannot read citation: {raw[:80]}")
    urls = URL.findall(m["rest"])
    rest_start = lead + m.start("rest")
    # the venue (journal or book) starts at the first italic text after the year
    offset, venue_at = 0, None
    for italic, t in line:
        if venue_at is None and italic and t.strip() and offset + len(t) > rest_start:
            venue_at = max(offset + len(t) - len(t.lstrip()), rest_start) - rest_start
        offset += len(t)
    rest = m["rest"]
    if venue_at is not None:
        title, venue = rest[:venue_at], URL.sub("", rest[venue_at:])
    else:
        title, venue = URL.sub("", rest), ""
    return m["authors"], m["when"], title.strip(), re.sub(r"\s+", " ", venue).strip().rstrip(".").strip(), urls


def entry(title, meta):
    return f'<li class="entry">\n<div class="entry-title">{title}</div>\n<div class="entry-meta">{meta}</div>\n</li>'


def ul(entries):
    return '<ul class="entries">\n' + "\n".join(entries) + "\n</ul>"


# ---------------------------------------------------------------- research page

def research_page(secs, titles):
    groups = {}  # label -> entries, in order of first appearance
    for line in secs.get("Peer-Reviewed Publications", []):
        t = text(line)
        if not CITE.match(strip_markers(t)):
            continue  # the key to the markers
        authors, when, title, venue, urls = parse_citation(line)
        label = "In press" if when == "in press" else when
        meta = f"{authors_html(authors)} {html.escape(dashes(venue), quote=False)}."
        if urls:
            meta += " " + links_html(urls)
        groups.setdefault(label, []).append(entry(titles(title), meta))
    order = (["In press"] if "In press" in groups else []) + sorted((g for g in groups if g != "In press"), reverse=True)

    parts = ['<h1 class="page-title">Research</h1>', '<div class="jump">',
             '<a href="#published">Peer-reviewed publications</a>',
             '<a href="#additional">Additional publications</a>',
             '<a href="#under-review">Under review</a>',
             '<a href="#in-progress">In progress</a>', "</div>", "",
             '<h2 id="published" class="label-rule">Peer-reviewed publications</h2>', ""]
    for i, g in enumerate(order):
        parts += [f'<div class="group{"" if i == 0 else " group--ruled"}">', f'<h3 class="group-year">{g}</h3>',
                  ul(groups[g]), "</div>", ""]

    parts += ['<h2 id="additional" class="label-rule">Additional publications</h2>', ""]
    first = True
    for heading, label in ADDITIONAL_KINDS.items():
        items = []
        for line in secs.get(heading, []):
            authors, when, title, venue, urls = parse_citation(line)
            kind = "report" if heading == "Research Reports" else "article"
            if heading == "Book Chapters":
                chapter, _, book = title.partition(". In ")
                title = chapter
                eds = re.sub(r"\(Eds\.\)\s*$", "(Eds.),", book.strip())
                tail = f"In {eds} {venue}."  # the venue runs from the book's title to the publisher
            elif heading == "Research Reports":
                title, _, pub = title.partition(" (Report).")
                pub = re.sub(r"^[^:]*:\s*", "", pub.strip()).rstrip(".")
                tail = f"{pub}." if pub else ""
            else:
                tail = f"{dashes(venue)}." if venue else ""
            meta = f"{authors_html(authors)} ({when})."
            if tail:
                meta += " " + html.escape(tail, quote=False)
            if urls:
                meta += " " + links_html(urls, kind)
            items.append(entry(titles(title), meta))
        if items:
            parts += [f'<div class="group{"" if first else " group--ruled"}">', f'<div class="group-kind">{label}</div>',
                      ul(items), "</div>", ""]
            first = False

    for heading, anchor, name, extra in (("Manuscripts Under Review", "under-review", "Under review", ""),
                                         ("Research in Progress", "in-progress", "In progress", " group--last")):
        items = []
        for line in secs.get(heading, []):
            authors, when, title, venue, urls = parse_citation(line)
            meta = authors_html(authors)
            if urls:
                meta += " " + links_html(urls)
            items.append(entry(titles(title), meta))
        parts += [f'<h2 id="{anchor}" class="label-rule">{name}</h2>', "",
                  f'<div class="group group--plain{extra}">', '<div aria-hidden="true" class="group-gap"></div>',
                  ul(items), "</div>", ""]
    return "\n".join(parts).rstrip() + "\n"


# ---------------------------------------------------------------- press page

MONTHS = "January February March April May June July August September October November December".split()


def press_page(secs, titles):
    kinds = site_press_kinds()
    items = []  # (year, month, day, html)
    for line in secs.get("Articles", []):
        full = strip_markers(text(line))
        m = re.match(r"^.+?\((\d{4}), (\w+) (\d+)\)\.\s*(.+?)\.\s+(.+?)\.\s*(https?://\S+)", full)
        if not m:
            raise ValueError(f"cannot read article: {full[:80]}")
        year, month, day, title, outlet, url = m.groups()
        items.append((int(year), MONTHS.index(month), int(day), title, outlet, url, kinds.get(url, "Op-Ed"), f"{month} {day}, {year}"))
    for line in secs.get("Media Appearances", []):
        full = strip_markers(text(line))
        m = re.match(r"^(.+?)\.\s*[“\"](.+?)[”\"]\s*(\w+) (\d+), (\d{4})\.\s*(https?://\S+)", full)
        if not m:
            raise ValueError(f"cannot read media appearance: {full[:80]}")
        outlet, title, month, day, year, url = m.groups()
        items.append((int(year), MONTHS.index(month), int(day), title, outlet, url, kinds.get(url, "Coverage"), f"{month} {day}, {year}"))
    items.sort(key=lambda x: x[:3], reverse=True)

    parts = ['<h1 class="page-title">Press</h1>', ""]
    years = []
    for it in items:
        if it[0] not in years:
            years.append(it[0])
    for i, y in enumerate(years):
        entries = []
        for year, _, _, title, outlet, url, kind, date in items:
            if year != y:
                continue
            meta = f'<a href="{html.escape(url)}">{html.escape(outlet, quote=False)}</a> · {date} · {kind}'
            entries.append(entry(titles(title), meta))
        parts += [f'<div class="group {"group--top" if i == 0 else "group--ruled"}">', f'<h2 class="group-year">{y}</h2>',
                  ul(entries), "</div>", ""]
    return "\n".join(parts).rstrip() + "\n"


# ---------------------------------------------------------------- teaching tables

TERM_ORDER = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}


def teaching_tables(secs):
    original, other = [], {}
    institution, role = None, None
    for line in secs.get("Teaching", []):
        t = text(line).strip()
        cells = [c.strip() for c in t.split("\t") if c.strip()]
        if len(cells) == 2 and "University" in cells[0] and not re.match(r"[A-Z]+ \d", cells[0]):
            institution = cells[0]
            continue
        if len(cells) == 1 and not re.search(r"\d", t):  # a role ("Instructor"); notes carry figures
            role = cells[0]
            continue
        m = re.match(r"^([A-Z]{2,4} \d+\w*): (.+?) \((?:Undergraduate|Graduate)\)$", cells[0]) if len(cells) == 2 else None
        if not m:
            continue
        listing, course, term = m[1], m[2], cells[1]
        if role and role.startswith("Instructor and Creator"):
            original.append((term, listing, institution))
        elif role == "Instructor":
            other.setdefault((f"{listing}: {course}", institution), []).append(term)

    def key(term):
        season, year = term.split()
        return int(year), TERM_ORDER.get(season, 0)

    rows1 = "".join(f"<tr>\n<td>{t}</td>\n<td>{l}</td>\n<td>{i}</td>\n</tr>\n" for t, l, i in original)
    rows2 = "".join(f"<tr>\n<td>{html.escape(c, quote=False)}</td>\n<td>{', '.join(sorted(ts, key=key))}</td>\n<td>{i}</td>\n</tr>\n"
                    for (c, i), ts in other.items())
    return rows1, rows2


def teaching_page(secs):
    page = (PAGES / "teaching.html").read_text(encoding="utf-8")
    rows1, rows2 = teaching_tables(secs)
    bodies = list(re.finditer(r"<tbody>\n(.*?)</tbody>", page, re.S))
    if len(bodies) != 2 or not rows1 or not rows2:
        raise ValueError("teaching page or CV teaching section not as expected")
    for m, rows in reversed(list(zip(bodies, (rows1, rows2)))):
        page = page[:m.start(1)] + rows + page[m.end(1):]
    return page


# ---------------------------------------------------------------- main

def main():
    lines = cv_lines(sys.argv[1])
    secs = sections(lines)
    missing = [h for h in RESEARCH_SECTIONS[:1] + ["Media Appearances", "Teaching"] if not secs.get(h)]
    if missing:
        sys.exit(f"CV sections not found: {missing}; nothing written")
    titles = Titles()
    new_pages = {"research.html": research_page(secs, titles), "press.html": press_page(secs, titles),
                 "teaching.html": teaching_page(secs)}
    # a CV whose layout has changed can make whole sections disappear: refuse to
    # write when a page would lose more than a few entries at once
    for name, content in new_pages.items():
        before = (PAGES / name).read_text(encoding="utf-8").count('class="entry"') + (PAGES / name).read_text(encoding="utf-8").count("<tr>")
        after = content.count('class="entry"') + content.count("<tr>")
        if after < before - 3 and "--force" not in sys.argv:
            sys.exit(f"src/pages/{name} would go from {before} to {after} entries; nothing written "
                     "(check the CV, then run again with --force if this is right)")
    for name, content in new_pages.items():
        path = PAGES / name
        old = path.read_text(encoding="utf-8")
        if old != content:
            path.write_text(content, encoding="utf-8")
            print(f"changed src/pages/{name}")
        else:
            print(f"unchanged src/pages/{name}")
    if titles.new:
        print("\nnew titles, put in sentence case by rule (check their capitals):")
        for t in titles.new:
            print("  " + t)


if __name__ == "__main__":
    main()
