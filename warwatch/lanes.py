#!/usr/bin/env python3
"""Sea lanes as places (KESTREL_SPEC.md sections 5.6 and 6.5): data/v1/lane/<id>.json and data/v1/map/lanes.json. Standard
library only.

A lane's shape comes from warwatch/data/lanes.geojson (tools/lanes-build.py, committed): a chokepoint keeps its box in
theatres.json, a sea is Natural Earth's polygon within 200 nautical miles of its listed shores. Its file carries its
shores with their level and Now word, the theatres that list it, its signals (ships through the strait, from the theatre
series the build already reads; UKMTO incidents inside the shape), its tripwires (tells.evaluate_places: sea warnings and
dark share, not watched until their lane series are built in K4b), the UKMTO incidents of the last 90 days, a lead and
its health. A lane has no reading (COUNTRY_LINES_PLAN.md, "Left out").
"""
import datetime as dt
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SHAPES = os.path.join(HERE, "data", "lanes.geojson")
INCIDENT_DAYS = 90
LEAD_DAYS = 30
UKMTO_URL = "https://www.ukmto.org/recent-incidents"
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


def incidents_in(geom, incidents, today, days=INCIDENT_DAYS):
    """UKMTO incidents [(day, lat, lon)] inside the shape in the last `days` days, newest first."""
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=days - 1)).isoformat()
    return sorted(((d, la, lo) for d, la, lo in incidents if cut <= d <= today and contains(geom, lo, la)), reverse=True)


def transits(series, lane):
    """(series id, points, the last 7 days as a share of the 90 days before) for a chokepoint's ships, from the theatre
    series the build reads (GFW vessel-hours, else PortWatch transits), or None."""
    frag = CHOKE_SERIES.get(lane)
    if not frag:
        return None
    by = {s["id"]: s for s in series or []}
    for sid in (f"choke_{frag}", f"portwatch_{frag}"):
        s = by.get(sid)
        pts = [(d[:10], v) for d, v in (s or {}).get("points") or []]
        if len(pts) < 30:
            continue
        recent, base = [v for _, v in pts[-7:]], [v for _, v in pts[-97:-7]]
        med = statistics.median(base) if base else 0
        return sid, pts, (statistics.fmean(recent) / med if med else None)
    return None


def lane_file(lid, ln, geom, generated, today, tm, index, series=None, incidents=(), tripwires=None, sources=None):
    """One lane's file (section 5.6). index: countries.json rows (level and now join a shore only when the row has them)."""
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
    if tr:
        sid, pts, share = tr
        signals.append({"id": "transits", "label": "Ships through the strait", "latest": pts[-1][1], "day": pts[-1][0], "src": sid,
                        "usual_share": None if share is None else round(share, 3)})
        fam_days.append(("transits", pts[-1][0]))
    if geom is not None:
        n30 = sum(1 for d, _, _ in inc if d >= (dt.date.fromisoformat(today) - dt.timedelta(days=LEAD_DAYS - 1)).isoformat())
        signals.append({"id": "sea_incidents", "label": "UKMTO incidents in the lane", "latest": n30, "day": today, "src": "ukmto",
                        "window": LEAD_DAYS})
    else:
        n30 = None
    return contract._head("lane", generated, id=lid, name=ln["name"],
                          box=({"lat": [ln["box"][0], ln["box"][1]], "lon": [ln["box"][2], ln["box"][3]]} if ln.get("box") else None),
                          shores=shores, theatres=theatres, signals=signals, tripwires=tripwires or [],
                          incidents=[{"day": d, "ll": [lo, la], "text": "Incident reported to UKMTO", "src": "ukmto", "url": UKMTO_URL}
                                     for d, la, lo in inc],
                          lead=lead.lane(ln["name"], n30, tr[2] if tr else None),
                          health=contract.place_health(fam_days, today, generated), sources=sources or {})


def map_file(generated, shapes, tm):
    """data/v1/map/lanes.json: the lanes' shapes for the map layer, with their names."""
    import contract
    feats = [{"type": "Feature", "id": lid, "properties": {"name": tm["lanes"][lid]["name"]}, "geometry": g}
             for lid, g in shapes.items() if lid in tm["lanes"]]
    return contract._head("lanes", generated, type="FeatureCollection", features=feats)


def write(out_dir, data, series=None, now=None, demo=False, tripwire_rows=None):
    """Writes data/v1/lane/<id>.json for every lane in theatres.json and data/v1/map/lanes.json. -> files written."""
    import contract
    import countrysignals as CS
    now = now or dt.datetime.now(dt.timezone.utc)
    generated = data.get("generated") or now.strftime("%Y-%m-%d %H:%M UTC")
    today = now.date().isoformat()
    tm, shapes = contract._theatre_map(), load_shapes()
    incidents = [] if demo else CS.ukmto_incidents()
    if demo:
        incidents = demo_incidents(today)
    files = {"map/lanes.json": map_file(generated, shapes, tm)}
    for lid, ln in tm["lanes"].items():
        files[f"lane/{lid}.json"] = lane_file(lid, ln, shapes.get(lid), generated, today, tm, data.get("country_index") or [],
                                              series, incidents, (tripwire_rows or {}).get(("lane", lid)))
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


def demo_incidents(today):
    """Two incidents for the demo render: one in the Bab el-Mandeb, one in the Gulf of Aden."""
    d = dt.date.fromisoformat(today)
    return [((d - dt.timedelta(days=3)).isoformat(), 12.6, 43.3), ((d - dt.timedelta(days=12)).isoformat(), 12.5, 47.0)]
