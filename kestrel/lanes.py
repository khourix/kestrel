#!/usr/bin/env python3
"""Sea lanes as places (KESTREL_SPEC.md sections 5.6 and 6.5): data/v1/lane/<id>.json and data/v1/map/lanes.json. Standard
library only.

A lane's shape comes from kestrel/data/lanes.geojson (tools/lanes-build.py, committed): a chokepoint keeps its box in
theatres.json, a sea is Natural Earth's polygon within 200 nautical miles of its listed shores. Its file carries its
shores with their level and Now word, the theatres that list it, its signals (PortWatch's transits of a chokepoint, else
GFW's vessel-hours there, from the theatre series the build already reads; UKMTO incidents inside the shape, where UKMTO
hears from ships, dated by the day the UKMTO list last answered), its tripwires (tells.evaluate_places: sea warnings and
dark share, not watched until their lane series are built in K4b), the UKMTO incidents of the last 90 days, a lead and
its health. A lane has no reading (COUNTRY_LINES_PLAN.md, "Left out").
"""
import datetime as dt
import json
import math
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as C  # noqa: E402

SHAPES = os.path.join(HERE, "data", "lanes.geojson")
INCIDENT_DAYS = 90
LEAD_DAYS = 30
TRANSIT_DELAY = 8   # PortWatch's usual delay in days (countryfamilies "port_calls"), for transits and vessel-hours alike
UKMTO_URL = "https://www.ukmto.org/recent-incidents"
UKMTO_LANES = {"persian_gulf", "hormuz", "gulf_of_oman", "arabian_sea", "gulf_of_aden", "bab_el_mandeb", "red_sea", "suez"}  # UKMTO hears from
# ships in the Indian Ocean, the Red Sea and the Gulf: anywhere else its empty list is no reading, and never "0 incidents"
CANALS = {"suez", "panama"}
CHOKE_SERIES = {"hormuz": "hormuz", "bab_el_mandeb": "bab", "suez": "suez", "bosporus": "bosporus",
                "taiwan_strait": "taiwan_strait", "malacca": "malacca", "panama": "panama"}


def load_shapes(path=None):
    """{lane id: GeoJSON geometry} from lanes.geojson, or {} when it is missing."""
    try:
        with open(path or SHAPES, encoding="utf-8") as f:
            return {ft["id"]: ft["geometry"] for ft in json.load(f)["features"]}
    except (OSError, ValueError, KeyError):
        return {}


def _in_ring(lon, lat, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def contains(geom, lon, lat):
    """True when (lon, lat) is inside a GeoJSON Polygon or MultiPolygon (holes respected)."""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        if poly and _in_ring(lon, lat, poly[0]) and not any(_in_ring(lon, lat, h) for h in poly[1:]):
            return True
    return False


NEAR_KM = 1000      # past this another strait's ships say nothing about this sea: the Baltic's nearest counted one is the Bosporus, 1,650 km off


def _outline(geom):
    """The points of a shape's outer rings, at most about 400 of them: [[lon, lat]]."""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    pts = [p for poly in polys for ring in poly[:1] for p in ring]
    return pts[::max(1, len(pts) // 400)]


def _km(a, b):
    """The distance over the ground between two [lon, lat] points."""
    la, lb, dlon = math.radians(a[1]), math.radians(b[1]), math.radians(a[0] - b[0])
    return 12742 * math.asin(math.sqrt(math.sin((la - lb) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin(dlon / 2) ** 2))


def nearest_counted(lid, shapes, lanes, series):
    """The nearest lane whose ships somebody counts, for a lane where nobody does: {"kind", "id", "name"}, or None where the lane is
    counted itself or no counted one lies within NEAR_KM. The sea's page sends its reader there."""
    if lid not in shapes or transits(series, lid):
        return None
    here = _outline(shapes[lid])
    far = {c: min(_km(a, b) for a in here for b in _outline(shapes[c]))
           for c in CHOKE_SERIES if c != lid and c in shapes and c in lanes and transits(series, c)}
    best = min(far, key=far.get, default=None)
    return {"kind": "lane", "id": best, "name": lanes[best]["name"]} if best and far[best] <= NEAR_KM else None


def incidents_in(geom, incidents, today, days=INCIDENT_DAYS):
    """UKMTO incidents [(day, lat, lon)] inside the shape in the last `days` days, newest first."""
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=days - 1)).isoformat()
    return sorted(((d, la, lo) for d, la, lo in incidents if cut <= d <= today and contains(geom, lo, la)), reverse=True)


def normal(frag, pts):
    """(ships a day, the period it stands for or None) in normal times for a strait, or None. A strait whose trouble began before
    or during our record has a sourced figure (config.SEA_NORMAL); any other uses the best year of its own record, the highest
    median of any 365 days, so a long closure never becomes the usual; a record under a year has none."""
    if frag in C.SEA_NORMAL:
        return C.SEA_NORMAL[frag]
    if not pts:
        return None
    first, end, best = dt.date.fromisoformat(pts[0][0]), dt.date.fromisoformat(pts[-1][0]), 0
    while end - dt.timedelta(days=364) >= first:
        a, b = (end - dt.timedelta(days=364)).isoformat(), end.isoformat()
        year = [v for d, v in pts if a <= d <= b]
        if len(year) >= 300:
            best = max(best, statistics.median(year))
        end -= dt.timedelta(days=28)
    return (best, None) if best > 0 else None


def week(pts):
    """The mean of the newest 7 calendar days, or None."""
    if not pts:
        return None
    a = (dt.date.fromisoformat(pts[-1][0]) - dt.timedelta(days=6)).isoformat()
    return statistics.fmean(v for d, v in pts if d >= a)


FLOW_LATE = 14      # days: past this a source's last week says little about whether a strait is open now
COUNTED_BY = {"portwatch": "IMF PortWatch", "hormuz": "hormuz.now"}      # who counts a strait's ships, by the start of the series id


def flow(points, frag, today):
    """The ships through a strait, as its own page and its theatres' question (contract.question) both give them, or None: {"series", "by",
    "last", "value": the last 7 days' mean, "norm": normal(), "also": the other counts of the same strait, in the same shape}. The count
    the normal comes from leads, unless it has gone quiet and another has not. points: a series id -> [(day, ships)]."""
    norm, rows = normal(frag, points(f"portwatch_{frag}")), []
    ids = next((q[1] for q in C.QUESTIONS.values() if q[2] == "flow" and q[3] == frag), (f"portwatch_{frag}",))
    for sid in ids:
        pts = points(sid)
        if len(pts) >= 8:
            late = (dt.date.fromisoformat(today) - dt.date.fromisoformat(pts[-1][0][:10])).days > FLOW_LATE
            rows.append((late, {"series": sid, "by": COUNTED_BY[sid.split("_")[0]], "last": pts[-1][0][:10], "value": round(week(pts), 2)}))
    if not rows or not norm:
        return None
    rows.sort(key=lambda x: x[0])
    return {**rows[0][1], "norm": norm, "also": [x for late, x in rows[1:] if not late]}


def share(pts, norm=None):
    """The newest 7 calendar days' mean as a share of the lane's normal (normal()), else of the median of the 90 calendar days
    before them where the record is too short for one, or None."""
    recent = week(pts)
    if recent is None:
        return None
    if norm:
        return recent / norm[0]
    end = dt.date.fromisoformat(pts[-1][0])
    a, b = (end - dt.timedelta(days=6)).isoformat(), (end - dt.timedelta(days=96)).isoformat()
    base = [v for d, v in pts if b <= d < a]
    med = statistics.median(base) if base else 0
    return recent / med if med else None


def attacks(rows, today, days=7):
    """The attacks on ships in the official UKMTO list (history/cache/ukmto_inc.csv rows: "UKMTO 257: Attack, Tanker ... <day>",
    day, lat, lon) in the last `days` days, newest first: [{"n", "day", "lat", "lon", "where"}], where: the list's own name for the
    sea, or None. The list can hold one incident twice, under a corrected day, so each number counts once, on its newest day; a
    suspicious approach or an advisory is not an attack."""
    cut, out = (dt.date.fromisoformat(today) - dt.timedelta(days=days - 1)).isoformat(), {}
    for r in rows:
        m = re.match(r"UKMTO (\d+): Attack\b", r[0] if r else "")
        try:
            day, la, lo = dt.date.fromisoformat(r[1]).isoformat(), float(r[2]), float(r[3])
        except (IndexError, ValueError):
            continue
        if m and cut <= day <= today and (m[1] not in out or day > out[m[1]]["day"]):
            sea = re.search(r" near (.+?) \d{4}-\d\d-\d\d$", r[0])
            out[m[1]] = {"n": m[1], "day": day, "lat": la, "lon": lo, "where": sea_words(sea[1]) if sea else None}
    return sorted(out.values(), key=lambda x: (x["day"], x["n"]), reverse=True)


INCIDENT_WORD = {"Attack": "Attack on", "Hijack": "Hijack of", "Illegal Boarding": "Illegal boarding of", "Attempted Boarding": "Attempted boarding of",
                 "Suspicious Activity": "Suspicious activity around", "Advisory": "Advisory about"}
VESSEL_WORD = {"Tanker": "a tanker", "Cargo": "a cargo ship", "Merchant": "a merchant ship", "Tug": "a tug", "Dhow": "a dhow", "Pleasure": "a yacht"}
PLACE_WORD = {"Southern Arabian Gulf": "the southern Persian Gulf", "Northern Arabian Gulf": "the northern Persian Gulf", "Central Arabian Gulf": "the central Persian Gulf",
              "Southern Red Sea": "the southern Red Sea", "Northern Red Sea": "the northern Red Sea", "Indian Ocean Basin": "the Indian Ocean",
              "Bab el Mandeb": "the Bab el-Mandeb"}


def sea_words(place):
    """"the northern Persian Gulf" for the list's "Northern Arabian Gulf"; None for the whole reporting area, which names no place."""
    return None if "VRA" in place else PLACE_WORD.get(place, "the " + place)


def incident_ids(rows):
    """{(day, lat, lon): "ukmto-2026-261"} from the UKMTO list, keyed the same way: the id its report has in ships.json (shipreports.ident)."""
    import shipreports
    out = {}
    for r in rows:
        n = re.match(r"UKMTO (\d+):", r[0] if r else "")
        try:
            key = (dt.date.fromisoformat(r[1]).isoformat(), round(float(r[2]), 3), round(float(r[3]), 3))
        except (IndexError, ValueError):
            continue
        if n:
            out[key] = shipreports.ident(n[1], key[0])
    return out


def incident_words(rows):
    """{(day, lat, lon): "Attack on a tanker near the Strait of Hormuz"} from the UKMTO list (attacks' rows), keyed as
    countrysignals.ukmto_incidents gives each incident. The kind, the ship and the place are UKMTO's own words, tidied; a row that
    does not read so is left out, and its incident keeps the plain words."""
    out = {}
    for r in rows:
        m = re.match(r"UKMTO \d+: ([^,]+?)(?:, (.*?))?(?: near (.*?))? \d{4}-\d\d-\d\d$", r[0] if r else "")
        try:
            key = (dt.date.fromisoformat(r[1]).isoformat(), round(float(r[2]), 3), round(float(r[3]), 3))
        except (IndexError, ValueError):
            continue
        if not m or m[1] not in INCIDENT_WORD:
            continue
        ship, place = VESSEL_WORD.get((m[2] or "").split(" ")[0], "a ship"), sea_words(m[3]) if m[3] else None
        out[key] = f"{INCIDENT_WORD[m[1]]} {ship}" + (f" near {place}" if place else "")
    return out


def lane_at(lat, lon, shapes, only=None):
    """The lane an incident is in: a chokepoint before the sea around it, None when it is in none."""
    ids = [i for i in shapes if only is None or i in only]
    return next((i for i in sorted(ids, key=lambda i: (i not in CHOKE_SERIES, i)) if contains(shapes[i], lon, lat)), None)


def transits(series, lane):
    """(series id, points, share, kind, normal) for a chokepoint's ships from the theatre series the build reads, or None. PortWatch's
    transits come first (kind "transits"); GFW's cargo and tanker vessel-hours stand in where PortWatch has none (kind
    "hours"): not yet tested, so shown as a number but never in the lead."""
    frag = CHOKE_SERIES.get(lane)
    if not frag:
        return None
    by = {s["id"]: s for s in series or []}
    for sid, kind in ((f"portwatch_{frag}", "transits"), (f"choke_{frag}", "hours")):
        s = by.get(sid)
        pts = sorted((d[:10], v) for d, v in (s or {}).get("points") or [] if v is not None)
        if len(pts) < 30:
            continue
        norm = normal(frag, pts) if kind == "transits" else None   # the sourced normals count ships, not hours
        return sid, pts, share(pts, norm), kind, norm
    return None


UKMTO_STAMPS = ("ukmto_feed", "ukmto_iran", "ukmto_yemen")   # osint.UKMTO_STAMP, and the theatre series' own fetch stamps


def ukmto_day(ok_last=None):
    """The day of the last fetch of the UKMTO list that answered (store.ok_last of its stamps), or None. The country record's
    ukmto days cannot say this: countrysignals.ukmto_record marks every day up to yesterday read from the cached list,
    whether or not the feed answered."""
    if ok_last is None:
        import store
        ok_last = store.ok_last
    days = [t[:10] for t in (ok_last(s) for s in UKMTO_STAMPS) if t]
    return max(days) if days else None


def lane_file(lid, ln, geom, generated, today, tm, index, series=None, incidents=(), tripwires=None, sources=None, ukmto_day=None, words=None,
              ids=None, nearest=None):
    """One lane's file (section 5.6). words, ids: incident_words(), incident_ids(). index: countries.json rows (level and now join a shore only when the row has them).
    ukmto_day: the day of the last fetch of the UKMTO list that answered (ukmto_day()); the incident count is dated by it,
    and a late or missing day keeps the count out of the lead, so a stalled feed never reads as a calm lane.
    nearest: nearest_counted()."""
    import contract
    import lead
    rows = {c["id"].upper(): c for c in index or []}
    shores = []
    for iso3 in ln.get("shores", []):
        c = rows.get(iso3)
        if c:
            shores.append({"kind": "country", "id": iso3.lower(), "name": c["name"], "level": c.get("level"), "now": c.get("now")})
    shores.sort(key=lambda x: x["name"])
    theatres = sorted(({"kind": "theatre", "id": t, "name": contract.theatre_name(t, tm)} for t, m in tm["theatres"].items()
                       if lid in (m.get("lanes") or [])), key=lambda x: x["name"])
    inc = incidents_in(geom, incidents, today) if geom else []
    signals, fam_days = [], []
    tr = transits(series, lid)
    where = "canal" if lid in CANALS else "strait"
    if tr:
        sid, pts, sh, kind, norm = tr
        label = f"Ships through the {where}" if kind == "transits" else f"Hours cargo ships and tankers spent in the {where}"
        signals.append({"id": kind, "label": label, "latest": pts[-1][1], "day": pts[-1][0], "src": sid,
                        "usual_share": None if sh is None else round(sh, 3),
                        **({"usual": round(norm[0]), "usual_of": norm[1]} if norm else {})})
        fam_days.append((kind, pts[-1][0]))
        by_id = {s["id"]: s for s in series or []}
        f = flow(lambda i: sorted((d[:10], v) for d, v in (by_id.get(i) or {}).get("points") or [] if v is not None), CHOKE_SERIES[lid], today)
        if f:
            signals[-1].update({k: f[k] for k in ("by", "also")}, week=f["value"], week_to=f["last"])
    n30 = None
    if geom is not None and lid in UKMTO_LANES:
        n30 = sum(1 for d, _, _ in inc if d >= (dt.date.fromisoformat(today) - dt.timedelta(days=LEAD_DAYS - 1)).isoformat())
        signals.append({"id": "sea_incidents", "label": "UKMTO incidents in the lane", "latest": n30, "day": ukmto_day, "src": "ukmto",
                        "window": LEAD_DAYS})
        fam_days.append(("sea_incidents", ukmto_day))
    health = contract.place_health(fam_days, today, generated, delays={k: TRANSIT_DELAY for k in ("transits", "hours")})
    late = {f["id"] for f in health["families"] if f["late"] or not f["day"]}
    lead_inc = None if "sea_incidents" in late else n30
    lead_tr = tr[2] if tr and tr[3] == "transits" and "transits" not in late else None
    lead_norm = tr[4] if lead_tr is not None else None
    return contract._head("lane", generated, id=lid, name=ln["name"],
                          box=({"lat": [ln["box"][0], ln["box"][1]], "lon": [ln["box"][2], ln["box"][3]]} if ln.get("box") else None),
                          shores=shores, theatres=theatres, signals=signals, tripwires=contract.place_tripwires(tripwires),
                          incidents=[{"day": d, "ll": [lo, la], "text": (words or {}).get((d, la, lo), "Incident reported to UKMTO"), "src": "ukmto", "url": UKMTO_URL,
                                      **({"id": ids[(d, la, lo)]} if (d, la, lo) in (ids or {}) else {})} for d, la, lo in inc],
                          lead=lead.lane(ln["name"], lead_inc, lead_tr, lead_norm), health=health, sources=sources or {},
                          **({"nearest": nearest} if nearest else {}))


def map_file(generated, shapes, tm):
    """data/v1/map/lanes.json: the lanes' shapes for the map layer, with their names."""
    import contract
    feats = [{"type": "Feature", "id": lid, "properties": {"name": tm["lanes"][lid]["name"]}, "geometry": g}
             for lid, g in shapes.items() if lid in tm["lanes"]]
    return contract._head("lanes", generated, type="FeatureCollection", features=feats)


def write(out_dir, data, series=None, now=None, demo=False, tripwire_rows=None, ok_last=None):
    """Writes data/v1/lane/<id>.json for every lane in theatres.json and data/v1/map/lanes.json. -> files written.
    ok_last: store.ok_last, or a stand-in in a test, for the day the UKMTO list last answered."""
    import contract
    import countrysignals as CS
    import shipreports
    now = now or dt.datetime.now(dt.timezone.utc)
    generated = data.get("generated") or now.strftime("%Y-%m-%d %H:%M UTC")
    today = now.date().isoformat()
    tm, shapes = contract._theatre_map(), load_shapes()
    if demo:
        incidents, last_ok = demo_incidents(today), (now.date() - dt.timedelta(days=1)).isoformat()
        words = {x: "Attack on a tanker near the Bab el-Mandeb" for x in incidents[:1]}
        ids = {x: shipreports.ident(n, x[0]) for x, n in zip(incidents, "21")}      # the numbers shipreports.demo gives them
    else:
        import store
        rows = store.cache_rows("ukmto_inc")
        incidents, words, ids = CS.ukmto_incidents(), incident_words(rows), incident_ids(rows)
        last_ok = ukmto_day(ok_last)
    files = {"map/lanes.json": map_file(generated, shapes, tm)}
    for lid, ln in tm["lanes"].items():
        files[f"lane/{lid}.json"] = lane_file(lid, ln, shapes.get(lid), generated, today, tm, data.get("country_index") or [],
                                              series, incidents, (tripwire_rows or {}).get(("lane", lid)), ukmto_day=last_ok, words=words, ids=ids,
                                              nearest=nearest_counted(lid, shapes, tm["lanes"], series))
    root = os.path.join(out_dir, "data", "v1")
    for rel, obj in files.items():
        bad = contract.validate(obj)
        if bad:
            raise ValueError(f"{rel}: {bad[:3]}")
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
    return len(files)


def demo_attacks(today):
    """The demo's incident in the Bab el-Mandeb as an attack, so the demo shows one in What changed."""
    d, la, lo = demo_incidents(today)[0]
    return [{"n": "2", "day": d, "lat": la, "lon": lo}]


def demo_incidents(today):
    """Two incidents for the demo render: one in the Bab el-Mandeb, one in the Gulf of Aden."""
    d = dt.date.fromisoformat(today)
    return [((d - dt.timedelta(days=3)).isoformat(), 12.6, 43.3), ((d - dt.timedelta(days=12)).isoformat(), 12.5, 47.0)]
