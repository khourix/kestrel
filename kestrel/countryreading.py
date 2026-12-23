"""A reading and a level for every country, from its own signals against its own history (docs/COUNTRY_LINES_PLAN.md,
KESTREL_SPEC.md section 6.2). Standard library only, like engine.py.

Each country family (countryfamilies.FAMILIES) becomes one series row in the shape engine.theatre_composite reads, scored by
stats.score_series with the family's scale, so the engine treats a country signal exactly as it treats a theatre's. A family
joins the reading only when its signal test passed where the country is (the join rule below); the rest are context numbers,
shown with their usual but never moving the reading. UCDP deaths are always context. Weights are equal across the five
domains; a domain with no live series drops out, and a country needs two live domains, the engine's rule. The lines are the
engine's calm-world simulation on the country's own shape.

Nothing here is shown until the country gate passes (check 1 of the plan, KESTREL_SPEC.md K2b): `shown` is true only when
data/country_weights.json holds "reading_active": 1. Until then every day's reading still goes to forward/country/reading.csv,
hash-chained, so the gate and the later checks read a record nobody could edit.

    rows(record, iso3, continent, tests)   -> (engine rows, roles)
    read(record, iso3, continent, tests)   -> the Reading of section 5.4
    trend(record, iso3, continent, tests)  -> [[day, score or None]] over the last 30 days
    read_all(record, tests, today)         -> {iso3: Reading} for every country
    append_forward(readings, day)          -> rows appended to forward/country/reading.csv
"""
import csv
import datetime as dt
import hashlib
import json
import os

import config as C
import countryfamilies as CF
from countrysignals import SEEN_ONLY
import engine
import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TESTS = os.path.join(HERE, "data", "signal_tests.json")
WEIGHTS_FILE = os.path.join(HERE, "data", "country_weights.json")
FORWARD = os.path.join(ROOT, "forward", "country", "reading.csv")
FIELDS = ["day", "iso3", "reading", "level", "zc", "live", "active", "prev_hash", "hash"]

EQUAL = {d: 0.2 for d in C.DOMAINS}   # equal weights (COUNTRY_LINES_PLAN.md, decided 20 December 2026)
STALE_DAYS = 7       # a family whose newest value is older than this is not live that day
KEEP = 450           # newest points a score may see, as validate.py and validate_country.py
TREND_DAYS = 30
RECORD_DAYS = KEEP + TREND_DAYS   # days of the record the build loads: a score sees KEEP, the trend goes back TREND_DAYS more
FIRES = {"firms_n20": "fires_n20", "firms_n21": "fires_n21"}   # stored per satellite; a day's fires are the mean of those read
FAMS = [f for f in CF.FAMILIES if CF.domain(f)]   # sight-only families never become rows


# ---- the record ----------------------------------------------------------------------------------------------------

def points(record, family, iso2, end=None):
    """One country's daily points for a family, oldest first, up to `end` (a day, inclusive), at most KEEP. A count reads a
    read day with no row as 0; fires are the mean of the satellites read that day; a share or level has a point only where it
    was given. A family the page shows only where the country has a row (countrysignals.SEEN_ONLY) has no points without one.
    record: countrysignals.load()'s (values, days read)."""
    vals, read = record
    srcs, kind = CF.sources(family), CF.kind(family)
    if family in SEEN_ONLY and not vals.get(family, {}).get(iso2):
        return []   # no port, no ENTSO-E report, no NOTAM, no rotation reading, no UKMTO incident: no series, as on the page
    end = end or "9999"
    if family == "fires":
        sets = {s: set(read.get(s, [])) for s in FIRES}
        days = sorted(d for d in sets["firms_n20"] | sets["firms_n21"] if d <= end)
        out = []
        for d in days:
            got = [vals.get(FIRES[s], {}).get(iso2, {}).get(d, 0.0) for s in FIRES if d in sets[s]]
            if got:
                out.append((d, sum(got) / len(got)))
        return out[-KEEP:]
    mine = vals.get(family, {}).get(iso2, {})
    days = [d for d in read.get(srcs[0], []) if d <= end]
    if kind == "count":
        return [(d, mine.get(d, 0.0)) for d in days][-KEEP:]
    return [(d, mine[d]) for d in days if d in mine][-KEEP:]


def flat(pts):
    """True when a window holds one value all through: for a count, a window of zeros (the source never saw anything there)."""
    return len({v for _, v in pts}) <= 1


def _fresh(pts, today):
    if not pts:
        return False
    t = dt.date.fromisoformat(today) if isinstance(today, str) else today
    return dt.date.fromisoformat(pts[-1][0]) >= t - dt.timedelta(days=STALE_DAYS)


# ---- the join rule -------------------------------------------------------------------------------------------------

def load_tests(path=None):
    with open(path or TESTS, encoding="utf-8") as f:
        return json.load(f)["tests"]


def test_of(tests, family, continent):
    """-> {pass: True | False | None, where: 'AF' | 'world' | ''}: the continent's result, the world's when the continent's is
    null (fewer than 20 weeks with a reading), and pass None with where '' for a family the file does not list."""
    t = tests.get(family)
    if not t:
        return {"pass": None, "where": ""}
    own = t.get(continent) or {}
    if own.get("pass") is not None:
        return {"pass": own["pass"], "where": continent}
    w = t.get("world") or {}
    return {"pass": w.get("pass"), "where": "world"}


def role(tests, family, continent):
    """'reading' when the family joins (its test passed where the country is), 'context' otherwise, 'sight' for a family
    with no domain. UCDP deaths are context everywhere, always."""
    if not CF.domain(family):
        return "sight"
    if family in CF.ALWAYS_CONTEXT:
        return "context"
    return "reading" if test_of(tests, family, continent)["pass"] is True else "context"


# ---- the reading ---------------------------------------------------------------------------------------------------

def rows(record, iso3, continent, tests, iso2=None, today=None, end=None, asof=None):
    """-> (engine rows, roles). One row per family with a domain: id '<family>.<iso3 lower>', theatre iso3, domain,
    direction, lag, kind 'daily', points and score (stats.score_series with the family's scale; a context number's level has a
    floor, countryfamilies.shown_scale), and scored False for a context number so the engine skips it. A family whose newest point is older than STALE_DAYS before `today` gets no score.
    end: score as of this day (the points up to it), for the trend. asof: score as the build would have on this day, each
    family from its points on or before asof minus its usual delay (validate_country.points_of's rule), for the checks."""
    iso2 = iso2 or _iso2(iso3)
    today = today or asof or end or dt.datetime.now(dt.timezone.utc).date().isoformat()
    out, roles = [], {}
    for f in FAMS:
        roles[f] = role(tests, f, continent)
        stop = (dt.date.fromisoformat(asof) - dt.timedelta(days=CF.delay(f))).isoformat() if asof else end
        pts = points(record, f, iso2, stop)
        # live: its newest point at most STALE_DAYS older than the newest it could have (today or asof, minus its delay),
        # and not one value all through (COUNTRY_LINES_PLAN.md, 20 December 2026: a source that never sees a place is not watching it)
        # review of K2b: live freshness is judged against today minus the family's delay, the rule the checks use, so a family
        # that runs late by design (port calls, 8 days) reads live in the build as it did in check 1
        ref = stop if asof else (dt.date.fromisoformat(today) - dt.timedelta(days=CF.delay(f))).isoformat()
        scale = CF.SCALE[CF.kind(f)] if roles[f] == "reading" else CF.shown_scale(f)
        score = (stats.score_series(pts, "daily", scale=scale)
                 if pts and _fresh(pts, ref) and not flat(pts) else None)
        out.append({"id": f"{f}.{iso3.lower()}", "family": f, "theatre": iso3, "domain": CF.domain(f), "direction": CF.direction(f),
                    "lag": CF.lagging(f), "kind": "daily", "points": pts, "score": score, "scored": roles[f] == "reading"})
    return out, roles


def directed(row):
    """A row's z in its warning direction (up is worse), or None when not scored."""
    if not row["score"]:
        return None
    z = row["score"]["z"]
    return {"up": z, "down": -z}.get(row["direction"], abs(z))   # as engine.theatre_items reads a direction


def colour_on(path=None):
    """True once a country level has shown skill (docs/ROLLUP_PLAN.md: a test-day AUC of 0.60 or more, its interval above the
    shifted control), recorded as "level_colour": 1 in data/country_weights.json by the PR that reads the study. Until then a
    shown level is drawn as an outline on the map and a grey chip with its word (Anthony's choice, 21 December 2026)."""
    try:
        with open(path or WEIGHTS_FILE, encoding="utf-8") as f:
            return json.load(f).get("level_colour") == 1
    except (OSError, ValueError):
        return False


def _weights_active(path=None):
    try:
        with open(path or WEIGHTS_FILE, encoding="utf-8") as f:
            return json.load(f).get("reading_active") == 1
    except (OSError, ValueError):
        return False


def calib(path=None):
    """The pooled calibration (mu, kappa) for engine.thresholds from country_weights.json's reading_calib, or (0, 1) when there
    is none. COUNTRY_LINES_PLAN.md allows one, fitted on calm country-days before 1 April 2025, and only if it passes check 1."""
    try:
        with open(path or WEIGHTS_FILE, encoding="utf-8") as f:
            c = json.load(f).get("reading_calib")
    except (OSError, ValueError):
        c = None
    return (float(c[0]), float(c[1])) if c else (0.0, 1.0)


def from_rows(rs, iso3, weights=EQUAL, shown=None, cal=None, with_shape=False):
    """The Reading of section 5.4 from rows() (without the trend). with_shape adds _shape, the engine's calm-world key, for
    tools/country-lines-check.py; the build never asks for it."""
    cal = calib() if cal is None else cal
    res, _ = engine.theatre_composite(rs, iso3, weights, cal)
    shown = _weights_active() if shown is None else shown
    doms = res["doms"]
    live = [d for d in C.DOMAINS if doms[d]["z"] is not None]
    parts = sorted(({"id": d, "z": round(doms[d]["z"], 3), "contrib": doms[d]["contrib"],
                     "series": [r["id"] for r in rs if r["domain"] == d and r["scored"] and r["score"]]} for d in live),
                   key=lambda p: -p["z"])
    out = {"shown": bool(shown), "score": res["score"], "level": res["level"] if res["score"] is not None else None,
           "lines": dict(zip(("watch", "elevated", "critical"), res["lines"])) if res.get("lines") else None,
           "pctl": res.get("pctl"), "basis": res.get("basis") or "", "domains": parts,
           "missing": [d for d in C.DOMAINS if d not in live], "zc": res.get("zc"), "trend": []}
    if res["score"] is None:
        out["why"] = why(live)
    if with_shape:
        out["_shape"] = [[d, [list(x) for x in doms[d]["shape"]] if d in live else []] for d in C.DOMAINS]
    return out


GROUP_WORD = {"information": "the news", "geospatial": "physical signals", "logistics": "its ports and power",
              "financial": "its markets", "behavioral": "how people move"}


def why(live):
    """'Not enough to read: only the news is watched here.' A reading needs two live domains."""
    if not live:
        return "Not enough to read: no signal in the reading is live here."
    return f"Not enough to read: only {GROUP_WORD.get(live[0], live[0])} {'is' if live[0] != 'geospatial' else 'are'} watched here."


def read(record, iso3, continent, tests, weights=EQUAL, iso2=None, today=None, shown=None, cal=None):
    """-> the Reading dict of section 5.4 (trend left empty; trend() fills it)."""
    rs, _ = rows(record, iso3, continent, tests, iso2, today)
    return from_rows(rs, iso3, weights, shown, cal)


def trend(record, iso3, continent, tests, days=TREND_DAYS, iso2=None, today=None, weights=EQUAL, parts=None):
    """-> [[day, score or None]] for the last `days` days, oldest first, each day scored from its own points (as contract.trend
    rebuilds a theatre's). parts: a dict that gets each domain's z on those days ({domain: [z or None]}), for the build-up chart."""
    t = dt.date.fromisoformat(today) if today else dt.datetime.now(dt.timezone.utc).date()
    cal = calib()
    out = []
    for k in range(days - 1, -1, -1):
        d = (t - dt.timedelta(days=k)).isoformat()
        rs, _ = rows(record, iso3, continent, tests, iso2, today=d, end=d)
        res, _ = engine.theatre_composite(rs, iso3, weights, cal)
        out.append([d, res["score"]])
        if parts is not None:
            for x in C.DOMAINS:
                z = res["doms"][x]["z"]
                parts.setdefault(x, []).append(None if z is None else round(z, 2))
    return out


def signal_fields(rs, roles, tests, continent):
    """{family: the CountrySignal additions of section 5.4}: role, test, group, z (in the warning direction), direction,
    live (the series has a score here: fresh and not one value all through) and base (the usual it was read against). A family that is context by rule (UCDP deaths)
    gets test {pass: None, where: 'always'}, so the app can say why it is never tested."""
    out = {}
    for r in rs:
        f = r["family"]
        t = {"pass": None, "where": "always"} if f in CF.ALWAYS_CONTEXT else test_of(tests, f, continent)
        z = directed(r)
        out[f] = {"role": roles[f], "test": t, "group": CF.group(f), "z": None if z is None else round(z, 2), "direction": CF.direction(f),
                  "live": r["score"] is not None, "base": base(r["score"])}
    for f in CF.FAMILIES:
        if f not in out:
            out[f] = {"role": "sight", "test": {"pass": None, "where": ""}, "group": None, "z": None, "direction": CF.direction(f), "live": False,
                      "base": None}
    return out


def base(score):
    """The usual the z was read against, for the Signal page's bands (KESTREL_SPEC.md 8.7): {median, sd, n, how} of the 7-day
    means in its baseline (stats._score_daily), or None when the series has no score or no baseline here."""
    if not score or score.get("base_sd") is None:
        return None
    return {"median": round(score["base_med"], 3), "sd": round(score["base_sd"], 3), "n": score["base_n"], "how": score["method"]}


def _iso2(iso3):
    import countries as K
    for r in K.load():
        if r["iso3"] == iso3:
            return r["iso2"]
    raise KeyError(iso3)


def read_all(record, tests=None, today=None, with_trend=True, shown=None, countries=None):
    """-> {iso3: {"reading": Reading, "signals": signal_fields, "days": {domain: [z or None], as the trend's days}}} for every country
    in countries.csv (or `countries`, rows with iso2, iso3 and continent)."""
    import countries as K
    tests = load_tests() if tests is None else tests
    today = today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    shown = _weights_active() if shown is None else shown
    out = {}
    for r in countries or K.load():
        rs, roles = rows(record, r["iso3"], r["continent"], tests, r["iso2"], today)
        rd, parts = from_rows(rs, r["iso3"], shown=shown), {}
        if with_trend:
            rd["trend"] = trend(record, r["iso3"], r["continent"], tests, iso2=r["iso2"], today=today, parts=parts)
        out[r["iso3"]] = {"reading": rd, "signals": signal_fields(rs, roles, tests, r["continent"]), "days": parts}
    return out


# ---- the forward record ------------------------------------------------------------------------------------------

def _digest(prev, row):
    body = "|".join(str(row[k]) for k in FIELDS[:-2])
    return hashlib.sha256((prev + "|" + body).encode()).hexdigest()


def _f(x, n=1):
    return "" if x is None else f"{x:.{n}f}"


def append_forward(readings, day, path=None, active=None):
    """Appends one row per country for `day` to forward/country/reading.csv, once per UTC day, each row's hash covering the
    previous row's (the chain forward/log.csv uses). active: 1 once the gate passed (reading_active), else 0."""
    path = path or FORWARD
    old = []
    try:
        with open(path, newline="") as f:
            old = list(csv.DictReader(f))
    except OSError:
        pass
    if not readings or (old and old[-1]["day"] >= day):
        return 0
    act = (1 if _weights_active() else 0) if active is None else int(active)
    prev = old[-1]["hash"] if old else "0" * 64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not old
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        n = 0
        for iso3 in sorted(readings):
            rd = readings[iso3]["reading"] if "reading" in readings[iso3] else readings[iso3]
            row = {"day": day, "iso3": iso3, "reading": _f(rd["score"]), "level": rd["level"] or "", "zc": _f(rd.get("zc"), 3),
                   "live": len(rd["domains"]), "active": act}
            row["prev_hash"] = prev
            row["hash"] = prev = _digest(prev, row)
            w.writerow(row)
            n += 1
    return n


def forward_verify(path=None):
    """-> (ok, first bad row number or None, rows)."""
    prev, out = "0" * 64, []
    if not os.path.exists(path or FORWARD):
        return True, None, out
    with open(path or FORWARD, newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 1):
            if r["prev_hash"] != prev or _digest(prev, r) != r["hash"]:
                return False, i, out
            prev = r["hash"]
            out.append(r)
    return True, None, out


# ---- the demo ------------------------------------------------------------------------------------------------------

DEMO_DAY = "2026-12-11"


def demo():
    """A synthetic record for run.py --demo, which reads nothing from the network: 460 days for three countries. Iran's
    news and fires climb in the last week, the DR Congo stays near its usual, and Tuvalu has only the news. Clearly not real."""
    import math
    end = dt.date.fromisoformat(DEMO_DAY)
    days = [(end - dt.timedelta(days=459 - i)).isoformat() for i in range(460)]
    stored = {"news_conflict", "news_preforce", "tr_conflict", "tr_preforce", "fires_n20", "fires_n21", "air_aircraft",
              "air_badgps", "net_blocked", "port_calls", "air_mil"}
    vals = {m: {} for m in stored | {"news_events", "tr_events", "net_tests"}}
    for iso, k, rise in (("IR", 3.0, True), ("CD", 1.0, False), ("TV", 0.1, False)):
        for i, d in enumerate(days):
            wave = 1 + 0.1 * math.sin(i / 7)
            late = rise and i >= 453
            for m in stored:
                if iso == "TV" and not m.startswith(("news", "tr_")):
                    continue
                base = {"news_conflict": 40, "news_preforce": 12, "tr_conflict": 30, "tr_preforce": 9, "fires_n20": 50, "fires_n21": 48,
                        "air_aircraft": 900, "air_badgps": 0.02, "net_blocked": 0.03, "port_calls": 30, "air_mil": 6}[m] * k * wave
                if late and m in ("news_conflict", "news_preforce", "tr_conflict", "fires_n20", "fires_n21", "air_badgps"):
                    base *= 3.5
                vals[m].setdefault(iso, {})[d] = round(base + (i * 7919 % 13) / 13 * 0.05 * base, 3)
    read = {s: days for s in ("gdelt", "gdelt_tr", "firms_n20", "firms_n21", "gpsjam", "ooni", "portwatch", "adsb")}
    return vals, read
