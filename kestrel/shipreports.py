"""The UK Navy's reports of trouble at sea (UKMTO), each in the right place and under a name that never changes (standard library only).

UKMTO's list gives a position, the sea's name and a sentence such as "7NM southeast of Khor Fakkan, UAE". The position is typed by hand
and is sometimes wrong: on 21 December 2026 report 259 lay in the middle of Saudi Arabia, a day later report 261 lay 490 nautical miles
east of where its own sentence put it. locate() keeps a position that agrees with the words and otherwise places the report by its words
and marks it approximate.

recent() gives the last DAYS days for data/v1/ships.json (contract.ships). They are kept in history/cache/ukmto_reports.csv, so a run
that cannot reach the list still has them.
"""
import datetime as dt
import math
import re

import geo
import lanes

DAYS = 90
OFF_WORDS = 60      # nautical miles from the spot its sentence names beyond which a position is wrong
OFF_SEA = 200       # and from the sea it names, for a sentence that names no known spot: good reports lie up to 158 out, UKMTO's "Gulf of Aden" being wide
INLAND = 10         # nautical miles inside a coast beyond which it is on land: a ship in port can lie just inside the map's coarse outline
KM = 1.852

# What the reports are named after, by the name they use: (lat, lon)
SPOTS = {
    "Al Faw": (29.97, 48.47), "Umm Qasr": (30.04, 47.93), "Basrah Oil Terminal": (29.68, 48.81), "Basra Oil Terminal": (29.68, 48.81), "Khor Al Zubair": (30.19, 47.88),
    "Mina Al Ahmadi": (29.06, 48.16), "Shuaiba": (29.04, 48.16), "Kuwait City": (29.38, 47.99), "Bushehr": (28.97, 50.83), "Kharg Island": (29.25, 50.31), "Asaluyeh": (27.47, 52.61),
    "Bandar Abbas": (27.14, 56.21), "Jubail": (27.05, 49.67), "Ras Tanura": (26.64, 50.16), "Dammam": (26.50, 50.20), "Manama": (26.23, 50.59), "Ras Laffan": (25.91, 51.59),
    "Doha": (25.29, 51.53), "Mesaieed": (24.91, 51.56), "Das Island": (25.15, 52.87), "Zirku Island": (24.88, 53.07), "Abu Dhabi": (24.52, 54.38), "Jebel Ali": (25.01, 55.06),
    "Dubai": (25.27, 55.30), "Sharjah": (25.36, 55.38), "Ajman": (25.42, 55.45), "Umm Al Quwain": (25.58, 55.57), "Ras Al Khaimah": (25.80, 55.97), "Mina Saqr": (25.98, 56.05),
    "Abu Musa": (25.88, 55.03), "Khasab": (26.20, 56.25), "Kumzar": (26.34, 56.41), "Limah": (25.94, 56.42), "Dibba": (25.62, 56.27), "Khor Fakkan": (25.34, 56.36),
    "Fujairah": (25.17, 56.36), "Kalba": (25.07, 56.36), "Shinas": (24.74, 56.47), "Sohar": (24.43, 56.70), "Muscat": (23.62, 58.59), "Ras Al Hadd": (22.53, 59.80), "Sur": (22.57, 59.53),
    "Duqm": (19.67, 57.71), "Masirah": (20.45, 58.80), "Salalah": (16.94, 54.01), "Jask": (25.64, 57.77), "Chabahar": (25.29, 60.64), "Gwadar": (25.11, 62.32), "Karachi": (24.80, 66.98),
    "Nishtun": (15.82, 52.20), "Al Ghaydah": (16.21, 52.18), "Mukalla": (14.53, 49.13), "Ash Shihr": (14.76, 49.61), "Balhaf": (13.98, 48.18), "Ahwar": (13.52, 46.72),
    "Zinjibar": (13.13, 45.38), "Aden": (12.79, 45.01), "Perim": (12.66, 43.41), "Mokha": (13.32, 43.25), "Mocha": (13.32, 43.25), "Al Mukha": (13.32, 43.25), "Al Khawkhah": (13.81, 43.25),
    "Hodeidah": (14.80, 42.93), "Al Hudaydah": (14.80, 42.93), "Salif": (15.31, 42.67), "Ras Isa": (15.12, 42.60), "Midi": (16.32, 42.81), "Jizan": (16.89, 42.54), "Jazan": (16.89, 42.54),
    "Jeddah": (21.49, 39.17), "Yanbu": (24.09, 38.05), "Assab": (13.01, 42.74), "Massawa": (15.61, 39.47), "Djibouti": (11.60, 43.15), "Berbera": (10.44, 45.01), "Bosaso": (11.29, 49.18),
    "Socotra": (12.65, 54.02), "Eyl": (7.98, 49.82), "Garacad": (6.95, 49.33), "Hobyo": (5.35, 48.53), "Mogadishu": (2.04, 45.34), "Port Sudan": (19.62, 37.22), "Suez": (29.97, 32.55),
}
# The sea a report names, as UKMTO writes it: the lane that holds it, and a point well inside that lane
SEAS = {
    "Strait of Hormuz": ("hormuz", (26.55, 56.45)), "Gulf of Oman": ("gulf_of_oman", (24.80, 58.00)), "Persian Gulf": ("persian_gulf", (27.00, 51.50)), "Arabian Gulf": ("persian_gulf", (27.00, 51.50)),
    "Northern Arabian Gulf": ("persian_gulf", (29.00, 49.50)), "Central Arabian Gulf": ("persian_gulf", (26.80, 51.60)), "Southern Arabian Gulf": ("persian_gulf", (25.40, 54.20)),
    "Gulf of Aden": ("gulf_of_aden", (12.50, 47.50)), "Bab el Mandeb": ("bab_el_mandeb", (12.60, 43.35)), "Red Sea": ("red_sea", (19.50, 38.80)), "Southern Red Sea": ("red_sea", (15.00, 41.70)),
    "Northern Red Sea": ("red_sea", (25.50, 35.80)), "Arabian Sea": ("arabian_sea", (16.50, 56.50)),
}
_WAYS = {"n": 0, "ne": 45, "e": 90, "se": 135, "s": 180, "sw": 225, "w": 270, "nw": 315}
_FAR = re.compile(r"(\d+(?:\.\d+)?)\s?(?:NM|nautical miles?)\s+(?:to the\s+)?(north|south|east|west|[NSEW]{1,2}\b)(?:[\s-]*(east|west))?\s+(?:of|off)\s+(?:the\s+)?(.{3,60})", re.I)
_NEAR = re.compile(r"\b(?:in the vicinity of|vicinity|alongside|off the coast of|off|near|at)\s+(?:the\s+)?(.{3,60})", re.I)


def _spot(text):
    """(lat, lon) of the known spot a phrase begins with, or None."""
    text = re.sub(r"[-\s]+", " ", text).lower()
    return next((SPOTS[n] for n in sorted(SPOTS, key=len, reverse=True) if re.match(re.escape(n.lower()) + r"\b", text)), None)


def said(text):
    """Where the sentence puts it -> ((lat, lon), whether it gives a distance and a direction), or (None, False) when it names no spot
    this file knows. A spot named alone ("alongside Jizan oil terminal") can also be the port a ship was bound for."""
    m = _FAR.search(text or "")
    at, way = (_spot(m[4]), (m[2][0] + (m[3] or "")[:1] if len(m[2]) > 2 else m[2]).lower()) if m else (None, "")
    if at and way in _WAYS:
        far, turn = float(m[1]) / 60, math.radians(_WAYS[way])
        la = at[0] + far * math.cos(turn)
        return (round(la, 3), round(at[1] + far * math.sin(turn) / math.cos(math.radians(la)), 3)), True
    return next((x for x in (_spot(m[1]) for m in _NEAR.finditer(text or "")) if x), None), False


def _apart(la, lo, la2, lo2):
    """Nautical miles between two points."""
    a, b = math.radians(la), math.radians(la2)
    x = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(lo2 - lo) / 2) ** 2
    return 2 * 3440.1 * math.asin(math.sqrt(x))


def _edge(lon, lat, ring):
    """Nautical miles from a point to the nearest side of a ring of [lon, lat]."""
    k, best = math.cos(math.radians(lat)), 9e9
    for a, b in zip(ring, ring[1:]):
        ax, ay, bx, by = (a[0] - lon) * k, a[1] - lat, (b[0] - lon) * k, b[1] - lat
        dx, dy = bx - ax, by - ay
        n = dx * dx + dy * dy
        t = 0 if not n else max(0, min(1, -(ax * dx + ay * dy) / n))
        best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best * 60


_LAND = {}


def _land():
    """Every country's outline as (west, south, east, north, ring), read once; [] where the basemap is missing."""
    if "rings" not in _LAND:
        topo = geo.load()
        _LAND["rings"] = [(min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r), r)
                          for _, _, rings in (geo.countries(topo) if topo else []) for r in rings]
    return _LAND["rings"]


def on_land(lat, lon):
    """Whether a point lies more than INLAND nautical miles inside a country."""
    return any(w <= lon <= e and s <= lat <= n and lanes._in_ring(lon, lat, r) and _edge(lon, lat, r) > INLAND for w, s, e, n, r in _land())


def _from_sea(lat, lon, sea):
    """Nautical miles from a point to a named sea, 0 inside it, None for a name that is no sea here ("UKMTO VRA")."""
    g = lanes.load_shapes().get(SEAS[sea][0]) if sea in SEAS else None
    if not g:
        return None
    if lanes.contains(g, lon, lat):
        return 0
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return min(_edge(lon, lat, r) for p in polys for r in p)


def locate(lat, lon, sea="", text=None):
    """-> (lat, lon, whether it was placed by its words). text None: only the sea's name is known (a report the list has dropped), and
    then only a position on land is moved, since the sea can be the word that is wrong."""
    spot, measured = said(text)
    if measured and _apart(lat, lon, *spot) > OFF_WORDS:
        return *spot, True
    if on_land(lat, lon) or text is not None and (_from_sea(lat, lon, sea) or 0) > OFF_SEA:
        to = spot or (SEAS[sea][1] if sea in SEAS else None)
        if to:
            return *to, True
    return lat, lon, False


NUMBER = re.compile(r"^\d{1,4}$")       # UKMTO counts its reports from 1 each year; its list has once held a row under an eight-digit number


def ident(number, day):
    """A report's id, the same on every run. The year is in it because the numbers begin again each January."""
    return f"ukmto-{day[:4]}-{number}"


# ------------------------------------------------------------------ the last 90 days
KEPT = "ukmto_reports"
FIELDS = ("n", "d", "k", "v", "loc", "lat", "lon", "ap", "tx")


def keep(rows, today, days=DAYS):
    """Folds the list's reports (osint.parse_ukmto) into history/cache/ukmto_reports.csv, one row for each number, and drops the ones older
    than `days`. -> the rows kept, newest first."""
    import store
    since = (dt.date.fromisoformat(today) - dt.timedelta(days=days - 1)).isoformat()
    have = {ident(r[0], r[1]): list(r) for r in store.cache_rows(KEPT) if len(r) == len(FIELDS)}
    for x in sorted(rows, key=lambda x: x["d"]):      # a number the list holds under two days counts on the newest
        if NUMBER.match(x.get("n") or ""):
            have[ident(x["n"], x["d"])] = [x["n"], x["d"], x["k"], x["v"], x["loc"], f"{x['lat']:.3f}", f"{x['lon']:.3f}", "1" if x.get("ap") else "", x.get("tx") or ""]
    out = sorted((r for r in have.values() if since <= r[1] <= today), key=lambda r: (r[1], int(r[0])), reverse=True)
    if rows:
        store.cache_rows_save(KEPT, out)
    return out


def recent(today, fetch=None):
    """The last DAYS days' reports, from UKMTO's list or, when it does not answer, as last kept."""
    import osint
    try:
        rows = osint.parse_ukmto((fetch or osint.ukmto_all)(), dt.date.fromisoformat(today), DAYS)
    except Exception as e:      # noqa: BLE001
        print("ship reports: UKMTO's list did not answer:", str(e)[:120])
        rows = []
    return keep(rows, today)


def where(sea, text):
    """"7 nautical miles southeast of Khor Fakkan, UAE" as the report says it, else the sea it names, else ""."""
    m = _FAR.search(text or "")
    if m:
        way = {"n": "north", "s": "south", "e": "east", "w": "west"}
        first = m[2].lower() if len(m[2]) > 2 else way.get(m[2][0].lower(), "")
        then = (m[3] or "").lower() if len(m[2]) > 2 else way.get(m[2][1:].lower(), "")
        return f"{m[1]} nautical mile{'' if m[1] == '1' else 's'} {first}{then} of {re.split(r'[.;]| while | when | after ', m[4])[0].strip(' ,')}"
    if not sea or "VRA" in sea:     # the whole reporting area, which names no place
        return ""
    name = lanes.PLACE_WORD.get(sea, "the " + sea)
    return name[0].upper() + name[1:]


def tidy(text):
    """The report's own sentences, without the advice every report ends with."""
    text = re.split(r"\s*(?:All )?[Vv]essels are advised|\s*Authorities are investigating", text or "")[0].strip()
    return re.sub(r"(\d)\s?NM\b", r"\1 nautical miles", text)


def rows(kept, shapes=None):
    """ships.json's reports from keep()'s rows, newest first."""
    import osint
    shapes, out = shapes or lanes.load_shapes(), []
    for n, day, kind, ship, sea, lat, lon, ap, text in kept:
        la, lo = float(lat), float(lon)
        lane, th = lanes.lane_at(la, lo, shapes), osint.theatre_at(la, lo)
        row = {"id": ident(n, day), "n": int(n), "ll": [lo, la], "day": day,
               "what": f"{lanes.INCIDENT_WORD.get(kind, 'Incident with')} {lanes.VESSEL_WORD.get(ship.split(' ')[0], 'a ship')}",
               "attack": kind == "Attack", "where": where(sea, text), "text": tidy(text), "url": lanes.UKMTO_URL}
        if ap:
            row["approx"] = 1
        if lane:
            row["lane"] = lane
        if th and th != "global":
            row["theatre"] = th
        out.append(row)
    return out


def demo(today):
    """The demo's two incidents (lanes.demo_incidents) as reports, the second placed by its words."""
    (d1, la1, lo1), (d2, la2, lo2) = lanes.demo_incidents(today)
    return [["2", d1, "Attack", "Tanker", "Bab el Mandeb", str(la1), str(lo1), "", "UKMTO has received a report of an incident within the Bab el Mandeb. A tanker was struck by an unknown projectile."],
            ["1", d2, "Suspicious Activity", "Cargo", "Gulf of Aden", str(la2), str(lo2), "1", "UKMTO has received a report of an incident 100NM east of Aden, Yemen."]]
