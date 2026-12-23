"""Data contract v1: the JSON files the new app reads, written next to the page every run. Standard library only.

    data/v1/brief.json                 first paint: headline, levels, the feed of the last 30 days (about 45 KB), and the data's health
                                       for the top bar ("health", added November 2026: {statuses, sources: [{source, why}],
                                       everyMinutes, lateAfterMinutes}, or null when it could not be built)
    data/v1/theatres/<id>.json         one theatre in full
    data/v1/signals/index.json         every signal, with a 40-point spark line
    data/v1/signals/series/<id>.json   one signal's full history, loaded on demand
    data/v1/signals/buildup.json       every theatre's five group histories over the last 60 days, for the Signals page (about 25 KB)
    data/v1/signals/countries.json     every country's scored signals today and its group histories over the last 30 days, for the same
                                       page by country (country_signals(), written by countrydata.py, added 22 December 2026)
    data/v1/map/live.json              aircraft, ships, fires, bases, warnings, places; each chokepoint says whether the dark-ship
                                       and loitering data cover it ("gfw", added November 2026)
    data/v1/bases/<id>.json            one base in full, with its radar history and image chips
    data/v1/record.json                the forward record, the model's gates, siren tempo, data health, and what the tripwires and
                                       readings did before the newest past events ("past", added November 2026; null when it could
                                       not be built, so the run still writes every file)
    data/v1/events.json                the labelled event list
    data/v1/countries.json             every country, for the country list and the search (countrydata.py, December 2026)
    data/v1/country/<id>.json          one country: travel advice, official alerts, how well Kestrel sees it (countrydata.py)
    data/v1/alerts.json                every open official alert once, with a point for the World map (countrydata.py)
    data/v1/places.json                every place (country, theatre, sea lane, site) once, for Places, search and the map (places(),
                                       KESTREL_SPEC.md section 5.2, added December 2026)
    data/v1/ships.json                 UKMTO's reports on ships in the last 90 days, in their own words (ships(), added December 2026)

Every file also carries "contract": the contract's minor version (CONTRACT), so the app can tell a newer file from a broken
one. The new files' shapes are JSON Schemas in kestrel/schema/, which test_contract.py checks the demo render against.

Every file carries {"schema": "kestrel/v1", "kind": ..., "generated": ...}. Positions are [lon, lat], as in GeoJSON.
The files are built from the page data (dashboard.build_data), so the old page and the new app always show the same run.
SHAPES below is the contract; validate() checks a file against it and the tests run it on every file.
"""
import csv
import datetime as dt
import json
import os
import re
from collections import Counter

import brand
import config as C
import countryacled
import countryfamilies as CF
import feedgroups
import geo
import lead
import placechanges
import share
import shipreports
import shortnames
import theatrelife
import warning
from tells import SHORT as _TELL_SHORT

SCHEMA = "kestrel/v1"
GROUPS = {"logistics": "Logistics", "financial": "Markets", "behavioral": "People", "information": "News", "geospatial": "Physical"}

# kind -> {key: type}; a key ending in [] is a list whose items must carry the keys in ITEMS[kind + "." + key]
NUM = (int, float)
OPT_NUM = (int, float, type(None))
OPT_STR = (str, type(None))
SHAPES = {
    "brief": {"generated": str, "headline": str, "counts": dict, "global": dict, "regions[]": list, "theatres[]": list, "feed[]": list, "model": dict,
              "health": (dict, type(None)), "replay": (dict, type(None))},
    # a theatre's level is null when it has several countries: it shows theirs instead (theatrelife.roll_theatres)
    "theatre": {"id": str, "name": str, "region": str, "level": OPT_STR, "score": OPT_NUM, "signals": dict, "tells[]": list, "groups": dict, "official[]": list,
                "history[]": list, "items[]": list, "events[]": list, "center": (list, type(None)), "countries": list},
    "signals": {"generated": str, "groups": dict, "signals[]": list},
    "series": {"id": str, "points": list, "zHistory": list},
    "buildup": {"dates": list, "theatres[]": list},
    "map": {"theatres": dict, "aircraft[]": list, "ships[]": list, "fires[]": list, "bases[]": list, "warnings[]": list, "cities[]": list,
            "chokepoints[]": list},
    "base": {"id": str, "name": str, "state": str, "ll": list, "radar": list, "why": str, "images": dict, "parts[]": list},
    "record": {"forward": (list, type(None)), "model": (dict, type(None)), "tempo": dict, "health": dict, "past[]": (list, type(None))},
    "events": {"through": str, "events[]": list},
    "status": {"theatre": str, "name": str, "level": str, "buildup": str, "reading": OPT_NUM, "lit": list, "url": str},
    # country pages (countrydata.py, added December 2026): every country, and one file per country
    "countries": {"countries[]": list, "sources": dict},
    "places": {"places[]": list},
    # sea lanes as places (lanes.py, KESTREL_SPEC.md 5.6): one file per lane, and their shapes for the map
    "lane": {"id": str, "name": str, "shores[]": list, "theatres[]": list, "signals[]": list, "tripwires[]": list, "incidents[]": list,
             "lead": str, "health": dict, "sources": dict},
    "lanes": {"type": str, "features[]": list},
    "alerts": {"alerts[]": list, "sources": dict},
    "ships": {"reports[]": list, "checked": OPT_STR, "days": int},      # UKMTO's reports on ships, in its own words (shipreports.py)
    # every country's signals beside each other, for Signals by country (country_signals, 22 December 2026)
    "countrysignals": {"dates": list, "families[]": list, "countries[]": list},
    "country": {"id": str, "iso2": str, "name": str, "continent": str, "capital": (str, type(None)), "ll": (list, type(None)),
                "box": (list, type(None)), "neighbours[]": list, "theatres[]": list, "advice[]": list, "alerts[]": list, "sees[]": list,
                "signals[]": list, "outlook": dict, "sources": dict},
}
ITEMS = {
    "brief.regions": {"id": str, "name": str, "theatres": list, "level": str},
    "brief.theatres": {"id": str, "name": str, "region": str, "level": OPT_STR, "tellsOn": int, "tellsTotal": int, "strong": int, "context": (str, type(None)),
                       "groups": dict, "levels": list, "wires": list, "tellsLit": list},
    "brief.feed": {"date": str, "kind": str, "theatre": str, "title": str, "detail": str, "to": dict},
    "theatre.tells": {"id": str, "name": str, "on": bool, "says": str},
    "theatre.official": {"name": str, "id": str, "date": str, "value": str},
    "theatre.history": list,
    "theatre.items": {"date": str, "kind": str, "text": str},
    "theatre.events": {"date": str, "kind": str, "text": str},
    "signals.signals": {"id": str, "label": str, "group": str, "theatre": str, "z": OPT_NUM, "status": str, "spark": list},
    "buildup.theatres": {"id": str, "name": str, "groups": dict},
    "map.aircraft": {"ll": list, "call": str, "class": str},
    "map.ships": {"ll": list, "name": str},
    "map.fires": {"ll": list, "mw": NUM, "date": str, "class": str},
    "map.bases": {"id": str, "name": str, "state": str, "ll": list},
    "map.warnings": {"ll": list, "text": str},
    "base.parts": {"part": str, "state": str, "history": list, "images": dict},
    "map.cities": {"ll": list, "name": str, "theatre": str},
    "map.chokepoints": {"ll": list, "name": str, "gfw": bool},
    "events.events": {"date": str, "theatre": str, "kind": str, "text": str},
    "record.past": {"date": str, "theatre": str, "site": str, "kind": str, "text": str, "tripwires": dict, "window": int, "groups": dict},
    "countries.countries": {"id": str, "iso2": str, "name": str, "continent": str, "theatres": list, "advice": (int, type(None)), "alerts": int,
                            "expected": (int, float, type(None)), "sees": str, "map": (str, type(None))},
    "places.places": {"k": str, "id": str, "n": str},
    "country.neighbours": {"id": str, "name": str},
    "country.theatres": {"id": str, "name": str},
    "country.advice": {"gov": str, "who": str, "level": (int, type(None)), "says": str, "date": (str, type(None)), "url": (str, type(None)),
                       "parts": list},
    "country.alerts": {"source": str, "kind": str, "level": (str, type(None)), "title": str, "date": (str, type(None)), "url": str},
    "country.sees": {"family": str, "grade": str, "says": str},
    "country.signals": {"id": str, "label": str, "unit": str, "says": str, "source": str, "url": str, "points": list,
                        "weeks": list, "months": list, "day": (str, type(None)), "latest": OPT_NUM, "since": (str, type(None)),
                        "kept": int, "usual": OPT_NUM},
    "alerts.alerts": {"source": str, "kind": str, "level": (str, type(None)), "title": str, "date": (str, type(None)), "url": str,
                      "ll": list, "at": str, "countries": list, "lines": list},
    "ships.reports": {"id": str, "n": int, "ll": list, "day": str, "what": str, "attack": bool, "where": str, "text": str, "url": str},
}
# kind.key -> {key: type} for an object (not a list) that must carry these keys when it is there
FIELDS = {
    "country.outlook": {"views": (dict, type(None)), "ucdp": (dict, type(None)), "cf": (dict, type(None)), "jwc": (dict, type(None)),
                        "cw": (dict, type(None)), "dtm": (dict, type(None)), "acled": (dict, type(None))},
    "brief.replay": {"heatFrom": str, "tripwires": dict},
    "brief.health": {"statuses": dict, "sources": list, "everyMinutes": int, "lateAfterMinutes": int},
    "record.health": {"errors": list, "statuses": dict},
}


def validate(obj):
    """-> list of problems; empty when the file matches its kind's shape."""
    out = []
    if obj.get("schema") != SCHEMA:
        return [f"schema is {obj.get('schema')!r}, not {SCHEMA!r}"]
    kind = obj.get("kind")
    if kind not in SHAPES:
        return [f"unknown kind {kind!r}"]
    for key, typ in SHAPES[kind].items():
        name = key[:-2] if key.endswith("[]") else key
        if name not in obj:
            out.append(f"{kind}: missing {name}")
            continue
        if not isinstance(obj[name], typ):
            out.append(f"{kind}.{name}: {type(obj[name]).__name__}, expected {typ}")
            continue
        sub = FIELDS.get(f"{kind}.{name}")
        if sub and isinstance(obj[name], dict):
            for k, t in sub.items():
                if not isinstance(obj[name].get(k), t):
                    out.append(f"{kind}.{name}.{k}: {type(obj[name].get(k)).__name__}, expected {t}")
            if name == "health" and isinstance(obj[name].get("sources"), list):
                for i, x in enumerate(obj[name]["sources"]):
                    if not (isinstance(x, dict) and isinstance(x.get("source"), str) and isinstance(x.get("why"), str)):
                        out.append(f"{kind}.health.sources[{i}]: expected {{source, why}} strings")
        item = ITEMS.get(f"{kind}.{name}")
        if key.endswith("[]") and item and obj[name] is not None:
            for i, x in enumerate(obj[name]):
                if isinstance(item, type):
                    if not isinstance(x, item):
                        out.append(f"{kind}.{name}[{i}]: {type(x).__name__}, expected {item.__name__}")
                    continue
                for k, t in item.items():
                    if k not in x:
                        out.append(f"{kind}.{name}[{i}]: missing {k}")
                    elif not isinstance(x[k], t):
                        out.append(f"{kind}.{name}[{i}].{k}: {type(x[k]).__name__}, expected {t}")
                if len(out) > 20:
                    return out
    for k in ("ll", "center"):   # positions are [lon, lat]
        v = obj.get(k)
        if isinstance(v, list) and len(v) == 2 and not (-180 <= v[0] <= 180 and -90 <= v[1] <= 90):
            out.append(f"{kind}.{k}: {v} is not [lon, lat]")
    return out


SCHEMA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema")
_JSON_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list, "null": type(None)}


def load_schema(name):
    """kestrel/schema/<name>.schema.json"""
    with open(os.path.join(SCHEMA_DIR, f"{name}.schema.json"), encoding="utf-8") as f:
        return json.load(f)


def schema_problems(obj, schema, path="$", root=None):
    """-> problems with obj against a JSON Schema, using only the keywords kestrel/schema/ uses: type, enum, required,
    properties, additionalProperties (false), items, minItems, maxItems, minLength, maxLength, pattern and local $ref. A small
    standard-library checker, so the live build needs no new package (KESTREL_SPEC.md, section 5.1)."""
    root = root or schema
    if "$ref" in schema:
        node = root
        for part in schema["$ref"].lstrip("#/").split("/"):
            node = node[part]
        return schema_problems(obj, node, path, root)
    out = []
    if "enum" in schema and obj not in schema["enum"]:
        return [f"{path}: {obj!r} is not one of {schema['enum']}"]
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        ok = any(isinstance(obj, _JSON_TYPES[t]) and not (t in ("integer", "number") and isinstance(obj, bool)) for t in types)
        if not ok:
            return [f"{path}: {type(obj).__name__}, expected {'/'.join(types)}"]
    if isinstance(obj, str):
        if len(obj) < schema.get("minLength", 0) or len(obj) > schema.get("maxLength", len(obj)):
            out.append(f"{path}: length {len(obj)} outside {schema.get('minLength', 0)} to {schema.get('maxLength', 'any')}")
        if "pattern" in schema and not re.search(schema["pattern"], obj):
            out.append(f"{path}: {obj!r} does not match {schema['pattern']}")
    if isinstance(obj, dict):
        props = schema.get("properties", {})
        out += [f"{path}: missing {k}" for k in schema.get("required", []) if k not in obj]
        if schema.get("additionalProperties") is False:
            out += [f"{path}: unexpected key {k}" for k in obj if k not in props]
        for k, sub in props.items():
            if k in obj:
                out += schema_problems(obj[k], sub, f"{path}.{k}", root)
    if isinstance(obj, list):
        if len(obj) < schema.get("minItems", 0) or len(obj) > schema.get("maxItems", len(obj)):
            out.append(f"{path}: {len(obj)} items, outside {schema.get('minItems', 0)} to {schema.get('maxItems', 'any')}")
        if "items" in schema:
            for i, x in enumerate(obj):
                out += schema_problems(x, schema["items"], f"{path}[{i}]", root)
                if len(out) > 20:
                    break
    return out


CONTRACT = "1.2"   # the contract's minor version, on every file beside generated (KESTREL_SPEC.md, section 5.1)


def _head(kind, generated, **body):
    return dict({"schema": SCHEMA, "kind": kind, "generated": generated, "contract": CONTRACT}, **body)


def _r(x, n=3):
    return None if x is None else round(x, n)


class _LL:
    """Page pixels (the region-wide Mercator in geo.region_map) -> [lon, lat]."""

    def __init__(self, m):
        self.p = geo.Proj(geo.REGION, m["w"], m["h"]) if m else None

    def __call__(self, xy):
        if not self.p or not xy:
            return None
        lon, lat = self.p.lonlat(*xy)
        return [round(lon, 3), round(lat, 3)]


def _box_center(t):
    if t not in C.BOXES:
        return None
    la0, la1, lo0, lo1 = C.BOXES[t]
    return [round((lo0 + lo1) / 2, 3), round((la0 + la1) / 2, 3)]


VIEW_PAD = 0.06     # room round the countries of a theatre with no frame of its own, as a share of their width and height


def _view(t, tm=None):
    """The frame the map opens a theatre in, [[west, south], [east, north]]: its hand frame (config.THEATRES), widened where one of its
    core countries runs past it, else its core countries' own bounds with a little room. None for a theatre that has neither."""
    import theatres as TH
    v, rows = C.THEATRES.get(t, {}).get("view"), TH.countries()
    land = [rows[c] for c in ((tm or _theatre_map())["theatres"].get(t) or {}).get("core", []) if c in rows and rows[c]["lat_min"] != ""]
    box = land and (min(float(r["lon_min"]) for r in land), max(float(r["lon_max"]) for r in land), min(float(r["lat_min"]) for r in land), max(float(r["lat_max"]) for r in land))
    if box and v:
        v = (min(v[0], box[0]), max(v[1], box[1]), min(v[2], box[2]), max(v[3], box[3]))
    elif box:
        x, y = VIEW_PAD * (box[1] - box[0]), VIEW_PAD * (box[3] - box[2])
        v = tuple(round(q, 2) for q in (box[0] - x, box[1] + x, box[2] - y, box[3] + y))
    return [[v[0], v[2]], [v[1], v[3]]] if v else None


def _region_of(data):
    return {k: r for r in data.get("regions") or [] for k in r["kids"]}


def _scored(series, t):
    return [s for s in series if s["t"] == t and s.get("z") is not None and s["st"] == "ok"]


def _shorts(data, t):
    """{signal: its name on this theatre's own page} (shortnames.signals)."""
    return shortnames.signals([(s["id"], s["l"]) for s in data["series"] if s["t"] == t], _place_names())


def _groups(data, t, top=0):
    """Each group's distance from usual; with top, also its last 60 days and the signals in it furthest from usual, which a page can name
    without reading every signal. The page shows the six furthest of them all, so top is six there: all six may be in one group."""
    th = data["theatres"][t]
    short = _shorts(data, t) if top else {}
    out = {}
    for d, name in GROUPS.items():
        v = th["doms"].get(d) or {}
        g = {"z": v.get("z"), "fast": bool(v.get("fast"))}
        if top:
            best = sorted([s for s in _scored(data["series"], t) if s["d"] == d], key=lambda s: -abs(s["z"]))[:top]
            g.update(history=v.get("h") or [], top=[{"id": s["id"], "label": s["l"], "short": short[s["id"]], "sub": s.get("s", ""), "z": s["z"]} for s in best])
        out[name] = g
    return out


LINES = ("watch", "elevated", "critical")


def lines(v):
    """Where the Watch, Elevated and Critical lines sit on the 0 to 100 reading (engine.logistic_score of each threshold): Watch at
    50 and Critical at 90 by construction, Elevated in between, per theatre. None when the theatre has no reading (no thresholds).
    They come from the unrounded thresholds the score and the level use (the engine's "lines", the page data's "ln"), rounded only
    here, to 2 places; data from before that falls back to the thresholds as stored (rounded to 3 places).
    Added November 2026, optional: an app without it draws Watch at 50 and Critical at 90 and no Elevated line."""
    ln = v.get("ln")
    if ln and len(ln) == 3:
        return {k: round(x, 2) for k, x in zip(LINES, ln)}
    th = v.get("th")
    if not th or len(th) != 3:
        return None
    import engine
    return {k: round(engine.logistic_score(z, th), 2) for k, z in zip(LINES, th)}


def _ctx(t, data=None):
    """-> (context line, month) for a theatre, or (None, None): its Now's line from its members (countrynow.theatre_now, which
    countrydata.write leaves in data["theatre_now"]), where a fresh config.CONTEXT entry is an override."""
    v = ((data or {}).get("theatre_now") or {}).get(t)
    if v:
        return v[0], v[1]
    v = (C.CONTEXT.get(t) or (None, None)) if hasattr(C, "CONTEXT") else (None, None)
    return v[0], v[1]


def now_tier(t, data=None):
    """The theatre's "Now" answer: "war", "strikes", "tension", or None. From its core members since 21 December 2026
    (countrynow.theatre_now, docs/ROLLUP_PLAN.md), a fresh config.CONTEXT entry overriding; config.CONTEXT alone where the
    country pages did not run (an old test or the demo without them). It says what is already happening, never a level."""
    v = ((data or {}).get("theatre_now") or {}).get(t)
    if v is None and (data or {}).get("theatre_now") is None:
        v = C.CONTEXT.get(t) if hasattr(C, "CONTEXT") else None
    tier = v[2] if v and len(v) > 2 else None
    return tier if tier in getattr(C, "NOW_TIERS", ()) else None


def now_by(t, data=None):
    """Who gave the theatre's Now: "hand" (a fresh config.CONTEXT entry) or "members" (the rule on its core countries' counts from
    UCDP and ACLED, countrynow.theatre_now). None with no Now."""
    if not now_tier(t, data):
        return None
    v = ((data or {}).get("theatre_now") or {}).get(t)
    return "members" if v and len(v) > 4 and v[4] == "members" else "hand"


TREND_DAYS = 30


def trend(data, t):
    """Added November 2026: the theatre's 0 to 100 reading for each of the last TREND_DAYS days, rebuilt from the group histories
    the build-up strips carry (dashboard.dom_strips: each day as engine.theatre_composite builds today, from every signal's own
    score history) with today's group weights and today's lines. [[day, reading or None]] oldest first. Display only: it gives the
    board its direction; no level, chance or record reads it. A day with fewer than two groups reading is None, as it is live."""
    import dashboard
    import engine
    v = data["theatres"][t]
    th = v.get("th")
    if not th or len(th) != 3:
        return []
    doms = v.get("doms") or {}
    end = dt.date.fromisoformat(data["strip_end"]) if data.get("strip_end") else dashboard._day(data["generated"])
    hist = {d: list((doms.get(d) or {}).get("h") or []) for d in C.DOMAINS}
    n = max((len(h) for h in hist.values()), default=0)
    if not n:
        return []
    out = []
    for k in range(max(0, n - TREND_DAYS), n):
        day = (end - dt.timedelta(days=n - 1 - k)).isoformat()
        vals, ws = [], []
        for d in C.DOMAINS:
            h = hist[d]
            j = k - (n - len(h))
            z = h[j] if 0 <= j < len(h) else None
            w = (doms.get(d) or {}).get("w")
            if z is not None and w:
                vals.append(z)
                ws.append(w)
        if len(vals) < 2:
            out.append([day, None])
            continue
        zc = (engine.mpi(vals, ws)[2] - 100) / 10
        out.append([day, round(engine.logistic_score(zc, th), 1)])
    return out


def change7(tr):
    """The reading's change over 7 days from a trend ([[day, reading]]): the latest reading minus the one 7 days before it, to one
    decimal, or None when either is missing."""
    by = {d: x for d, x in tr}
    if not tr or tr[-1][1] is None:
        return None
    last = dt.date.fromisoformat(tr[-1][0])
    prev = by.get((last - dt.timedelta(days=7)).isoformat())
    return None if prev is None else round(tr[-1][1] - prev, 1)


def shares(data, t):
    """Added November 2026: each group's share of the reading, in percent, from the engine's contributions (weight times the group's
    reading over the total weight of the groups that read). Only groups that push the reading up count; None when nothing does."""
    doms = data["theatres"][t].get("doms") or {}
    c = {GROUPS[d]: max(0.0, (doms.get(d) or {}).get("c") or 0.0) for d in GROUPS}
    tot = sum(c.values())
    return {k: round(100 * x / tot, 1) for k, x in c.items()} if tot > 0 else None


def _pts(data, sid):
    s = next((x for x in data["series"] if x["id"] == sid), None)
    return s, [(p[0], p[1]) for p in (s.get("pts") if s else None) or [] if isinstance(p[1], (int, float))]


def _usual(pts, skip=7, days=365):
    """The usual level of a daily series: the median and the 10th and 90th percentiles of the year before its last `skip` points."""
    if len(pts) < skip + 20:
        return None
    end = dt.date.fromisoformat(pts[-1][0][:10])
    old = sorted(v for d, v in pts[:-skip] if (end - dt.date.fromisoformat(d[:10])).days <= days)
    if len(old) < 20:
        return None
    q = lambda f: old[min(len(old) - 1, int(f * len(old)))]
    return {"median": round(q(.5), 2), "low": round(q(.1), 2), "high": round(q(.9), 2), "days": len(old)}


def _fmt(x):
    return f"{x:.0f}" if abs(x) >= 10 else f"{x:.1f}".rstrip("0").rstrip(".")


def _near(data, lids):
    """How many attacks on ships UKMTO's official list has in these sea lanes in the last 7 days (data["ship_attacks"], run.py)."""
    import lanes
    shapes, since = lanes.load_shapes(), (dt.date.fromisoformat(data["generated"][:10]) - dt.timedelta(days=6)).isoformat()
    return sum(1 for a in data.get("ship_attacks") or [] if a["day"] >= since and lanes.lane_at(a["lat"], a["lon"], shapes, lids))


def _ships(r):
    return f"{r:.0f}" if r >= 1 else _fmt(r)


def question(data, t):
    """Added November 2026: the question a theatre's page opens with (config.QUESTIONS) and a one-line answer from the first of its
    series that has data. "flow": the last 7 days' mean against the strait's normal traffic (lanes.flow; lanes.normal, never a usual learned
    from the crisis itself), what any other source counts, and the attacks on ships UKMTO lists nearby in those days; "count": the latest
    7-day count. The words follow fixed cut-offs, so the same numbers always read the same way. None when no series answers."""
    q = getattr(C, "QUESTIONS", {}).get(t)
    if not q:
        return None
    text, ids, how = q[:3]
    if how == "flow":
        import lanes
        f = lanes.flow(lambda sid: _pts(data, sid)[1], q[3], data["generated"][:10])
        if not f:
            return None
        s, r, norm, hit = _pts(data, f["series"])[0], f["value"], f["norm"], _near(data, q[4])
        k = r / norm[0]
        word = ("Barely." if k < .25 else "Partly." if k < .75 else "Yes, but ships were attacked there this week." if hit else
                "Yes, much as usual." if k < 1.25 else "Yes, busier than usual.")
        others = "".join(f", or {_ships(x['value'])} by {x['by']}'s count" for x in f["also"])
        say = f"About {_ships(r)} ships a day in the week to {lead.human(f['last'][:10])} ({f['by']}){others}, against about {_fmt(norm[0])} in {norm[1] or 'its best year'}" + (
            f", and {hit} attack{'' if hit == 1 else 's'} on ships nearby reported to the UK Navy this week." if hit else ".")
        return {"series": f["series"], "label": s["l"], "url": s.get("url", ""), "last": f["last"], "q": text, "word": word, "say": say, "value": r,
                "attacks": hit, "by": f["by"], "also": f["also"], "usual": {"median": norm[0], "low": None, "high": None, "days": None, "of": norm[1]}}
    for sid in ids:
        s, pts = _pts(data, sid)
        if not s or len(pts) < 8:
            continue
        u = _usual(pts)
        src = {"series": sid, "label": s["l"], "url": s.get("url", ""), "last": pts[-1][0]}
        last = pts[-1][1]
        word = "No." if last == 0 else "Yes."
        say = (f"{_fmt(last)} in the last 7 days" + (f", against a usual {_fmt(u['median'])}." if u else ".")) if last else \
              ("None in the last 7 days" + (f", against a usual {_fmt(u['median'])}." if u else "."))
        return dict(src, q=text, word=word, say=say, value=last, usual=u)
    return None


# The Situation panel's context numbers: series id prefix -> (source, licence or terms). Shown on the theatre's Overview with their
# usual level and their source. None of them is in the reading: most are new families (catalog.NOT_TESTED), the rest are actions.
SITUATION = (
    ("hormuz_", "hormuz.now", "CC BY 4.0"),
    ("portwatch_", "IMF PortWatch", "IMF terms of use"),
    ("geoconf_", "GeoConfirmed", "Terms being confirmed"),
    ("aisday_sanctioned_", "OFAC SDN list and AIS", "OFAC: US government work, public domain"),
    ("flights_sanc_", "OFAC SDN list and adsb.lol", "OFAC: public domain; adsb.lol: ODbL"),
    ("tzeva_", "Tzeva Adom", "Public alerts"),
    ("uaair_", "alerts.in.ua", "Public alerts"),
    ("state_", "US State Department", "US government work, public domain"),
    ("ca_", "Government of Canada", "Open Government Licence, Canada"),
)
SITUATION_SKIP = ("state_dep_", "state_main_", "state_od_")


def situation(data, t):
    """Added November 2026: [{id, label, short, value, last, change7, usual, source, licence, url, untested}] for the theatre's context
    numbers (SITUATION), in that order. A series with no points yet is left out, so a card appears with its first data."""
    out = []
    for pre, src, lic in SITUATION:
        for s in data["series"]:
            if s["t"] != t or not s["id"].startswith(pre) or s["id"].startswith(SITUATION_SKIP):
                continue
            _, pts = _pts(data, s["id"])
            if not pts:
                continue
            by = dict(pts)
            last_d = dt.date.fromisoformat(pts[-1][0][:10]) if len(pts[-1][0]) >= 10 else None
            prev = by.get((last_d - dt.timedelta(days=7)).isoformat()) if last_d else None
            out.append({"id": s["id"], "label": s["l"], "short": re.sub(r"\s*\([^)]*\)\s*$", "", s["l"]), "value": round(pts[-1][1], 2), "last": pts[-1][0],
                        "change7": None if prev is None else round(pts[-1][1] - prev, 2), "usual": _usual(pts),
                        "source": src, "licence": lic, "url": s.get("url", ""), "untested": bool(s.get("ut"))})
    return out


FEED_DAYS = 30    # the strip under the map shows 30 days; the bell, the last 7


def _num(m):
    return f"{round(float(m.group()), 1):g}"


def _fire_items(data, since):
    """Unusual fires, one item per theatre and day: the live map for the days it covers, the 21-day cluster cache
    (history/cache/fire_anoms.csv, read with the imagery review) for the days before."""
    import firecls
    import store
    fires = (data.get("map") or {}).get("fires") or []
    first = min((f["d"] for f in fires if f.get("d")), default="9999")
    by = {}
    for f in fires:
        if f.get("c") in firecls.ANOMALY and f.get("d", "") >= since:
            by.setdefault((f.get("th", ""), f["d"]), []).append((f.get("p") or 0, f.get("site", "")))
    rev = firecls.load_review()
    for r in store.cache_rows(firecls.ANOMS):
        if len(r) != 9 or r[0] == "cid":
            continue
        day, c, rv = r[4][:10], r[8], rev.get(r[0]) or {}
        if not since <= day < first or c not in firecls.ANOMALY:
            continue
        v, lc = rv.get("verdict"), rv.get("lc")
        if (v == "scar" and lc == "cropland") or (lc == "water" and v in ("none", "unclear")) or (v == "none" and c == "anom" and int(r[7]) - 10 < firecls.ANOM_AT):
            continue     # the satellite image explained it (burnt field, flare on water) or took it below the anomaly bar
        by.setdefault((r[1], day), []).append((float(r[6] or 0), ""))
    out = []
    for (t, d), L in by.items():
        mw, site = max(L)
        site = site or next((x for _, x in L if x), "")
        title = (("Heat " + (f"near {site}" if site else "with no usual source")) if len(L) == 1
                 else f"{len(L)} unusual fires" + (f", one near {site}" if site else ""))
        out.append({"date": d, "kind": "fire", "theatre": t, "title": title, "detail": f"Strongest {round(mw)} MW, NASA VIIRS",
                    "to": {"view": "theatre", "id": t, "tab": "ground"}})
    return out


def feed(data):
    """What happened on each of the last FEED_DAYS days, newest first: timing tells fired, US and UK travel steps, CrisisWatch
    ratings and strike waves (data["hist"], built from the hash-chained records), base changes on satellite radar (every pass
    replayed), unusual fires (one item per theatre and day) and CrisisWatch alerts. Added December 2026: the open official
    alerts (GDACS, USGS, WHO, IODA) from countrydata.alert_feed, kind "alert", which name a place ("where") and a hazard."""
    day = data["generated"][:10]
    since = (dt.date.fromisoformat(day) - dt.timedelta(days=FEED_DAYS - 1)).isoformat()
    out, seen = [], set()

    def add(item):
        key = (item["date"][:10], item["theatre"], item["kind"], item["title"], item.get("where", ""))
        if item["date"][:10] >= since and key not in seen:
            seen.add(key)
            out.append(item)
    import theatrefrommembers as TFM
    since_sums = getattr(C, "THEATRE_SUMS_SINCE", None)
    if TFM.on() and since_sums and since_sums <= day:   # K9: one routine item on the switch day, so the method change is said once
        add({"date": since_sums, "kind": "method", "theatre": "global", "title": "Levels now show each country's own risk of escalation",
             "detail": "Kestrel changed how it sets levels on this day, so moves the change itself made are left out of this list",
             "to": {"view": "guide"}})
    for t, v in data["theatres"].items():
        for x in v.get("tells") or []:
            if x.get("on") and x.get("date") and not (x.get("rolled") and since_sums and (x["date"] < since_sums or TFM.quiet(x["date"]))):
                rec, own = x.get("rec") or {}, x.get("place_rec") or {}
                detail = (f"Tripwire. An event followed {own.get('hits') or 0} of {own['episodes']} past firings at its places"
                          if x.get("rec_of") == "places" and own.get("episodes")
                          else f"Tripwire. Fired before {rec['caught']} of {rec['events']} past events" if rec.get("events")
                          else "Tripwire. New, no history to test yet")
                at = x.get("place")      # the place that set it off, for the event it belongs to (feedgroups)
                add({"date": x["date"], "kind": "tell", "theatre": t, "title": x["n"], "detail": detail, "to": {"view": "theatre", "id": t},
                     **({"_place": (placechanges.VIEW[at["kind"]], at["id"])} if at else {})})
    for t, h in (data.get("hist") or {}).items():
        if t not in data["theatres"] or t == "global":
            continue
        for i in h.get("items") or []:
            d, k, text = i[0] + ("-01" if len(i[0]) == 7 else ""), i[1], i[2]
            to = {"view": "theatre", "id": t}
            if k == "tell":
                add({"date": d, "kind": "tell", "theatre": t, "title": text, "detail": "Tripwire", "to": to})
            elif k == "wave":
                add({"date": d, "kind": "tell", "theatre": t, "title": "Strike wave", "detail": text.split(": ", 1)[-1].capitalize(), "to": to})
            elif k == "advisory":
                head, _, rest = text.partition(": ")
                add({"date": d, "kind": "official", "theatre": t, "title": head, "detail": re.sub(r"\d+\.\d+", _num, rest).capitalize() + ". US State Department", "to": to})
            elif k == "advice":
                add({"date": d, "kind": "official", "theatre": t, "title": text, "detail": "UK Foreign Office", "to": to})
            elif k == "rating" and d[:7] >= since[:7]:
                add({"date": d, "kind": "official", "theatre": t, "title": text, "detail": "Crisis Group, monthly", "to": to})
    m = data.get("map") or {}
    # basewatch's own words (STATE_WHY): radar counts bright objects; whether they are aircraft, ships or vehicles is a guess
    words = {"out": "far fewer bright objects than usual", "in": "far more bright objects than usual", "changed": "one pass differed"}
    for b in m.get("bases") or []:
        name = b["n"].split(",")[0]
        to = {"view": "base", "id": b["id"]}
        last = b.get("last") or ""
        if b.get("st") in words:
            add({"date": last, "kind": "base", "theatre": b.get("th", ""), "title": f"{name}: {words[b['st']]}",
                 "detail": "Satellite radar, one pass" if b["st"] == "changed" else "Satellite radar, two passes", "to": to})
        for d, st in b.get("ev") or []:
            near = last and b.get("st") in words and abs((dt.date.fromisoformat(d) - dt.date.fromisoformat(last[:10])).days) <= 1
            if st in words and not near:
                add({"date": d, "kind": "base", "theatre": b.get("th", ""), "title": f"{name}: {words[st]}",
                     "detail": "Satellite radar, one pass" if st == "changed" else "Satellite radar, two passes", "to": to})
    for f in _fire_items(data, since):
        add(f)
    for t, v in data["theatres"].items():
        for o in v.get("official") or []:
            if o["n"].startswith("CrisisWatch") and re.search(r"alert|deteriorated", o["v"]):
                d = o["d"] + ("-01" if len(o["d"]) == 7 else "")
                if not any(x["theatre"] == t and x["title"].startswith("CrisisWatch") and x["date"][:7] == d[:7] for x in out):
                    add({"date": d, "kind": "official", "theatre": t, "title": f"CrisisWatch: {o['v']}", "detail": "Crisis Group, monthly", "to": {"view": "theatre", "id": t}})
    for t in data["theatres"]:
        if t == "global":
            continue
        for item in _safe("level changes", level_items, data, t) or []:
            add(item)
    for item in _safe("ship attacks", attack_items, data) or []:
        add(item)
    for item in data.get("alert_feed") or []:   # official alerts (countrydata.alert_feed), when the country pages were built first
        add(item)
    for item in data.get("place_feed") or []:   # from K8: what changed for countries, lanes and sites, and a theatre's Now (files())
        add(item)
    for f in out:
        f["tier"] = f.get("tier") or tier(f)   # a place change (placechanges.feed_items) brings its own
    # newest day first; within a day the key items first, in the order a reader would want them (FEED_ORDER)
    out.sort(key=lambda f: (f["tier"] != "key", FEED_ORDER.index(f["kind"]) if f["kind"] in FEED_ORDER else len(FEED_ORDER)))
    return sorted(out, key=lambda f: f["date"][:10], reverse=True)


FEED_ORDER = ("attack", "tell", "official", "alert", "place", "level", "base", "method", "fire")


def attack_items(data):
    """What changed's ship attacks: one key item per sea lane and day from UKMTO's official list (data["ship_attacks"], run.py),
    linked to the lane. An attack outside every lane links to its theatre and has the list's own words for the sea; one in neither (a
    misplaced point) is left out."""
    import lanes
    import osint
    tm, shapes, by = _theatre_map(), lanes.load_shapes(), {}
    for a in data.get("ship_attacks") or []:
        lid, th = lanes.lane_at(a["lat"], a["lon"], shapes), osint.theatre_at(a["lat"], a["lon"])
        th = th if th in data["theatres"] and th != "global" else ""
        if lid or th:
            by.setdefault((a["day"], lid, th), []).append(a)
    out = []
    for (day, lid, th), xs in by.items():
        n = len(xs)
        said = next((re.sub("^the ", "", x["where"]) for x in xs if x.get("where")), None)
        sea = tm["lanes"][lid]["name"] if lid else said or data["theatres"][th]["name"]
        out.append({"date": day, "kind": "attack", "theatre": th, "where": sea[0].upper() + sea[1:],
                    "title": "Ship attacked" if n == 1 else f"{n} ships attacked",
                    "detail": f"Reported to UKMTO, the UK Navy's shipping office, as incident{'' if n == 1 else 's'} {', '.join(sorted(x['n'] for x in xs))}",
                    "to": {"view": "lane", "id": lid} if lid else {"view": "theatre", "id": th}, "tier": "key"})
    return out


RANK = {"Normal": 0, "Watch": 1, "Elevated": 2, "Critical": 3}
ALERT_KEY = ("Red", "PAGER red", "PAGER orange")   # an official alert's levels that are key (tier): the authority's own top ones
WORD = {"Normal": "Steady"}


def level_items(data, t):
    """Added November 2026: a feed item for each day the level changed, from the levels kept for the last FEED_DAYS days
    (day_levels: each day's first run, only days the model was off). A gap in the kept days is not read as a change."""
    import theatrefrommembers as TFM
    out, prev = [], None
    for d, lv in day_levels(data, t):
        what, said = ("Early warning", warning.WORD) if C.THEATRE_WARNING and d >= C.THEATRE_WARNING_SINCE else ("Level", WORD)
        if prev and lv != prev[1] and lv in RANK and prev[1] in RANK and not TFM.quiet(d) and not placechanges._warning_quiet(("theatre", t), d) and \
                (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev[0])).days == 1:
            up = RANK[lv] > RANK[prev[1]]
            out.append({"date": d, "kind": "level", "theatre": t, "title": f"{what} {'rose' if up else 'fell'} to {said.get(lv, lv)}",
                        "detail": f"From {said.get(prev[1], prev[1])}, at the day's first run", "to": {"view": "theatre", "id": t}})
        prev = (d, lv)
    return out


def tier(f):
    """Added November 2026: "key" for the few changes worth a notification (a tripwire or strike wave, a level change, a
    base that differed on two radar passes, a government raising its advice or ordering departures, a CrisisWatch alert), "routine"
    for the rest (heat, a single pass, advice rewritten, monthly ratings). The bell counts key items only. Added December 2026: an
    official alert is key only at the authority's own top level (ALERT_KEY: a GDACS Red alert, a USGS PAGER red or orange
    estimate), a few a year; Orange GDACS events, smaller quakes, WHO notices and outages are routine."""
    k, title, detail = f["kind"], f["title"], f.get("detail", "")
    if k in ("tell", "level"):
        return "key"
    if k == "alert":
        return "key" if f.get("level") in ALERT_KEY else "routine"
    if k == "base":
        return "key" if "two passes" in detail else "routine"
    if k == "official":
        if title.startswith("US travel advisories raised"):
            return "key"
        if title.startswith("US ordered or authorised departures"):
            n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", title)]
            return "key" if len(n) >= 2 and n[1] > n[0] else "routine"
        if title.startswith("CrisisWatch") and re.search(r"alert", title, re.I):
            return "key"
    return "routine"


def _replay_since(data):
    return (dt.date.fromisoformat(data["generated"][:10]) - dt.timedelta(days=FEED_DAYS - 1)).isoformat()


def _iso_day(x):
    """A whole ISO date string, or None."""
    try:
        return dt.date.fromisoformat(x).isoformat() if isinstance(x, str) and len(x) == 10 else None
    except ValueError:
        return None


def day_levels(data, t):
    """day_levels_kept, and from config.LEVEL_CHANCE_SINCE on the level each day's first run showed as history/places/ kept it
    (data["shown_levels"], placechanges.shown_levels): the forward record then holds the reading's level, which no page showed."""
    since = getattr(C, "LEVEL_CHANCE_SINCE", None)
    out = day_levels_kept(data, t)
    if not since or data.get("demo"):
        return out
    kept = (data.get("shown_levels") or {}).get(t) or {}
    first = _replay_since(data)
    return [x for x in out if x[0] < since] + sorted([d, lv] for d, lv in kept.items() if d >= max(since, first) and lv)


def day_levels_kept(data, t):
    """Added November 2026, for replaying the last FEED_DAYS days on Watch: [[day, level]] oldest first, the level the page showed at
    each day's first run (dashboard.hist_json "levels", from the hash-chained forward record). Only days the model was off are
    there, so a missing day is one whose level was not kept, never a quiet one. A malformed row is left out, not the list."""
    since, out = _replay_since(data), []
    for r in ((data.get("hist") or {}).get(t) or {}).get("levels") or []:
        d = _iso_day(r[0]) if isinstance(r, (list, tuple)) and len(r) == 2 else None
        if not d or not isinstance(r[1], str) or not r[1]:
            print(f"::warning title=Replay levels::skipped a level row that is not [day, level]: {str(r)[:120]}", flush=True)
            continue
        if d >= since:
            out.append([d, r[1]])
    return sorted(out)


def day_wires(data, t):
    """Added November 2026, for replaying the last FEED_DAYS days on Watch: [[day, [tripwire ids]]] oldest first, the tripwires lit
    at each day's first run (dashboard.hist_json "lit", from the hash-chained forward tells record, the same way day_levels reads
    the level). A day the record has no rows for is missing, so the app says it was not kept; an empty list is a day with nothing
    lit. A malformed row is left out, not the list."""
    since, out = _replay_since(data), {}
    for r in ((data.get("hist") or {}).get(t) or {}).get("lit") or []:
        d = _iso_day(r[0]) if isinstance(r, (list, tuple)) and len(r) == 2 else None
        if not d or not isinstance(r[1], list):
            print(f"::warning title=Replay tripwires::skipped a row that is not [day, [ids]]: {str(r)[:120]}", flush=True)
            continue
        if d >= since:
            out[d] = [k for k in r[1] if isinstance(k, str) and k]
    return [[d, out[d]] for d in sorted(out)]


def replay_keep(data):
    """Added November 2026: what the replay on Watch needs beside the per-theatre rows. heatFrom: the first day the feed can hold
    unusual fires (the cluster cache keeps firecls.KEEP_DAYS days; the live map covers less), so a replayed day before it says heat
    was not kept, not that there was none. Every other lane reaches back the whole FEED_DAYS: official steps come from the 90-day
    history, base changes from about 60 radar passes. tripwires: id to name, for the lit ids in day_wires."""
    import firecls
    import tells
    day = dt.date.fromisoformat(data["generated"][:10])
    return {"heatFrom": (day - dt.timedelta(days=firecls.KEEP_DAYS)).isoformat(), "tripwires": {x["id"]: x["name"] for x in tells.TELLS}}


def _strong(data, t):
    """The theatre's signals that are far from usual today."""
    return [s for s in _scored(data["series"], t) if abs(s["z"]) >= 3]


def strong_kinds(data, order):
    """How many of the signals far from usual are of each kind, the most first; a kind with none is left out. Added December 2026."""
    n = Counter(GROUPS.get(s["d"], s["d"]) for t in order for s in _strong(data, t))
    return dict(n.most_common())


def brief(data):
    head, counts = share.summary(data)
    reg = _region_of(data)
    twins = _pairs()
    order = [t for t in data.get("order", data["theatres"]) if t in data["theatres"] and t != "global"]
    ths = []
    for t in order:
        v = data["theatres"][t]
        ctx, ctxd = _ctx(t, data)
        ths.append({"id": t, "name": v["name"], "region": reg[t]["id"] if t in reg else "", "level": v["level"] or None, "score": v.get("score"),
                    "standingRisk": v.get("xu"), "tellsOn": sum(1 for x in v.get("tells") or [] if x.get("on")), "tellsTotal": len(v.get("tells") or []),
                    "tellsLit": [x["id"] for x in v.get("tells") or [] if x.get("on") and x.get("id")],
                    "strong": len(_strong(data, t)), "context": ctx, "contextChecked": ctxd,
                    "spillover": t in (data.get("spill") or {}), "parents": (data.get("spill") or {}).get(t, []), "center": _box_center(t),
                    "groups": {k: g["z"] for k, g in _groups(data, t).items()}, "lines": lines(v), "levels": _safe("levels", day_levels, data, t) or [],
                    "wires": _safe("wires", day_wires, data, t) or [], "now": now_tier(t, data), "nowBy": now_by(t, data)})
        tr = _safe("trend", trend, data, t) or []
        ths[-1].update(trend=[x[1] for x in tr], trendEnd=tr[-1][0] if tr else None, change7=change7(tr))
        if v.get("lf"):   # the level is the countries' roll-up (theatrelife.rollup_chance); the reading keeps its own level beside it
            ths[-1].update(levelFrom=v["lf"], rollup=v.get("ru"), ownLevel=v.get("lvo"))
        ml = _safe("member levels", member_levels, data, t)
        if ml:
            ths[-1]["memberLevels"] = ml
        w = (data.get("warnings") or {}).get(t)
        if w:
            ths[-1]["warning"] = warning_row(w, counts=True)
        if t in twins:
            ths[-1]["country"] = twins[t]
        ths[-1].update(_months(data, t, BRIEF_MONTHS, to=False))
    mo = data.get("model") or {}
    g = data.get("global") or {}
    return _head("brief", data["generated"], demo=bool(data.get("demo")), eventsThrough=(data.get("events") or {}).get("through", ""),
                 headline=head, counts=dict(counts, strong=sum(x["strong"] for x in ths), strongKinds=strong_kinds(data, order), basesWatched=len((data.get("map") or {}).get("bases") or [])), **{"global": {"level": g.get("level"), "score": g.get("score"), "lead": g.get("lead")}},
                 regions=[{"id": r["id"], "name": r["name"], "theatres": r["kids"], "level": r["level"], "lead": r.get("lead")} for r in data.get("regions") or []],
                 theatres=ths, **({"monthsTo": data["attack_months"]["to"]} if data.get("attack_months") else {}), **({"newer": _safe("newer theatres", newer, data) or [], "warningSince": C.THEATRE_WARNING_SINCE} if data.get("warnings") else {}),
                 countries=_safe("country levels", share.country_levels, data), feed=feedgroups.stamp(feed(data)[:400]),
                 changes=(data.get("place_changes") or [])[:placechanges.WORLD_MAX], places={"watch": data.get("place_watch") or [], "colour": level_colour()},
                 model={"version": mo.get("v"), "fitted": mo.get("fitted"), "active": bool(mo.get("active")), "gates": mo.get("gates")},
                 health=_safe("health", health, data), replay=_safe("replay", replay_keep, data))


BRIEF_MONTHS, PLACE_MONTHS = 18, 25      # attacks a month in the lists' small charts, and on a place's own page (two years and this month)


def _months(data, t, n, to=True, tm=None):
    """{"months", "monthsTo"}: attacks a month over a theatre's core countries (countryacled.last_months), or {} where none are counted."""
    core = ((tm or _theatre_map())["theatres"].get(t) or {}).get("core") or []
    row = countryacled.last_months(data.get("attack_months"), core, n)
    return row if to or not row else {"months": row["months"]}


def _why(data, t):
    """{"why"}: what the first card of a theatre's page says about its next four weeks (lead.warned_why), or {}."""
    w = (data.get("warnings") or {}).get(t)
    return {"why": lead.warned_why(w, now_tier(t, data))} if w else {}


def _pairs():
    """{theatre: country id} for the theatres that share their country's page (theatres.pairs)."""
    import theatres as TH
    return {t: iso3.lower() for t, iso3 in TH.pairs(_theatre_map()).items()}


def warning_row(w, counts=False):
    """A theatre's early warning as the board and the lists read it: its state, the stronger sign's chance, which sign it is, in words
    where a market names the attack (coming, or one that just landed), and since when. counts: also the attacks in the last four weeks
    counted, the usual four and the day they run to, for the brief's own rows."""
    m, a = warning.top(w.get("markets")), w.get("attacks") or {}
    what = m["what"] if m and w["by"] == "markets" else w["hit"]["what"] if w["by"] == "hit" else None
    return {"state": w["state"], "p": w["p"], "by": w["by"], "what": what, "since": w.get("since"),
            **({k: a[k] for k in ("last4", "usual4", "to") if a.get(k) is not None} if counts else {})}


def warning_record(path=None):
    """What past warnings came to (docs/WARNING.md), for the attack counts in use, or None: {"from", "to", "flareups", "warned", ...}."""
    import flareup
    r = (flareup.load(path) or {}).get("record")
    out = r and {k: {"from": r["from"], "to": r["to"], **r[k]} for k in ("UCDP", "ACLED") if k in r}
    try:     # ACLED's own test, sent with its counts, in place of the stand-in made from UCDP's
        with open(warning.ACLED, encoding="utf-8") as f:
            out["ACLED"] = json.load(f)["record"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return out


def warning_full(data, t):
    """A theatre's early warning as its own page reads it: both signs, and what past warnings from the same counts came to."""
    w = data["warnings"][t]
    return dict(w, record=(_safe("warning record", warning_record) or {}).get((w.get("attacks") or {}).get("source") or "UCDP"))


def newer(data):
    """The theatres with no labelled history (theatres.json status), which have an early warning but no reading of their signals: the
    board lists them with the rest. One with no warning today is left out."""
    import theatres as TH
    out, land, twins = [], TH.countries(), _pairs()
    for t, m in _theatre_map()["theatres"].items():
        w = (data.get("warnings") or {}).get(t)
        if not w or not m.get("status"):
            continue
        row = {"id": t, "name": m["name"], "region": C.NEW_REGION.get(t) or REGION_OF.get(land[m["core"][0]]["continent"], ""),
               "level": warning.LEVEL[w["state"]], "levelFrom": "warning", "warning": {**warning_full(data, t), **warning_row(w, counts=True)}, "now": now_tier(t, data), "center": _box_center(t) or _mean_ll([_capital(land[c]) for c in m["core"]]),
               **_months(data, t, BRIEF_MONTHS, to=False)}
        ml = _safe("member levels", member_levels, data, t)
        if ml:
            row["memberLevels"] = ml
        if t in twins:
            row["country"] = twins[t]
        out.append(row)
    return out


def newer_theatre(data, row, tm=None):
    """theatres/<id>.json for a theatre with no labelled history (a row of newer), so its page is built like every other: its early
    warning, what is happening now, its members, lanes and sites, and the labelled events that touch it. It has no signals of its own
    yet, so there is no score, no tripwire and no group; its page shows its countries' instead."""
    import theatres as TH
    t, tm = row["id"], tm or _theatre_map()
    ctx, ctxd = _ctx(t, data)
    regions = {r["id"]: r["name"] for r in data.get("regions") or []}
    kept = {k: row[k] for k in ("level", "levelFrom", "warning", "now", "center", "memberLevels", "country") if k in row}
    return _head("theatre", data["generated"], id=t, name=row["name"], region=regions.get(row["region"], ""), **kept, newer=True,
                 view=_view(t, tm), **_why(data, t), **_months(data, t, PLACE_MONTHS, tm=tm),
                 status=tm["theatres"][t].get("status"), score=None, signals={"scored": 0, "total": 0, "strong": 0}, context=ctx, contextChecked=ctxd,
                 nowBy=now_by(t, data), tells=[], groups={}, official=[], history=[], items=[], countries=[],
                 events=[{"date": e["date"], "kind": e["type"], "text": e["description"]} for e in TH.scope() if TH.touches(e, t, tm)][-60:],
                 **(_safe("members", theatre_places, data, t, tm) or {}))


REGION_OF = {"AF": "africa_r", "AS": "southasia_r", "OC": "eastasia_r", "EU": "europe_r", "NA": "americas_r", "SA": "americas_r"}     # countries.csv's continents


def member_levels(data, t, tm=None):
    """How many of a theatre's core countries stand at each level (theatrelife.member_levels), or None while no country level is shown."""
    index = data.get("country_index") or []
    m = (tm or _theatre_map())["theatres"].get(t)
    if not m or not any("level" in c for c in index):
        return None
    return theatrelife.member_levels(m["core"], {c["id"].upper(): c.get("level") for c in index})


def theatre(data, t):
    v = data["theatres"][t]
    reg = _region_of(data)
    ctx, ctxd = _ctx(t, data)
    ev = (data.get("events") or {}).get("list") or []
    hist = (data.get("hist") or {}).get(t) or {}
    sc = _scored(data["series"], t)
    ml = _safe("member levels", member_levels, data, t)
    return _head("theatre", data["generated"], id=t, name=v["name"], region=reg[t]["name"] if t in reg else "", level=v["level"] or None, score=v.get("score"),
                 signals={"scored": len(sc), "total": sum(1 for s in data["series"] if s["t"] == t), "strong": len(_strong(data, t))},
                 **({"levelFrom": v["lf"], "rollup": v.get("ru"), "ownLevel": v.get("lvo")} if v.get("lf") else {}),
                 **({"memberLevels": ml} if ml else {}),
                 **({"country": _pairs()[t]} if t in _pairs() else {}),
                 **({"warning": warning_full(data, t)} if t in (data.get("warnings") or {}) else {}),
                 **_why(data, t), **_months(data, t, PLACE_MONTHS),
                 lines=lines(v), standingRisk=v.get("xu"), chance={"p": v.get("p"), "lo": v.get("plo"), "hi": v.get("phi"), "usual": v.get("pb"), "change": v.get("pd")},
                 confidence=v.get("confl"), context=ctx, contextChecked=ctxd, spillover=t in (data.get("spill") or {}),
                 parents=(data.get("spill") or {}).get(t, []), center=_box_center(t), view=_view(t), countries=C.THEATRES.get(t, {}).get("countries", []),
                 tells=theatre_tells(data, t),
                 groups=_groups(data, t, top=6),
                 **({"tripwires_places": data["tells_places"][t]} if t in (data.get("tells_places") or {}) else {}),
                 official=[{"name": o["n"], "id": o["id"], "date": o["d"], "value": o["v"]} for o in v.get("official") or []],
                 history=hist.get("risk") or [],
                 items=[{"date": i[0], "kind": i[1], "text": i[2], "signal": i[3] if len(i) > 3 else ""} for i in hist.get("items") or []],
                 aircraft48h=(data.get("adsb") or {}).get(t, {}),
                 events=[{"date": e[0], "kind": e[3], "text": e[4]} for e in ev if t in (e[1], e[2])][-60:],
                 activity=v.get("act"), now=now_tier(t, data), nowBy=now_by(t, data), trend=_safe("trend", trend, data, t) or [], shares=_safe("shares", shares, data, t),
                 question=_safe("question", question, data, t), situation=_safe("situation", situation, data, t) or [],
                 **(_safe("members", theatre_places, data, t) or {}))


def theatre_tells(data, t):
    """A theatre's tripwire lamps. From K9 a tripwire the roll-up reads (tells.apply_rollup) carries `place` and `line`, the
    member, lane or site that set it off, and the roll-up's own record as `placeRecord` (`recordOf` "places"), or `recordOf`
    "box" where the roll-up has none yet. `record` stays the box rule's, summed over every theatre and the same in every file."""
    out = []
    for x in data["theatres"][t].get("tells") or []:
        row = {"id": x.get("id", ""), "name": x["n"], "short": _TELL_SHORT.get(x.get("id", "")), "on": bool(x.get("on")), "date": x.get("date"),
               "says": x.get("says", ""), "cases": x.get("cases", ""), "record": x.get("rec")}
        if x.get("place"):
            row.update(place=x["place"], line=x.get("line"))
        if x.get("rec_of"):
            row["recordOf"] = x["rec_of"]
        if x.get("place_rec"):
            row["placeRecord"] = x["place_rec"]
        out.append(row)
    return out


def theatre_places(data, t, tm=None, bases=None):
    """A theatre's places (section 5.5): members (core, then parties, then neighbours, each by name, with each country's level
    and reading only once shown, its Now and its tripwires on), lanes and sites (every site bases.json puts in the theatre, by
    name). {} when the country pages did not run, so the theatre file is as before."""
    index = data.get("country_index")
    if index is None:
        return {}
    tm = tm or _theatre_map()
    m = tm["theatres"].get(t)
    if not m:
        return {}
    by = {c["id"]: c for c in index}
    rows = data.get("tells_rows") or {}
    share_of = (data.get("member_shares") or {}).get(t) or {}
    members = []
    for role in ("core", "party", "spillover"):
        ms = []
        for iso3 in m[role]:
            c = by.get(iso3.lower())
            if not c:
                continue
            ms.append({"kind": "country", "id": c["id"], "name": c["name"], "role": ROLE[role], "level": c.get("level"), "score": c.get("score"),
                       "now": c.get("now"), "tw": sum(1 for r in rows.get(("country", c["id"]), []) if r.get("on"))})
            if role == "core" and iso3 in share_of:     # K9: the member's part of the theatre's reading
                ms[-1]["share"] = share_of[iso3]
        members += sorted(ms, key=lambda x: x["name"].casefold())
    lanes = [{"kind": "lane", "id": lid, "name": tm["lanes"][lid]["name"]} for lid in m.get("lanes", []) if lid in tm["lanes"]]
    sites = sorted(({"kind": "site", "id": b["id"], "name": b["name"]} for b in (_bases() if bases is None else bases) if t in (b.get("theatres") or [])),
                   key=lambda x: x["name"].casefold())
    return {"members": members, "lanes": lanes, "sites": sites}


RUNNING = ("civil_", "gnss_", "adsb_", "package_", "hormuz_silent_", "hormuz_waiting_")      # each day is the mean of its looks so far, so today's still moves
FLIGHT_DAYS = ("flights_", "bizjet_")                   # counted from the archive's whole days, unless one was read in part (flights.short_days)


def _part(sid, last, today, short):
    """{"part": 1} for a signal whose newest point covers only part of a day: a line leaves it out or draws it hatched."""
    return {"part": 1} if sid.startswith(RUNNING) and last[:10] == today or sid.startswith(FLIGHT_DAYS) and last[:10] in short else {}


def _short_days():
    import flights
    import store
    return flights.short_days(store.backfill(flights.DONE))


def signals(data):
    """Every signal, with its latest reading and a small chart. short: its name on its theatre's own page (shortnames.signals)."""
    cut, today = _safe("short flight days", _short_days) or (), data["generated"][:10]
    out, short = [], {i: x for t in {s["t"] for s in data["series"]} for i, x in _shorts(data, t).items()}
    for s in data["series"]:
        pts = s.get("pts") or []
        out.append({"id": s["id"], "label": s["l"], "short": short[s["id"]], "group": GROUPS.get(s["d"], s["d"]), "sub": s.get("s", ""), "theatre": s["t"], "z": s.get("z"),
                    "status": s["st"], "stale": s.get("stale", ""), "last": s.get("last", ""), "lagging": bool(s.get("lag")), "kind": s["kind"],
                    "why": s.get("why", ""), "url": s.get("url", ""), "event": s.get("tf"), "untested": bool(s.get("ut")),
                    "spark": [_r(p[1]) if isinstance(p[1], (int, float)) else None for p in pts[-40:]],
                    **_part(s["id"], s.get("last") or "", today, cut), **({"basis": s["basis"]} if s.get("basis") else {}), **({"replacedBy": s["rb"]} if s.get("rb") else {}),
                    **({"context": True} if s.get("cx") else {})})
    return _head("signals", data["generated"], groups={GROUPS[k]: C.GROUP_HELP.get(k, "") for k in GROUPS},
                 signals=out)


def _place_names():
    """Every name a label may add at its end: the theatres' and the countries'."""
    import theatres as TH
    tm = _theatre_map()
    return {theatre_name(t, tm) for t in tm["theatres"]} | {r["name"] for r in TH.countries().values()}


def buildup(data):
    """The build-up wall on the Signals page: the dates of the last STRIP_DAYS days (oldest first) and, per theatre, the five
    group histories theatres/<id>.json carries in groups.<group>.history (dashboard.dom_strips, display only), each aligned to
    those dates: a history shorter than the dates is padded with null at the start, a day with no reading stays null.
    Added November 2026, optional: the app goes without the wall when this file is missing."""
    import dashboard
    end = dt.date.fromisoformat(data["strip_end"]) if data.get("strip_end") else dashboard._day(data["generated"])
    n = dashboard.STRIP_DAYS
    dates = [(end - dt.timedelta(days=n - 1 - k)).isoformat() for k in range(n)]
    reg = _region_of(data)
    order = [t for t in data.get("order", data["theatres"]) if t in data["theatres"] and t != "global"]
    rows = []
    for t in order:
        th = data["theatres"][t]
        groups = {}
        for d, name in GROUPS.items():
            h = list(((th.get("doms") or {}).get(d) or {}).get("h") or [])[-n:]
            groups[name] = [None] * (n - len(h)) + h
        rows.append({"id": t, "name": th["name"], "region": reg[t]["id"] if t in reg else "", "groups": groups})
    return _head("buildup", data["generated"], dates=dates, theatres=rows)


def series(data, s):
    return _head("series", data["generated"], id=s["id"], points=s.get("pts") or [], zHistory=s.get("zh") or [])


def map_theatres(tm=None):
    """Every theatre's place on the map: its frame, its middle and its countries' map names, the ones with no labelled history too."""
    import theatres as TH
    tm, land = tm or _theatre_map(), TH.countries()
    out = {t: {"center": _box_center(t), "view": _view(t, tm), "countries": th.get("countries", [])} for t, th in C.THEATRES.items()}
    for t, m in tm["theatres"].items():
        if t not in out:
            core = [land[c] for c in m["core"]]
            out[t] = {"center": _box_center(t) or _mean_ll([_capital(r) for r in core]), "view": _view(t, tm), "countries": [r["map_name"] for r in core]}
    return out


def ships(data):
    """ships.json: every report on a ship in the last 90 days, newest first, where it happened and in UKMTO's own words. checked: the day its
    list last answered, or None, so a list that has gone quiet never reads as a calm sea."""
    return _head("ships", data["generated"], days=shipreports.DAYS, checked=data.get("ships_checked"), reports=shipreports.rows(data["ship_reports"]))


def live_map(data):
    m = data.get("map") or {}
    ll = _LL(m)
    keep = lambda x, *ks: {k: x.get(k) for k in ks if x.get(k) not in (None, "")}
    return _head(
        "map", data["generated"],
        theatres=map_theatres(),
        aircraft=[dict(ll=ll(a["xy"]), call=a.get("call", ""), **{"class": a.get("c", "")}, **keep(a, "t", "d", "r", "trk", "hex", "th", "o", "ct", "alt", "gs", "sq", "rt"),
                       emergency=bool(a.get("em"))) for a in m.get("mil") or []],
        squawks=[dict(ll=ll(a["xy"]), **keep(a, "sq", "mean", "why", "call", "hex", "t", "o", "ct", "alt", "trk", "th")) for a in m.get("sqk") or []],
        ships=[dict(ll=ll(s["xy"]), name=s.get("n", ""), **keep(s, "k", "loc", "g", "d", "tx", "u", "flag", "dest", "spd", "note", "th"),
                    **({"trail": [ll(p) for p in s["tr"]]} if s.get("tr") else {})) for s in m.get("ships") or []],
        # Added October 2026, optional (docs/FLIGHTS.md, docs/SHIPS.md): theatre airports, diversions and turnbacks (archive, a day
        # behind), dark-ship radar cells and loitering ships (Global Fishing Watch, about five days behind).
        airports=[{"ll": ll(a["xy"]), "icao": a["icao"], "name": a["n"], "theatre": a["th"], "date": a["d"], "departures": a["dep"], "usual": a["usual"],
                   "divertedAway": a["div_away"], "divertedIn": a["div_in"], "turnbacks": a["turnback"], "holds": a["hold"],
                   "bizjets": a["bizjet_dep"], "bizjetsOut": a["bizjet_out"]} for a in m.get("air") or []],
        diversions=[{"ll": ll(e["xy"]), "kind": e["k"], "call": e["call"], "type": e["type"], "from": e["from"], "planned": e["planned"],
                     "landed": e["landed"], "time": e["t"], "date": e["d"], "theatre": e["th"]} for e in m.get("div") or []],
        darkShips=[{"ll": ll(c["xy"]), "count": c["n"], "date": c["d"], "theatre": c["th"]} for c in m.get("dark") or []],
        loitering=[{"ll": ll(x["xy"]), "name": x["n"], "flag": x["flag"], "type": x["k"], "hours": x["h"], "start": x["d"], "theatre": x["th"]}
                   for x in m.get("loiter") or []],
        incidents=[dict(ll=ll(i["xy"]), **keep(i, "t", "d", "src", "u", "loc", "th", "tx")) for i in m.get("inc") or []],
        fires=[dict(ll=[f["ll"][1], f["ll"][0]], mw=f["p"], date=f["d"], time=f.get("ts", ""), **{"class": f.get("c", "")}, score=f.get("a", 0),
                    why=f.get("why", ""), site=f.get("site", ""), theatre=f.get("th", ""), night=f.get("dn") == "N", images=f.get("img")) for f in m.get("fires") or []],
        bases=[{"id": b["id"], "name": b["n"], "kind": b.get("k", ""), "side": b.get("side", ""), "theatres": b.get("ths", []), "state": b.get("st", ""),
                "z": b.get("z"), "last": b.get("last", ""), "ll": [b["ll"][1], b["ll"][0]], "why": b.get("why", ""), "radar": (b.get("pts") or [])[-30:],
                "thumb": (b.get("img") or {}).get("r") or (b.get("img") or {}).get("a") or "", **({"small": b["img"]["t"]} if (b.get("img") or {}).get("t") else {}), "part": b.get("mp", ""),
                "bounds": b.get("bb")} for b in m.get("bases") or []],
        warnings=[{"ll": ll(w["xy"]), "id": w.get("id", ""), "text": w.get("tx", ""), "issued": w.get("iss", ""), "theatre": w.get("th", "")} for w in m.get("nga") or []],
        conflictZones=[{"ll": ll(z["xy"]), "name": z.get("n", ""), "updated": z.get("u", ""), "theatre": z.get("th", "")} for z in m.get("czib") or []],
        cities=[{"ll": ll(c["xy"]), "name": c["n"], "theatre": c["t"]} for c in m.get("cities") or []],
        # gfw: whether the strait lies inside one of Global Fishing Watch's waters boxes, the only places the dark-ship and
        # loitering data cover (added November 2026; an app reading data without it treats the strait as not covered)
        chokepoints=[{"ll": ll(c["xy"]), "name": c["n"], "theatre": c["t"], "id": c.get("k", ""), "gfw": gfw_covers(c.get("k", ""), ll(c["xy"]))}
                     for c in m.get("choke") or []],
        hubs=[{"ll": ll(h["xy"]), "theatre": h["t"], "radiusNm": h.get("nm")} for h in m.get("hubs") or []],
        seas=[{"ll": ll(s["xy"]), "name": s["n"]} for s in m.get("seas") or []])


TINT = {"Watch": 1, "Elevated": 2, "Critical": 3}


def map_countries(index, tm=None):
    """What map/live.json says about countries (KESTREL_SPEC.md 5.8, 9). sight: ISO3 to poor or unknown, so the map hatches
    where Kestrel sees little. outlines: each theatre's core ISO3 codes, for its outline. tint: ISO3 to 1, 2 or 3 (Watch,
    Elevated, Critical) for each country whose level is shown and above Steady; written only once country levels are shown
    (countrydata adds level to a row only then), so while it is absent the map keeps today's rule, a theatre's level on its
    countries."""
    tm = tm or _theatre_map()
    out = {"sight": {c["id"].upper(): c["sees"] for c in index if c.get("sees") in ("poor", "unknown")},
           "outlines": [{"id": t, "members": list(m["core"])} for t, m in tm["theatres"].items() if m.get("core")]}
    if any("level" in c for c in index):
        out["tint"] = {c["id"].upper(): TINT[c["level"]] for c in index if c.get("level") in TINT}
        out["tintStyle"] = "fill" if level_colour() else "outline"   # docs/ROLLUP_PLAN.md: colour waits for skill
    return out


def level_colour():
    """Whether shown country levels are drawn in colour (countryreading.colour_on); an outline and a grey chip until then."""
    import countryreading
    return countryreading.colour_on()


def gfw_covers(key, lonlat):
    """True when a chokepoint (config.CHOKE_XY[key], else its [lon, lat]) lies inside a Global Fishing Watch waters box (gfw.BOX):
    only there does the map carry dark ships and loitering, so elsewhere a count of 0 means not covered, not calm."""
    import gfw
    lat, lon = C.CHOKE_XY[key][:2] if key in C.CHOKE_XY else (lonlat[1], lonlat[0])
    return any(la0 <= lat <= la1 and lo0 <= lon <= lo1 for la0, la1, lo0, lo1 in gfw.BOX.values())


def _pic(img, k):
    return {"src": img[k], "date": img.get(k + "d", "")} if img.get(k) else None


def base(data, b):
    """One base. images: the whole-site chips (radar and optical, latest and earlier pass), which cover bounds (west, south,
    east, north). parts: apron, harbour or ground, each
    with its own state, counts against the usual band, the last 30 passes [date, count, usual, low, high] and its marked radar chip."""
    img = b.get("img") or {}
    parts = [{"part": x["p"], "what": x.get("w", ""), "where": x.get("wh", ""), "state": x.get("st", ""), "z": x.get("z"), "dates": x.get("d", ""),
              "note": x.get("s", ""), "tested": bool(x.get("t")), "now": x.get("now"), "usual": x.get("u"), "low": x.get("lo"), "high": x.get("hi"),
              "history": x.get("h") or [],
              "marks": {"date": mk["d"], "before": mk["b"], "objects": mk["n"], "new": mk["new"], "gone": mk["gone"]} if (mk := x.get("mk")) else None,
              "images": {"marked": _pic(x.get("img") or {}, "m"), "before": _pic(x.get("img") or {}, "rb")}} for x in b.get("pr") or []]
    return _head("base", data["generated"], id=b["id"], name=b["n"], type=b.get("k", ""), side=b.get("side", ""), theatres=b.get("ths", []),
                 state=b.get("st", ""), z=b.get("z"), last=b.get("last", ""), previous=b.get("lo", ""), ll=[b["ll"][1], b["ll"][0]],
                 radar=b.get("pts") or [], why=b.get("why", ""), about=b.get("wy", ""), note=b.get("note", ""), mainPart=b.get("mp", ""), bounds=b.get("bb"),
                 images={"radar": _pic(img, "r"), "radarBefore": _pic(img, "rb"), "optical": _pic(img, "a"), "opticalBefore": _pic(img, "b")},
                 parts=parts)


SITE_READ = {"out": "fewer", "in": "more", "normal": "usual", "changed": "changed", "optical": "optical"}   # a base's state -> how its last radar pass read against its usual


def thumb(b):
    """A site's picture for lists: the one cut for them (basewatch.small_pictures), else its latest whole or marked image, else ""."""
    img = b.get("img") or {}
    return img.get("t") or img.get("a") or img.get("r") or next((x["img"]["m"] for x in b.get("pr") or [] if (x.get("img") or {}).get("m")), "")


def site(data, b):
    """data/v1/site/<id>.json (section 5.7): the base file with the site's country (a PlaceRef, from its point; null when the
    map puts it in none), the bases tripwire at this site (tells.evaluate_places; [] when the place replay did not run) and its
    lead. Written beside bases/<id>.json, identical, until 90 days after K7 merges."""
    import lead
    out = base(data, b)
    country = (data.get("site_country") or {}).get(b["id"])
    port = b.get("mp") == "harbour" or b.get("k") == "naval"
    out["country"] = country
    if thumb(b):
        out["thumb"] = thumb(b)
    out["tripwires"] = place_tripwires(((data.get("tells_rows") or {}).get(("site", b["id"])) or []))
    out["lead"] = lead.site(b["n"].split(",")[0] if country else b["n"], country["name"] if country else None, b.get("last") or None, SITE_READ.get(b.get("st", "")), port)
    return out


def record(data, tell_record=None):
    return _head("record", data["generated"], forward=data.get("forward"), model=data.get("model"), tempo=data.get("tempo") or {},
                 health={"errors": data.get("errors") or [], "unavailable": data.get("unavailable") or [], "updates": data.get("updates") or [],
                         "statuses": _statuses(data["series"])},
                 past=_safe("past", past_events, data, tell_record),
                 countries=_safe("country record", country_record), placeWires=_safe("place tripwires", place_wires, tell_record))


_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COUNTRY_FORWARD = os.path.join(_REPO, "forward", "country", "reading.csv")
COUNTRY_CHECKS = os.path.join(_REPO, "docs", "COUNTRY_LINES.md")
COUNTRY_WEIGHTS = os.path.join(_REPO, "kestrel", "data", "country_weights.json")
COUNTRY_ESC = os.path.join(_REPO, "kestrel", "data", "escalation_weeks.csv")
CHANCE_FORWARD = os.path.join(_REPO, "forward", "country", "log.csv")
ROLLUP_REPORT = os.path.join(_REPO, "docs", "ROLLUP.md")
CALM_LIMITS = {"watch": 15.0, "critical": 3.0}   # percent of calm days, ROLLUP_PLAN.md test 1


def country_check1(doc=COUNTRY_CHECKS):
    """Check 1 of COUNTRY_LINES_PLAN.md (the country gate) as tools/country-lines-check.py last wrote it in COUNTRY_LINES.md:
    {made, calm, pass, tests: [{test, result, rule, pass}]}, or None when the report or its table is missing. The report is the
    one record of the check; nothing here recomputes it."""
    try:
        with open(doc, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    made = re.search(r"on (\d{4}-\d{2}-\d{2})", text)
    at = text.find("## Check 1")
    if at < 0:
        return None
    part = text[at:text.find("\n## ", at + 5) if text.find("\n## ", at + 5) > 0 else len(text)]
    calm = re.search(r"Calm country-days with a reading: \*\*([\d,]+)\*\*", part)
    tests = []
    for line in part.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 4 and cells[0] not in ("Test",) and not set(cells[0]) <= {"-"}:
            tests.append({"test": cells[0], "result": cells[1], "rule": cells[2], "pass": cells[3].lower() == "yes"})
    if not tests:
        return None
    return {"made": made.group(1) if made else None, "calm": int(calm.group(1).replace(",", "")) if calm else None,
            "pass": "**Check 1 passes.**" in part, "tests": tests}


def _read_through(esc):
    """The day escalation.py read the record through when it wrote the weeks file (escalation.THROUGH beside it), or None."""
    try:
        with open(os.path.splitext(esc)[0] + "_through.txt", encoding="utf-8") as f:
            d = f.read().strip()
        dt.date.fromisoformat(d)
        return d
    except (OSError, ValueError):
        return None


def country_before(path=COUNTRY_FORWARD, esc=COUNTRY_ESC, weights=COUNTRY_WEIGHTS):
    """How often each shown level came before an escalation week (KESTREL_SPEC.md K2b, 8.10): over the forward record's days
    published with a level (active), per level, the days, the days judged (their horizon, 1 to `horizon` days after, falls
    inside the UCDP record read, `ucdp_through`), and of those, the days an escalation week for that country started within
    the horizon. Counts only: the weeks themselves stay unpublished (section 18). -> {through, horizon, levels: [...]}."""
    try:
        with open(weights, encoding="utf-8") as f:
            w = json.load(f)
    except (OSError, ValueError):
        w = {}
    horizon = int(w.get("horizon") or 30)
    # the weeks file is a snapshot of the fit's labels (PER_COUNTRY.md), refreshed by hand with the fit; escalation.py writes the
    # day its record was read through beside it, and until it has, the fit's own read-through date (ucdp_through) stands
    through = _read_through(esc) or w.get("ucdp_through")
    starts = {}
    try:
        with open(esc, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                starts.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    except (OSError, ValueError):
        pass
    end = dt.date.fromisoformat(through) if through else None
    order = list(w.get("levels") or ["Normal", "Watch", "Elevated", "Critical"])
    by = {lv: {"level": lv, "days": 0, "judged": 0, "followed": 0} for lv in order}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("active") != "1" or r.get("level") not in by:
                continue
            a = by[r["level"]]
            a["days"] += 1
            day = dt.date.fromisoformat(r["day"])
            if end is None or day + dt.timedelta(days=horizon) > end:
                continue
            a["judged"] += 1
            if any(0 < (s - day).days <= horizon for s in starts.get(r["iso3"], ())):
                a["followed"] += 1
    return {"through": through, "horizon": horizon, "levels": [by[lv] for lv in order]}


def rollup_row(text, heading, rule):
    """One rule's row of the test table under a heading of ROLLUP.md: {watch, critical, passes, auc, shifted, caught, before, calm},
    percentages and counts as the report prints them; None when it is missing. The report is the one record of the test."""
    at = text.find(heading)
    row = re.search(rf"^\| {re.escape(rule)} \|(.+)\|$", text[at:], re.M) if at >= 0 else None
    cells = [c.strip() for c in row.group(1).split("|")] if row else []
    if len(cells) != 8:
        return None
    pct, first = (lambda c: float(c.rstrip("%"))), (lambda c: float(c.split()[0]))
    before, calm = (int(x.replace(",", "")) for x in cells[7].split("/"))
    return {"watch": pct(cells[1]), "critical": pct(cells[2]), "passes": cells[3] == "yes", "auc": first(cells[4]),
            "shifted": first(cells[5]), "caught": pct(cells[6]), "before": before, "calm": calm}


def chance_before(path=CHANCE_FORWARD, esc=COUNTRY_ESC, weights=COUNTRY_WEIGHTS, since=C.LEVEL_CHANCE_SINCE):
    """country_before for the levels the site shows since 21 December 2026, the country's escalation chance on its lines: over
    forward/country/log.csv from that day, per level, the country-days, the days judged, those an escalation week followed, and
    how many the chances themselves added up to on the judged days (expected). Counts only. -> {since, days, countries, last,
    through, horizon, judgedFrom, levels: [...]}; judgedFrom is the day the record of deaths must reach before any is judged."""
    try:
        with open(weights, encoding="utf-8") as f:
            w = json.load(f)
    except (OSError, ValueError):
        w = {}
    horizon = int(w.get("horizon") or 30)
    through = _read_through(esc) or w.get("ucdp_through")
    end = dt.date.fromisoformat(through) if through else None
    starts = {}
    try:
        with open(esc, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                starts.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    except (OSError, ValueError):
        pass
    by = {lv: {"level": lv, "days": 0, "judged": 0, "followed": 0, "expected": 0.0} for lv in ("Critical", "Elevated", "Watch", "Normal")}
    days, isos = set(), set()
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["date"] < since or not r.get("p_esc"):
                continue
            p, day = float(r["p_esc"]), dt.date.fromisoformat(r["date"])
            a = by[theatrelife.chance_level(p)]
            a["days"] += 1
            days.add(r["date"])
            isos.add(r["iso3"])
            if end is None or day + dt.timedelta(days=horizon) > end:
                continue
            a["judged"] += 1
            a["expected"] += p
            a["followed"] += any(0 < (s - day).days <= horizon for s in starts.get(r["iso3"], ()))
    for a in by.values():
        a["expected"] = round(a["expected"], 1)
    first = dt.date.fromisoformat(min(days) if days else since)
    return {"since": since, "days": len(days), "countries": len(isos), "last": max(days) if days else None, "through": through,
            "horizon": horizon, "judgedFrom": (first + dt.timedelta(days=horizon)).isoformat(), "levels": list(by.values())}


def chance_record(report=ROLLUP_REPORT, path=CHANCE_FORWARD, esc=COUNTRY_ESC, weights=COUNTRY_WEIGHTS):
    """Record's Levels section: the test of the chance that sets every country's level (ROLLUP.md, round 2's C6 on the test
    days), the two rules tried for theatres with several countries (round 3's R8 and round 4's O2, neither passed), the limits
    all are held to, and the forward count."""
    with open(report, encoding="utf-8") as f:
        text = f.read()
    two, four = text.find("## Round 2"), text.find("## Round 4")
    return {"lines": {lv: p for p, lv in theatrelife.CHANCE_LINES}, "limits": CALM_LIMITS,
            "test": rollup_row(text[two:], "### The test days", "C6") if two >= 0 else None,
            "theatres": {"highest": rollup_row(text, "## Round 3", "R8 several"),
                         "own": rollup_row(text[four:], "### The test days", "O2") if four >= 0 else None},
            "forward": _safe("levels before", chance_before, path, esc, weights)}


def country_record(path=COUNTRY_FORWARD, doc=COUNTRY_CHECKS, weights=COUNTRY_WEIGHTS):
    """Record's Countries section (KESTREL_SPEC.md 8.10, from K8): the country reading's forward record (forward/country/
    reading.csv, hash-chained) in counts, check 1's result, and whether the level is shown (reading_active). The levels in the
    record and the escalation weeks stay out: a level is published only once it is shown, and escalation weeks never are."""
    days, isos, rows, active = set(), set(), 0, False
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rows += 1
            days.add(r["day"])
            isos.add(r["iso3"])
            active = r.get("active") == "1"
    try:
        with open(weights, encoding="utf-8") as f:
            shown = json.load(f).get("reading_active") == 1
    except (OSError, ValueError):
        shown = False
    return {"rows": rows, "days": len(days), "countries": len(isos), "first": min(days) if days else None,
            "last": max(days) if days else None, "active": active, "shown": shown, "check1": country_check1(doc),
            "before": country_before(path, weights=weights) if shown else None,
            **({"chance": _safe("levels' record", chance_record)} if theatrelife.level_source(weights) == "chance" else {})}


def place_wires(tell_record=None):
    """Record's tripwires by place kind (8.10): each tripwire that has a record at its own place (tells_record.json "places"
    "kinds"), per kind: places it was replayed at, firings (episodes), and of the firings at places whose events are watched,
    how many an event followed within the window. -> {made, window, rows: [...]}, or None before the places record exists."""
    import tells
    rec = tell_record if tell_record is not None else tells.load_record()
    pl = (rec or {}).get("places") or {}
    if not pl.get("kinds"):
        return None
    rows = []
    for tid, by in pl["kinds"].items():
        for kind, a in by.items():
            rows.append({"id": tid, "name": _TELL_SHORT.get(tid, tid), "kind": kind, "places": a.get("places", 0),
                         "firings": a.get("episodes", 0), "watched": a.get("events_watched", 0), "followed": a.get("hits", 0),
                         "tested": a.get("hits", 0) + a.get("without", 0)})
    rows.sort(key=lambda r: (r["kind"], r["name"]))
    return {"made": pl.get("made"), "window": int((rec or {}).get("window") or tells.WINDOW), "rows": rows}


PAST_EVENTS = 24     # the newest labelled events the Record page shows


def _days_before(day, start, win):
    """True when an episode that started on `start` began 1 to win days before `day`; a start that is not a date counts as none."""
    try:
        return 0 < (day - dt.date.fromisoformat(str(start)[:10])).days <= win
    except ValueError:
        return False


def past_events(data, tell_record=None):
    """The newest PAST_EVENTS labelled events (data["events"], newest first) and what the tripwires and the group readings did in the
    week before each. tripwires: the rules replayed on that theatre's history (tells.py, tells_record.json "per_theatre") whose
    replay covers the event's date ("watched") and which of them started an episode 1 to 7 days before it ("started"), the test
    the tripwire record counts as "caught". groups: each group's highest daily reading over the 7 days before, from the 60-day
    strips the theatre file carries (dashboard.dom_strips); null when the strips do not reach back that far (they are kept for 60
    days only), so older events show the tripwires alone.
    Added November 2026, optional: an app without it says the list is not in this data run."""
    import tells
    rec = tell_record if tell_record is not None else tells.load_record()
    per, win = (rec or {}).get("per_theatre") or {}, int((rec or {}).get("window") or tells.WINDOW)
    names = {t["id"]: t["name"] for t in tells.TELLS}
    import dashboard
    end = dt.date.fromisoformat(data["strip_end"]) if data.get("strip_end") else dashboard._day(data["generated"])
    out = []
    for e in reversed((data.get("events") or {}).get("list") or []):
        if len(out) >= PAST_EVENTS:
            break
        try:            # a row that is not a whole date (events.csv "2026-10") is left out, not the list
            day, th, site = dt.date.fromisoformat(str(e[0])[:10]), e[1], e[2] if len(e) > 2 else ""
        except (ValueError, TypeError, IndexError):
            print(f"::warning title=Past events::skipped an event row that is not dated: {str(e)[:120]}", flush=True)
            continue
        if th not in data["theatres"]:
            continue
        watched, started = [], []
        for tid, rows in per.items():
            r = (rows or {}).get(th)
            if not r or not r.get("first") or not r.get("last") or not (r["first"] <= day.isoformat() <= r["last"]):
                continue            # a tripwire whose replay has no span (no "first" or "last") does not watch the date
            watched.append(tid)
            if any(_days_before(day, s, win) for s in r.get("starts") or []):
                started.append(tid)
        doms = data["theatres"][th].get("doms") or {}
        groups = {}
        for d, name in GROUPS.items():
            h = list((doms.get(d) or {}).get("h") or [])
            vals = []
            for k in range(1, 8):           # the 7 days before the event, read back from the strip's last day
                i = len(h) - 1 - (end - (day - dt.timedelta(days=k))).days
                if 0 <= i < len(h) and h[i] is not None:
                    vals.append(h[i])
            groups[name] = round(max(vals), 2) if vals else None
        out.append({"date": day.isoformat(), "theatre": th, "site": site, "kind": e[3] if len(e) > 3 else "", "text": e[4] if len(e) > 4 else "",
                    "tripwires": {"watched": len(watched), "started": [{"id": t, "name": names.get(t, t)} for t in started]}, "window": win, "groups": groups})
    return out


# The top bar's data-health readout (added November 2026). The workflow's "next" job queues a run 30 minutes after one starts. The
# app calls the data late after 90 minutes, the line the live freshness check (.agents/skills/verify-kestrel, live-fresh) also
# uses: by then the two runs due after it (at 30 and 60 minutes) have not come through, and a third is due.
RUN_EVERY_MIN = 30
LATE_AFTER_MIN = 90

# names in data["errors"] that are one source: run.py names a source that has been down for days by its host, extras.py by its key
SAME_SOURCE = {"msi.nga.mil": "nga"}
_PAGE_TEXT = re.compile(r"\s*<(?:[!?]|/?[A-Za-z][\w:-]*(?:\s[^<>]*)?/?>)")   # markup: <!DOCTYPE, <?xml, <title>, </p>, <a href=x>
_ADDRESS = re.compile(r"\s*@\s*[a-z][a-z0-9+.-]*://\S*(?=\s*(?:\([^()]*\))?\s*$)", re.I)    # " @ http..." at the end, before any (note)


def _reason(why):
    """One source problem as a sentence: <urlopen error X> unwrapped to X, any markup a server sent back (an HTML or XML page, from
    its first tag) cut to the " @ address" or a closing note in brackets, the address at the end dropped (it can carry a key) but
    any other "@" kept, a capital first."""
    why = re.sub(r"<urlopen error (.*?)>", r"\1", why)
    m = _PAGE_TEXT.search(why)
    if m:
        rest = why[m.start():]
        at, note = re.search(r"\s@\s*[a-z][a-z0-9+.-]*://", rest, re.I), re.search(r"\s\([^()<>]*\)\s*$", rest)
        why = why[:m.start()] + (rest[at.start():] if at else note.group(0) if note else "")
    why = _ADDRESS.sub("", why)
    why = re.sub(r"\s+", " ", why).strip(" :;,-")
    if not why:
        return ""
    why = why[0].upper() + why[1:]
    return why if why[-1] in ".!?)" else why + "."


def failing_sources(errors):
    """The run's source problems (data["errors"], each "source: what went wrong") as [{source, why}], one entry per source (two
    names for one source are merged, their reasons joined), each reason a plain sentence (_reason). Entries with no text are left
    out. A problem here is not always lost data: some sources fell back to another feed, and some are Kestrel's own caches."""
    out, at = [], {}
    for x in errors or []:
        if x is None:
            continue
        s = x if isinstance(x, str) else json.dumps(x)
        src, sep, why = s.partition(": ")
        if not sep:
            src, why = "", s
        src, why = SAME_SOURCE.get(src.strip(), src.strip()), _reason(why)
        if not why:
            continue
        if src and src in at:
            if why not in at[src]["why"]:
                at[src]["why"] += " " + why
            continue
        out.append({"source": src, "why": why})
        if src:
            at[src] = out[-1]
    return out


def health(data):
    """For the top bar: how many signals score, collect history or failed, the sources that reported a problem with the reason, and
    the run cadence the app judges the data's age by."""
    return {"statuses": _statuses(data["series"]), "sources": failing_sources(data.get("errors")), "everyMinutes": RUN_EVERY_MIN, "lateAfterMinutes": LATE_AFTER_MIN}


def _safe(name, fn, *args):
    """A part that is added on top of the run (health, past events): a failure there is logged and leaves it null, so the other
    files are still written."""
    try:
        return fn(*args)
    except Exception as e:      # noqa: BLE001, any failure here must not stop the run's files
        print(f"::error title=contract {name}::{type(e).__name__}: {e}"[:300], flush=True)
        return None


def _statuses(series):
    out = {}
    for s in series:
        out[s["st"]] = out.get(s["st"], 0) + 1
    return out


def events(data):
    ev = data.get("events") or {}
    return _head("events", data["generated"], through=ev.get("through", ""),
                 events=[{"date": e[0], "theatre": e[1], "site": e[2], "kind": e[3], "text": e[4], "flag": bool(e[5]) if len(e) > 5 else False}
                         for e in ev.get("list") or []])


SITE = brand.URL


def _members_top(ml):
    """{"n": 6, "Critical": 2, "Watch": 1} -> "2 of 6 countries Critical", the highest level any of them stands at; "" with none."""
    top = next((lv for lv in ("Critical", "Elevated", "Watch") if (ml or {}).get(lv)), None)
    return f"{ml[top]} of {ml['n']} countries {top}" if top else ""


def status(data, t):
    """Added November 2026: one theatre's state in a few fields, for anyone who wants Kestrel in their own page or bot
    (data/v1/status/<id>.json) and for the badge (status/<id>.svg). "buildup" is the level in words, Steady where it is Normal; a theatre of several countries has no
    level, so level is "" and it says how many of them stand highest ("2 of 6 countries Critical")."""
    v = data["theatres"][t]
    tr = _safe("trend", trend, data, t) or []
    ctx, _ = _ctx(t, data)
    say = (warning.WORD if v.get("lf") == "warning" else WORD).get(v["level"], v["level"]) or _members_top(_safe("member levels", member_levels, data, t))
    return _head("status", data["generated"], theatre=t, name=v["name"], now=now_tier(t, data), context=ctx, level=v["level"] or "",
                 buildup=say, reading=v.get("score"), change7=change7(tr),
                 lit=[x["id"] for x in v.get("tells") or [] if x.get("on") and x.get("id")], url=f"{SITE}{t}/")


def _esc(x):
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def badge(st):
    """A flat SVG badge: "Kestrel" and "<theatre> · <level>". Ink only, like the board: no warning colour. No number: the reading
    beside a level it does not set would read as that level's."""
    left = brand.NAME
    right = st["name"].split(" (")[0] + (f" · {st['buildup']}" if st["buildup"] else "")
    w1, w2 = 8 + 7 * len(left), 10 + 6.4 * len(right)
    W = round(w1 + w2)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="20" role="img" aria-label="{_esc(left)}: {_esc(right)}">'
            f'<title>{_esc(left)}: {_esc(right)}</title><rect width="{W}" height="20" rx="3" fill="#111822"/>'
            f'<rect width="{round(w1)}" height="20" rx="3" fill="#e8ecf2"/><rect x="{round(w1) - 3}" width="3" height="20" fill="#e8ecf2"/>'
            f'<g font-family="Verdana,DejaVu Sans,sans-serif" font-size="11"><text x="{round(w1 / 2)}" y="14" text-anchor="middle" fill="#080b11">{_esc(left)}</text>'
            f'<text x="{round(w1 + w2 / 2)}" y="14" text-anchor="middle" fill="#e8ecf2">{_esc(right)}</text></g></svg>')


# ---- places (KESTREL_SPEC.md, sections 4 and 5): every country, theatre, sea lane and site ----------------------------

ROLE = {"core": "core", "party": "party", "spillover": "neighbour"}   # theatres.json's roles in reader words (the data keeps spillover)
ROLE_RANK = {"core": 0, "party": 1, "neighbour": 2}
KIND_CODE = {"country": "c", "theatre": "t", "lane": "l", "site": "s"}
LATE_GRACE = 2       # days past a family's usual delay before it counts as late (section 6.8)
STALE_DAYS = 7       # a family whose newest value is older than this is not live that day (COUNTRY_LINES_PLAN.md)


def _theatre_map():
    import theatres as TH
    return TH.load()


def _bases():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bases.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def theatre_name(t, tm=None):
    """A theatre's name: config's for the 17 watched theatres, theatres.json's for a provisional one."""
    if t in C.THEATRES:
        return C.THEATRES[t]["name"]
    return ((tm or _theatre_map())["theatres"].get(t) or {}).get("name") or t


def members_of(iso3, tm=None):
    """[Membership] for a country (ISO3 upper case): every theatre that holds it, in theatres.json's order, with its role in
    reader words and provisional when the theatre is."""
    import theatres as TH
    tm = tm or _theatre_map()
    out = []
    for t, m in tm["theatres"].items():
        for role in ("core", "party", "spillover"):
            if iso3 in m[role]:
                row = {"theatre": t, "name": theatre_name(t, tm), "role": ROLE[role]}
                if TH.provisional(m):
                    row["provisional"] = True
                out.append(row)
    return out


def lanes_of(iso3, tm=None):
    """[PlaceRef] for the sea lanes off a country's coast: those that list it as a shore."""
    tm = tm or _theatre_map()
    return [{"kind": "lane", "id": lid, "name": ln["name"]} for lid, ln in tm["lanes"].items() if iso3 in ln["shores"]]


def site_countries(rows, rings, bases=None):
    """{site id: iso2} from each site's point (bases.json has no country field): the country the map puts it in, else the
    nearest coast within 30 km for a port or an island the map draws coarsely; absent when neither."""
    import countrydata
    out = {}
    for b in bases if bases is not None else _bases():
        lon, lat = b.get("lon"), b.get("lat")
        if lon is None or lat is None:
            continue
        iso = countrydata.country_at(lon, lat, rows, rings) or countrydata.nearest_shore(lon, lat, rows, rings, km=30)
        if iso:
            out[b["id"]] = iso
    return out


def place_health(fam_days, today, checked, delays=None):
    """Health (section 6.8): each family the place reads with its newest day, late when that day is older than today minus the
    family's usual delay (countryfamilies.FAMILIES, or `delays` for a series that is no country family) minus LATE_GRACE days.
    fam_days: [(family, newest day or None)]."""
    t = dt.date.fromisoformat(today) if isinstance(today, str) else today
    out = []
    for f, day in fam_days:
        late = False
        if day:
            try:
                d = (delays or {}).get(f, CF.delay(f) if f in CF.FAMILIES else None)
                late = d is not None and dt.date.fromisoformat(day[:10]) < t - dt.timedelta(days=d + LATE_GRACE)
            except ValueError:
                late = False
        out.append({"id": f, "day": day, "late": late})
    return {"checked": checked, "families": out}


def live_domains(signals, today):
    """The domains with a live series among a country's signals (CountrySignal rows): a family with a domain, not always
    context, whose newest value is at most STALE_DAYS old. Until the country reading lands (K2) this is what the lead says the
    app watches; K2 replaces it with the reading's own live domains, which also apply the join rule."""
    t = dt.date.fromisoformat(today) if isinstance(today, str) else today
    out = []
    for sg in signals:
        f = sg.get("id")
        if f not in CF.FAMILIES or not CF.domain(f) or f in CF.ALWAYS_CONTEXT or sg.get("latest") is None or not sg.get("day"):
            continue
        try:
            fresh = dt.date.fromisoformat(sg["day"][:10]) >= t - dt.timedelta(days=STALE_DAYS)
        except ValueError:
            fresh = False
        if fresh and CF.domain(f) not in out:
            out.append(CF.domain(f))
    return sorted(out, key=list(C.DOMAINS).index)


_SCOPE = None


def country_events(iso3, keep=60):
    """The codebook's labelled events whose `where` names the country (data/event_scope.csv), oldest first, the newest `keep`:
    [{"date", "kind", "text", "theatre"}]. For the country's History tab (KESTREL_SPEC.md 8.3)."""
    global _SCOPE
    if _SCOPE is None:
        import theatres as TH
        _SCOPE = _safe("country events", TH.scope) or []
    rows = [r for r in _SCOPE if iso3 in r["where"]]
    return [{"date": r["date"], "kind": r["type"], "text": r["description"], "theatre": r["theatre"]}
            for r in sorted(rows, key=lambda r: r["date"])][-keep:]


def place_tripwires(rows):
    """A place's tripwire rows (tells.evaluate_places) in the contract's Tripwire shape (section 5.4): on is None where the
    place does not watch the tripwire; record is the place's own replay when it has one."""
    import tells
    out = []
    for r in rows or []:
        row = {"id": r["id"], "short": tells.SHORT.get(r["id"], r["n"]), "name": r["n"], "on": r["on"], "date": r.get("date"),
               "since": r.get("since"), "src": r.get("src"), "tested": bool(r.get("tested")), "says": r.get("says") or ""}
        rec = r.get("record")
        if rec:
            row["record"] = {k: rec.get(k) for k in ("episodes", "hits", "without")}
        out.append(row)
    return out


def country_extras(page, sees, today, checked, tm=None, sites=(), reading=None, now=None, tripwires=None):
    """The place fields of data/v1/country/<iso3>.json (section 5.4): contract (in _head), members, health, lead, lanes, sites,
    and from K2 the reading. page: countrydata.build's body, whose signals gain role, test, group, z and direction;
    sees: its one sight word (countrydata.overall); sites: [PlaceRef] of the sites in it; reading: countryreading.read_all()'s
    entry for the country ({"reading", "signals"}), or None (then the lead falls back to the live domains in the signals);
    now: its CountryNow (countrynow.public), or None; tripwires: its rows from tells.evaluate_places, or None when the place
    replay did not run (then the file carries none and the page says so)."""
    import theatres as TH
    tm = tm or _theatre_map()
    iso3 = page["iso3"]
    sigs = page.get("signals") or []
    out = {"events": country_events(iso3), "members": members_of(iso3, tm), "health": place_health([(sg["id"], sg.get("day")) for sg in sigs if sg.get("id")], today, checked),
           "lanes": lanes_of(iso3, tm), "sites": list(sites)}
    page_of = next((t for t, c in TH.pairs(tm).items() if c == iso3), None)
    if page_of:
        out["page"] = page_of
    if now is not None:
        out["now"] = now
    if tripwires is not None:
        out["tripwires"] = place_tripwires(tripwires)
    if reading:
        rd, extra = reading["reading"], reading["signals"]
        for sg in sigs:
            sg.update(extra.get(sg.get("id"), {"role": "sight", "test": {"pass": None, "where": ""}, "group": None, "z": None, "direction": "up", "live": False}))
        out["reading"] = {k: v for k, v in rd.items() if k not in ("zc", "own_level")}
        enough, have = rd["score"] is not None, [p["id"] for p in rd["domains"]]
        named = [(sg.get("label") or sg["id"], sg.get("z")) for sg in sigs if sg.get("role") == "reading"]
        out["lead"] = lead.country(page["name"], enough, have=have, shown=rd["shown"], level=None if rd.get("levelFrom") == "chance" else rd["level"], now=now, signals=named, sees=sees)
    else:
        have = live_domains(sigs, today)
        named = [(sg.get("label") or sg.get("id"), sg.get("z")) for sg in sigs if CF.domain(sg.get("id", "")) and sg.get("id") not in CF.ALWAYS_CONTEXT]
        out["lead"] = lead.country(page["name"], len(have) >= 2, have=have, now=now, signals=named, sees=sees)
    return out


def country_signals(generated, pages, readings):
    """data/v1/signals/countries.json: Signals by country, one file so the page needs none of the 250 country files.
    dates: the reading's 30 days, oldest first; families: [{"id", "label", "group"}]; countries: [{"id", "name", "groups": {group: [z or
    None on each date]}, "signals": [[family's place in families, z, 1 when it counts in the reading]]}], each z in the warning
    direction. Only the signals scored there today, and only the countries with one. pages: countrydata.build's bodies once
    country_extras has given their signals role, group and z; readings: countryreading.read_all()'s entries."""
    dates = next((([d for d, _ in r["reading"]["trend"]]) for r in readings.values() if r["reading"].get("trend")), [])
    fams, at, rows = [], {}, []
    for p in sorted(pages, key=lambda p: p["name"]):
        days, sigs = (readings.get(p["iso3"]) or {}).get("days") or {}, []
        for sg in p.get("signals") or []:
            if sg.get("z") is None or not sg.get("group"):
                continue
            if sg["id"] not in at:
                at[sg["id"]] = len(fams)
                fams.append({"id": sg["id"], "label": sg.get("label") or sg["id"], "group": sg["group"]})
            sigs.append([at[sg["id"]], sg["z"], 1 if sg.get("role") == "reading" else 0])
        if sigs:
            rows.append({"id": p["id"], "name": p["name"], "signals": sigs,
                         "groups": {name: days[d] for d, name in GROUPS.items() if any(z is not None for z in days.get(d) or [])}})
    return _head("countrysignals", generated, dates=dates, families=fams, countries=rows)


def country_file(generated, body, sources, extras):
    """One country's file: countrydata.build's body, its sources, and the place fields (country_extras). The contract owns the
    shape (moved from countrydata.write)."""
    return _head("country", generated, sources=sources, **body, **extras)


def _capital(r):
    return [float(r["cap_lon"]), float(r["cap_lat"])] if r["cap_lat"] != "" else None


def _mean_ll(lls):
    lls = [x for x in lls if x]
    if not lls:
        return None
    return [round(sum(x[0] for x in lls) / len(lls), 3), round(sum(x[1] for x in lls) / len(lls), 3)]


def places(data, index, tm=None, bases=None, site_country=None):
    """data/v1/places.json (section 5.2): every place once, short keys, sorted theatres, countries, lanes, sites, each by name.
    index: countrydata.build's country list (countries.json rows); data: the page data, for theatre levels and tripwires.
    A country carries no level, reading or Now yet: those come once they are switched on (K2b, K3b)."""
    tm = tm or _theatre_map()
    bases = _bases() if bases is None else bases
    import countries as K
    rows = {r["iso3"]: r for r in K.load()}
    by_iso3 = {c["id"].upper(): c for c in index}
    caps = {i: [float(r["cap_lon"]), float(r["cap_lat"])] for i, r in rows.items() if r["cap_lat"] != ""}
    # tripwires on at a country or site (tells.evaluate_places): a place that watches none of them (every row on None), or a run
    # whose place replay did not run, carries no tw, so the app's "–" keeps meaning not watched
    trows = data.get("tells_rows") or {}
    tw_of = lambda kind, pid: (sum(1 for x in trows[(kind, pid)] if x.get("on"))
                               if any(x.get("on") is not None for x in trows.get((kind, pid)) or []) else None)
    out_t, out_c, out_l, out_s = [], [], [], []
    import theatrelife as TL
    import theatres as TH
    shown = any("level" in c for c in index)
    scores = {i: c.get("score") for i, c in by_iso3.items()}
    pop = {i: float(r.get("population") or 0) for i, r in rows.items()}
    esc = data.get("country_chance") or {}
    twins = TH.pairs(tm)
    for t, m in tm["theatres"].items():
        v = (data.get("theatres") or {}).get(t)
        row = {"k": "t", "id": t, "n": theatre_name(t, tm)}
        if t in twins:      # the country it shares its page with (theatres.pairs)
            row["co"] = twins[t].lower()
        if v and not m.get("status"):
            row["lv"] = v.get("level") or None
            row["sc"] = None if v.get("score") is None else int(round(v["score"]))
            row["now"] = now_tier(t, data)
            row["tw"] = sum(1 for x in v.get("tells") or [] if x.get("on"))
        elif shown:   # a theatre with no labelled history: its members' level (theatrelife.rollup_chance, else R3)
            if esc:   # one country: that country's level; several: none of its own (theatrelife.roll_theatres)
                p, lv = TL.rollup_chance(m["core"], esc)
                if lv and TL.one_country(m):
                    row["lv"], row["sc"], row["lm"], row["ch"] = lv, None, 1, round(p, 4)
            else:
                sc, lv = TL.rollup_level(m["core"], scores, pop)
                if lv:
                    row["lv"], row["sc"], row["lm"] = lv, int(round(sc)), 1
            if now_tier(t, data):
                row["now"] = now_tier(t, data)
        if v and v.get("lf") == "chance" and v.get("ru") is not None and not m.get("status"):
            row["ch"] = round(v["ru"], 4)
        w = (data.get("warnings") or {}).get(t)
        if w and (m.get("status") or v and v.get("lf") == "warning"):      # its early warning is its level (warning.py)
            row.update(lv=warning.LEVEL[w["state"]], wn=warning_row(w))
            row.pop("lm", None)
            row.pop("ch", None)
        if shown and not TL.one_country(m):
            row["ml"] = TL.member_levels(m["core"], {i: c.get("level") for i, c in by_iso3.items()})
        if TH.provisional(m):
            row["p"] = 1
        if m.get("status") == "emerging":
            row["e"] = 1
        ll = _box_center(t) or _mean_ll([caps.get(c) for c in m["core"]])
        if ll:
            row["ll"] = ll
        out_t.append(row)
    roles = {}
    for t, m in tm["theatres"].items():
        for role in ("core", "party", "spillover"):
            for c in m[role]:
                roles.setdefault(c, []).append((t, ROLE[role]))
    for iso3, r in rows.items():
        c = by_iso3.get(iso3) or {}
        row = {"k": "c", "id": iso3.lower(), "n": r["name"], **({"s": shortnames.PLACE[iso3]} if iso3 in shortnames.PLACE else {})}
        al = [a.strip() for a in (r.get("aliases") or "").split(";") if a.strip()]
        if al:
            row["a"] = al
        row["c"] = r["continent"]
        if iso3 in roles:
            row["in"] = [t for t, _ in roles[iso3]]
            row["r"] = min((x for _, x in roles[iso3]), key=ROLE_RANK.get)
        if "now" in c:     # the hand word for core members, and the rule's word once it is switched on (countrynow.py)
            row["now"] = c["now"]
        if "level" in c:   # countrydata adds level and score to the row only once the reading is switched on
            row["lv"], row["sc"] = c["level"], None if c.get("score") is None else int(round(c["score"]))
        if iso3 in esc and "level" in c:     # the escalation chance the level comes from
            row["ch"] = round(esc[iso3], 4)
        if c.get("sees"):
            row["se"] = c["sees"]
        if tw_of("country", iso3.lower()) is not None:
            row["tw"] = tw_of("country", iso3.lower())
        if iso3 in caps:
            row["ll"] = caps[iso3]
        out_c.append(row)
    seas = {n: [lo, la] for n, la, lo in C.SEAS}
    for lid, ln in tm["lanes"].items():
        row = {"k": "l", "id": lid, "n": ln["name"]}
        ins = [t for t, m in tm["theatres"].items() if lid in m["lanes"]]
        if ins:
            row["in"] = ins
        b = ln.get("box")
        ll = [round((b[2] + b[3]) / 2, 3), round((b[0] + b[1]) / 2, 3)] if b else seas.get(ln["name"])
        if ll:
            row["ll"] = ll
        out_l.append(row)
    for b in bases:
        row = {"k": "s", "id": b["id"], "n": b["name"]}
        if b.get("theatres"):
            row["in"] = list(b["theatres"])
        if b.get("lon") is not None:
            row["ll"] = [round(b["lon"], 3), round(b["lat"], 3)]
        if tw_of("site", b["id"]) is not None:
            row["tw"] = tw_of("site", b["id"])
        out_s.append(row)
    key = lambda x: x["n"].casefold()
    return _head("places", data["generated"], colour=level_colour(), places=sorted(out_t, key=key) + sorted(out_c, key=key) + sorted(out_l, key=key) + sorted(out_s, key=key))


snapshot, load_snapshots = placechanges.snapshot, placechanges.load   # section 6.7's contract.snapshot


def changes(data, p):
    """Section 5.9, from K8: what changed for every place in the last 7 days, against today's places.json rows p. A live build
    (data["place_history"], set by run.py) first writes the snapshot of the day that closed (yesterday, once a day), then reads the
    last 7 days from history/places/; the demo makes its own; data["place_snaps"] may be given directly (tests). Sets
    data["place_changes"] (the Change list, newest first), data["place_feed"] (World's feed items), data["place_watch"] and
    data["place_kept"] (each place's oldest day read); -> the Change list."""
    rows, index = p["places"], data.get("country_index") or []
    today = data["generated"][:10]
    snaps = data.get("place_snaps")
    if snaps is None and data.get("place_history"):
        root = data["place_history"] if isinstance(data["place_history"], str) else placechanges.ROOT
        yesterday = (dt.date.fromisoformat(today) - dt.timedelta(days=1)).isoformat()
        try:   # a snapshot that cannot be written must not lose the days already kept
            print("place snapshot: appended", placechanges.snapshot(rows, index, yesterday, root), "rows for", yesterday)
        except OSError as e:
            print("place snapshot skipped:", str(e)[:200])
        snaps = placechanges.load(today, root=root)
        data["shown_levels"] = placechanges.shown_levels(today, FEED_DAYS, root)
    demo = snaps is None and bool(data.get("demo"))
    if demo:
        snaps = placechanges.demo(rows, index, today)
    kept = {}
    chs = placechanges.changes(snaps or {}, rows, index, today, kept, quiet=not demo)
    data["place_kept"] = {k: d for k, d in kept.items() if d > (dt.date.fromisoformat(today) - dt.timedelta(days=placechanges.DAYS)).isoformat()}
    data["place_feed"] = placechanges.feed_items(chs, rows)
    data["place_changes"] = placechanges.public(chs)
    data["place_watch"] = placechanges.watch(rows)
    data["place_snapped"] = bool(snaps)
    return data["place_changes"]


def files(data):
    """-> {relative path: object} for the whole contract. places.json comes first, so the brief can carry what changed (5.9)."""
    p = _safe("places", places, data, data["country_index"]) if data.get("country_index") else None
    if p:
        _safe("place changes", changes, data, p)
    out = {"brief.json": brief(data), "signals/index.json": signals(data), "signals/buildup.json": buildup(data), "map/live.json": live_map(data),
           "record.json": record(data), "events.json": events(data)}
    for t in data["theatres"]:
        if t != "global":
            out[f"theatres/{t}.json"] = theatre(data, t)
            out[f"status/{t}.json"] = status(data, t)
    for row in _safe("newer theatres", newer, data) or []:
        f = _safe("newer theatre", newer_theatre, data, row)
        if f:
            out[f"theatres/{row['id']}.json"] = f
    for s in data["series"]:
        if s.get("pts"):
            out[f"signals/series/{s['id']}.json"] = series(data, s)
    for b in (data.get("map") or {}).get("bases") or []:
        s = _safe("site", site, data, b) or base(data, b)
        out[f"site/{b['id']}.json"] = s
        out[f"bases/{b['id']}.json"] = s   # the old name, identical, until 90 days after K7 merges (section 5.7)
    if data.get("ship_reports") is not None:
        f = _safe("ship reports", ships, data)
        if f:
            out["ships.json"] = f
    if data.get("country_index"):   # countrydata.write ran first and left its country list (KESTREL_SPEC.md, section 5.2)
        if p:
            out["places.json"] = p
        out["map/live.json"].update(_safe("map countries", map_countries, data["country_index"]) or {})
    return out


def write(out_dir, data):
    """Writes data/v1/ under out_dir. Returns the number of JSON files written (each status file also gets its SVG badge)."""
    root = os.path.join(out_dir, "data", "v1")
    n = 0
    for rel, obj in files(data).items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
        n += 1
        if obj.get("kind") == "status":     # its badge beside it: data/v1/status/<id>.svg
            with open(p[:-5] + ".svg", "w", encoding="utf-8") as f:
                f.write(badge(obj))
    _safe("place file changes", place_file_changes, root, data)
    return n


def place_file_changes(root, data):
    """Each country's, lane's and theatre's own changes into its file (5.4's changes), written before the snapshot was read. Only when the build read a snapshot: then every file gets its list, empty or not, so the page can say
    "Nothing changed here in 7 days." -> files rewritten."""
    if not data.get("place_snapped"):
        return 0
    own = {}
    for c in data.get("place_changes") or []:
        own.setdefault((c["place"]["kind"], c["place"]["id"]), []).append(c)
    n = 0
    for kind, sub in (("country", "country"), ("lane", "lane"), ("theatre", "theatres")):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(d, name)
            with open(path, encoding="utf-8") as f:
                obj = json.load(f)
            obj["changes"] = own.get((kind, name[:-5]), [])
            since = (data.get("place_kept") or {}).get((kind, name[:-5]))
            if since:      # fewer than 7 days kept: the oldest row closes that day, so the place has been watched from the next
                obj["changesFrom"] = min(dt.date.fromisoformat(since) + dt.timedelta(days=1),
                                         dt.date.fromisoformat(data["generated"][:10])).isoformat()   # never past today
            with open(path, "w", encoding="utf-8") as f:
                json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
            n += 1
    return n


def check_dir(v1):
    """-> list of problems across every JSON file under data/v1 (audit P2: the fast check the 30-minute run keeps, in place of the
    unit tests, which now run on every push, every pull request and once a day in tests.yml)."""
    out, n = [], 0
    for root, _, files in os.walk(v1):
        for fn in sorted(files):
            if not fn.endswith(".json"):
                continue
            p = os.path.join(root, fn)
            n += 1
            try:
                with open(p, encoding="utf-8") as f:
                    obj = json.load(f)
            except (OSError, ValueError) as e:
                out.append(f"{os.path.relpath(p, v1)}: does not parse ({e})")
                continue
            out += [f"{os.path.relpath(p, v1)}: {x}" for x in validate(obj)]
    if not n:
        out.append(f"no JSON files under {v1}")
    for need in ("brief.json", "record.json", "events.json", os.path.join("signals", "index.json"), os.path.join("map", "live.json")):
        if not os.path.isfile(os.path.join(v1, need)):
            out.append(f"{need}: missing")
    return out


if __name__ == "__main__":
    import sys
    where = sys.argv[1] if len(sys.argv) > 1 else os.path.join("site", "data", "v1")
    problems = check_dir(where)
    for p in problems[:50]:
        print("contract:", p)
    print(f"contract: {'FAIL, ' + str(len(problems)) + ' problems' if problems else 'every file matches kestrel/v1'} in {where}")
    sys.exit(1 if problems else 0)
