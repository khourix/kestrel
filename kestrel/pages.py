"""The switch-over: the new app (web/, built into web/dist) becomes the page at /kestrel/, and each theatre gets an address of
its own (/kestrel/iran/) with its own link preview. Standard library only. The workflow runs it after the web build:

    python3 kestrel/pages.py site web/dist

It reads what run.py wrote to site/ (data/v1/ from contract.py) and:
- writes the app's index.html once per address (the root, each theatre, each base, signals/, ground/, record/, map/, guide/, wall/,
  places/, each site/<id>/ (base/<id>/ its old address), each country/<iso3>/ and its tabs, each lane/<id>/, and country/;
  glossary/ is the Guide's old address) with its own title, description (a place's lead sentence) and og/twitter tags, and <base href> at the root so data, images and routes resolve from any depth;
- writes a page for each theatre's tabs (/kestrel/iran/ground/), each theatre's signals (/kestrel/signals/iran/) and each
  signal (/kestrel/signal/<id>/, and each signal in a country or lane file at /kestrel/signal/<family>.<place>/), so these addresses answer 200 to link previews and office networks, not 404 (proposal 28);
- writes 404.html, the same page: GitHub Pages serves it for any other address and the app reads the path, showing its own
  Not found page for one it does not know;
- writes next/index.html, which sends the preview's links (/kestrel/next/#/theatre/iran) on to the root, where the app moves
  them to their path, and classic/index.html, the same for the old page's address (/kestrel/classic/#iran/signals). The old
  page itself retired on 7 Dec 2026 (audit S3).
Each theatre's preview image is og/<theatre>.jpg when the workflow drew it from og-card-<theatre>.html, else the site's og.jpg;
a country's or lane's is og/country-<id>.jpg or og/lane-<id>.jpg the same way (share.write_place_cards).
If this fails, the workflow stops before the upload, so the last good site stays live.
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import sys

import brand
import share

NAME = brand.NAME
URL = brand.URL
ROOT = "/" + brand.SITE.split("/", 1)[1].strip("/") + "/" if "/" in brand.SITE else "/"


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def page(shell, path, title, desc, image, alt, noindex=False, canonical=None):
    """The app's index.html for one address. path is relative to the root ('' or 'iran/'); canonical, when an old address
    opens a page that now lives at another (base/<id>/ at site/<id>/)."""
    e = lambda s: html.escape(s, quote=True)
    tags = (f'\n<base href="{ROOT}">\n<link rel="canonical" href="{URL}{canonical if canonical is not None else path}">\n'
            + ('<meta name="robots" content="noindex">\n' if noindex else "")
            + f'<link rel="alternate" type="application/rss+xml" title="{NAME}: this week" href="feed.xml">\n'
            + '<link rel="manifest" href="site.webmanifest">\n'
            + f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="{NAME}">\n'
            + f'<meta property="og:title" content="{e(title)}">\n<meta property="og:description" content="{e(desc)}">\n'
            + f'<meta property="og:url" content="{URL}{path}">\n<meta property="og:image" content="{e(image)}">\n'
            + '<meta property="og:image:type" content="image/jpeg">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            + f'<meta property="og:image:alt" content="{e(alt)}">\n<meta name="twitter:card" content="summary_large_image">\n'
            + f'<meta name="twitter:title" content="{e(title)}">\n<meta name="twitter:description" content="{e(desc)}">\n<meta name="twitter:image" content="{e(image)}">')
    for anchor in ('<meta charset="utf-8">', f"<title>{NAME}</title>", '<meta name="description" content="'):
        if anchor not in shell:
            raise ValueError(f"the app's index.html has no {anchor}")
    out = shell.replace('<meta charset="utf-8">', '<meta charset="utf-8">' + tags, 1).replace(f"<title>{NAME}</title>", f"<title>{e(title)}</title>", 1)
    out = _links_after_base(out)
    return re.sub(r'<meta name="description" content="[^"]*">', lambda _: f'<meta name="description" content="{e(desc)}">', out, count=1)


def _links_after_base(doc):
    """A link above <base> (a font preload a build put at the top of the head) resolves against the page's own address, so on any
    page but the root it asks for a file that is not there, then fetches it again: such links move to just after the base."""
    at = doc.find("<base ")
    if at < 0:
        return doc
    head, rest = doc[:at], doc[at:]
    moved = re.findall(r"<link\b[^>]*>\s*", head)
    if not moved:
        return doc
    end = rest.index(">") + 1
    return re.sub(r"<link\b[^>]*>\s*", "", head) + rest[:end] + "\n" + "".join(m.strip() + "\n" for m in moved).rstrip("\n") + rest[end:]


def inline_brief(shell, brief):
    """The run's brief.json written into the page (audit P8), so the board paints without waiting for a fetch; the app still asks
    for brief.json after the first paint and takes it if it is newer."""
    blob = json.dumps(brief, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    tag = f'<script id="ww-brief" type="application/json">{blob}</script>\n'
    if "</head>" not in shell:
        raise ValueError("the app's index.html has no </head>")
    return shell.replace("</head>", tag + "</head>", 1)


# the glossary's link preview; its terms are written once, in the app (web/src/data/glossary.ts)
GLOSSARY = (f"How to read {NAME}: the two answers each theatre gives (Now and its level), what its words and numbers mean in one "
            "plain sentence each, and where the data comes from.")
# the wall view's link preview: Watch on a spare screen, for a room
WALL = (f"{NAME} on a spare screen: the theatres closest to Watch, the week's tripwires and how old the data is, in large type, "
        "with the globe moving between theatres. It updates itself.")


# the country list's and each country page's link preview
COUNTRIES = ("Every country on one list: travel advice from four governments, the official alerts open there (disasters, "
             f"outbreaks, internet outages, earthquakes) and how well {NAME} can see it.")
PLACES = (f"Every place {NAME} watches on one list: countries, war theatres, sea lanes and sites, each with what is already "
          "happening there, its tripwires on and how well it is seen.")
COUNTRY = ("travel advice from the US, UK, Canada and Germany in their own words, the official alerts open there, and how well "
           f"{NAME} can see it.")


# the sections of a theatre's and a country's page that have an address of their own, with the words the app puts in the title
# (TAB_WORD in web/src/app/address.ts); the addresses keep the words the tabs had, so an old link still opens
TABS = (("signals", "Signals"), ("ground", "Sites"), ("history", "History"), ("context", "Who is involved"))
COUNTRY_TABS = (("signals", "Signals"), ("ground", "Places"), ("history", "History"), ("context", "Travel advice"))


NEXT = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>{NAME}</title>
<script>location.replace('../' + location.hash)</script></head>
<body><p>{NAME} has moved to <a href="../">the main address</a>.</p></body></html>
"""


def robots():
    """robots.txt (audit B3): everything may be read except the two redirect pages; the sitemap lists the real addresses."""
    return f"User-agent: *\nDisallow: {ROOT}classic/\nDisallow: {ROOT}next/\n\nSitemap: {URL}sitemap.xml\n"


def _place(v1, kind, pid):
    """A place file (data/v1/<kind>/<id>.json), or {} when it is missing or does not parse."""
    try:
        return json.loads(_read(os.path.join(v1, kind, f"{pid}.json"))) or {}
    except (OSError, ValueError):
        return {}


def _lead(v1, kind, pid):
    """A place file's lead sentence (lead.py), or None when the file or its lead is missing."""
    return _place(v1, kind, pid).get("lead") or None


def _place_signals(shell, pages, f, pid, name, desc, img, alt):
    """One page per signal in a place's file, at signal/<family>.<place id>/ (KESTREL_SPEC.md 4.3, 8.7), so a link from the
    place's Signals tab answers 200 as a theatre signal's does. Out of the sitemap, as every signal page is. shell is the app's
    page without the inlined brief (about 3 KB, not 34): there are some 3,000 of these, and the page needs the place's file first."""
    for sg in f.get("signals") or []:
        fam = sg.get("id", "")
        if re.fullmatch(r"[a-z_]+", fam):
            label = sg.get("label") or fam
            path = f"signal/{fam}.{pid}/"
            pages[path] = page(shell, path, f"{name}: {label} · {NAME}", f"{name}: {label}, against its own usual there. {desc}", img, alt)


def sitemap(paths, day):
    """sitemap.xml (audit B3): the addresses a reader would land on, each with the day of this run."""
    from xml.sax.saxutils import escape
    urls = "".join(f"<url><loc>{escape(URL + p)}</loc><lastmod>{day}</lastmod></url>\n" for p in paths)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'


def build(site, dist, today=None):
    """-> the number of pages written. Nothing in site/ changes until every page is ready."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    v1 = os.path.join(site, "data", "v1")
    brief = json.loads(_read(os.path.join(v1, "brief.json")))
    try:
        bases = json.loads(_read(os.path.join(v1, "map", "live.json"))).get("bases") or []
    except (OSError, ValueError):
        bases = []
    bare = _read(os.path.join(dist, "index.html"))   # without the brief: a place signal's page reads the place's file, not the board
    shell = inline_brief(bare, brief)
    stamp = "".join(c for c in brief.get("generated", "") if c.isdigit())
    img = lambda name: f"{URL}{name}?v={stamp}"
    c = brief.get("counts") or {}
    about = f"Early warning for {c.get('theatres', len(brief['theatres'])) + len(brief.get('newer') or [])} war theatres, from {share.signals_phrase(dict(c, signals=c.get('signals', 0)))}. Updated every 30 minutes."
    head = brief.get("headline", "")
    site_img, site_alt = img("og.jpg"), f"{NAME}: " + head

    def card(kind, pid, name, desc):
        """A place's own share image, og/<kind>-<id>.jpg, when the workflow drew it from share.place_card_html (KESTREL_SPEC.md
        6.10); else the site's card."""
        if os.path.exists(os.path.join(site, "og", f"{kind}-{pid}.jpg")):
            return img(f"og/{kind}-{pid}.jpg"), f"{NAME}: {desc}"   # the lead names the place
        return site_img, site_alt

    pages = {"": page(shell, "", NAME, f"{head} {about}".strip(), site_img, site_alt)}
    for t in brief["theatres"]:
        h = share.theatre_headline(t["name"], t.get("level") or "Normal", t.get("tellsOn", 0),
                                    None if t.get("level") else t.get("memberLevels"), t.get("levelFrom") == "warning")
        has_card = os.path.exists(os.path.join(site, "og", f"{t['id']}.jpg"))
        t_desc = " ".join(x for x in (t.get("context") and t["context"] + ".", h, about) if x)
        t_img, t_alt = (img(f"og/{t['id']}.jpg"), f"{NAME}: {h}") if has_card else (site_img, site_alt)
        pages[f"{t['id']}/"] = page(shell, f"{t['id']}/", f"{t['name']} · {NAME}", t_desc, t_img, t_alt)
        for tab, word in TABS:
            pages[f"{t['id']}/{tab}/"] = page(shell, f"{t['id']}/{tab}/", f"{t['name']}, {word} · {NAME}", t_desc, t_img, t_alt)
        pages[f"signals/{t['id']}/"] = page(shell, f"signals/{t['id']}/", f"Signals in {t['name']} · {NAME}", t_desc, t_img, t_alt)
    for b in bases:
        if not re.fullmatch(r"[\w.-]+", b.get("id", "")):
            continue
        name = b.get("name", "").split(",")[0] or b["id"]
        why = b.get("why") or "A base watched on free satellite radar."
        try:   # the site's lead (contract.site, KESTREL_SPEC.md 5.7) when its file is there
            why = json.loads(_read(os.path.join(v1, "site", f"{b['id']}.json"))).get("lead") or why
        except (OSError, ValueError):
            pass
        pages[f"site/{b['id']}/"] = page(shell, f"site/{b['id']}/", f"{name} · {NAME}", why, site_img, site_alt)
        # the old address opens the same site, and the app swaps the address bar to site/<id>/ (section 4.5)
        pages[f"base/{b['id']}/"] = page(shell, f"base/{b['id']}/", f"{name} · {NAME}", why, site_img, site_alt, canonical=f"site/{b['id']}/")
    for path, title in (("signals/", "Signals"), ("record/", "Record"), ("map/", "Map")):
        pages[path] = page(shell, path, f"{title} · {NAME}", f"{head} {about}".strip(), site_img, site_alt)
    try:
        signals = json.loads(_read(os.path.join(v1, "signals", "index.json"))).get("signals") or []
    except (OSError, ValueError):
        signals = []
    for sg in signals:
        sid = sg.get("id", "")
        if not re.fullmatch(r"[\w.-]+", sid) or sid in (".", ".."):
            continue
        label = sg.get("label") or sid
        pages[f"signal/{sid}/"] = page(shell, f"signal/{sid}/", f"{label} · {NAME}", f"{label}: one of the public signals {NAME} reads. {about}", site_img, site_alt)
    try:   # country pages (countrydata.py): the list, and one address per country, by its ISO3 code in lower case
        countries = json.loads(_read(os.path.join(v1, "countries.json"))).get("countries") or []
    except (OSError, ValueError):
        countries = []
    try:   # every site places.json lists opens its dossier, which says when no run watches it (KESTREL_SPEC.md 8.5)
        listed_sites = [p for p in json.loads(_read(os.path.join(v1, "places.json"))).get("places") or [] if p.get("k") == "s"]
    except (OSError, ValueError):
        listed_sites = []
    thin = set()   # sites no run watches and provisional theatres: their pages open, but stay out of the sitemap
    try:
        prov = [p for p in json.loads(_read(os.path.join(v1, "places.json"))).get("places") or [] if p.get("k") == "t"]
    except (OSError, ValueError):
        prov = []
    for p in prov:   # a theatre with no file (provisional, emerging or confirmed by rule) opens its own dossier (KESTREL_SPEC.md 8.4)
        tid = p.get("id", "")
        if re.fullmatch(r"[a-z_]+", tid) and f"{tid}/" not in pages:
            pages[f"{tid}/"] = page(shell, f"{tid}/", f"{p.get('n') or tid} · {NAME}",
                                    f"{p.get('n') or tid}: a theatre with no labelled history yet; its level comes from its countries.", site_img, site_alt)
            thin.add(f"{tid}/")
            for tab, word in TABS:
                pages[f"{tid}/{tab}/"] = page(shell, f"{tid}/{tab}/", f"{p.get('n') or tid}, {word} · {NAME}",
                                              f"{p.get('n') or tid}: a theatre with no labelled history yet.", site_img, site_alt)
                thin.add(f"{tid}/{tab}/")
    for p in listed_sites:
        sid = p.get("id", "")
        if re.fullmatch(r"[a-z0-9_]+", sid) and f"site/{sid}/" not in pages:
            nm = (p.get("n") or sid).split(",")[0]
            pages[f"site/{sid}/"] = page(shell, f"site/{sid}/", f"{nm} · {NAME}", f"{nm}: a site {NAME} lists; no run watches it on radar yet.",
                                         site_img, site_alt)
            thin.add(f"site/{sid}/")
    if countries:
        pages["places/"] = page(shell, "places/", f"Places · {NAME}", PLACES, site_img, site_alt)
        # the old list's address opens Places filtered to countries, and the app swaps the address bar (section 4.5)
        pages["country/"] = page(shell, "country/", f"Countries · {NAME}", COUNTRIES, site_img, site_alt, canonical="places/")
    twins = {p["co"]: p["id"] for p in prov if p.get("co")}   # a country whose theatre carries its name: one page, at the theatre's address
    for ct in countries:
        cid, name = ct.get("id", ""), ct.get("name") or ""
        if re.fullmatch(r"[a-z]{3}", cid) and name:
            f = _place(v1, "country", cid)
            desc = f.get("lead") or f"{name}: {COUNTRY}"   # the page's lead sentence (KESTREL_SPEC.md 6.6, 6.9)
            c_img, c_alt = card("country", cid, name, desc)
            one = twins.get(cid)   # the app swaps the address bar to the theatre's, tab for tab
            pages[f"country/{cid}/"] = page(shell, f"country/{cid}/", f"{name} · {NAME}", desc, c_img, c_alt, canonical=one and f"{one}/")
            if one:
                thin.add(f"country/{cid}/")
            for tab, word in COUNTRY_TABS:   # the sections of the page (KESTREL_SPEC.md 8.3), out of the sitemap
                pages[f"country/{cid}/{tab}/"] = page(shell, f"country/{cid}/{tab}/", f"{name}, {word} · {NAME}", desc,
                                                      c_img, c_alt, canonical=one and f"{one}/{tab}/")
            _place_signals(bare, pages, f, cid, name, desc, c_img, c_alt)
    try:   # sea lanes (KESTREL_SPEC.md 8.6): one address each, described by its lead
        lanes = [p for p in json.loads(_read(os.path.join(v1, "places.json"))).get("places") or [] if p.get("k") == "l"]
    except (OSError, ValueError):
        lanes = []
    for ln in lanes:
        lid = ln.get("id", "")
        if re.fullmatch(r"[a-z0-9_]+", lid):
            nm = ln.get("n") or lid
            f = _place(v1, "lane", lid)
            desc = f.get("lead") or f"{nm}: a sea lane {NAME} watches."
            l_img, l_alt = card("lane", lid, nm, desc)
            pages[f"lane/{lid}/"] = page(shell, f"lane/{lid}/", f"{nm} · {NAME}", desc, l_img, l_alt)
            _place_signals(bare, pages, f, lid, nm, desc, l_img, l_alt)
    pages["guide/"] = page(shell, "guide/", f"Guide · {NAME}", GLOSSARY, site_img, site_alt)
    pages["glossary/"] = pages["guide/"]  # the old address: same page, canonical /guide/, and the app swaps the address bar
    pages["wall/"] = page(shell, "wall/", f"Wall · {NAME}", WALL, site_img, site_alt)
    n = len(bases)
    watched = (f"{n} {'base is' if n == 1 else 'bases are'}" if n else "Bases are") + " watched on satellite images; most are passed by Sentinel-1 radar every two to three days."
    pages["ground/"] = page(shell, "ground/", f"Satellite · {NAME}", f"{watched} Unusual heat is checked on Sentinel-2 pictures, and the page counts what is near the sea chokepoints. {about}",
                            site_img, site_alt)
    not_found = page(shell, "", NAME, about, site_img, site_alt, noindex=True)

    # every page is ready: now change site/
    for name in os.listdir(dist):
        src, dst = os.path.join(dist, name), os.path.join(site, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        elif name != "index.html":
            shutil.copyfile(src, dst)
    for path, text in pages.items():
        _write(os.path.join(site, path, "index.html"), text)
    _write(os.path.join(site, "404.html"), not_found)
    _write(os.path.join(site, "robots.txt"), robots())
    listed = [p for p in pages if not p.startswith(("signal/", "wall/", "glossary/", "base/")) and p != "country/" and p not in thin
              and not re.fullmatch(r"country/[a-z]{3}/\w+/", p)]
    _write(os.path.join(site, "sitemap.xml"), sitemap(listed, (brief.get("generated") or "")[:10] or today.isoformat()))
    _write(os.path.join(site, "next", "index.html"), NEXT)
    _write(os.path.join(site, "classic", "index.html"), NEXT)   # the old page's address: its hash links move to their path
    return len(pages) + 3


if __name__ == "__main__":
    site, dist = sys.argv[1], sys.argv[2]
    print("pages:", build(site, dist))
