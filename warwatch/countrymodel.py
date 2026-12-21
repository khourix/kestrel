"""Phase 5a: each country's 30-day chance, in shadow (standard library only). docs/COUNTRY_MODEL_PLAN.md sets the rules;
warwatch/validate_country.py fits the weights (data/country_weights.json) and the signal tests (data/signal_tests.json).

    log-odds = target intercept + continent offset + country offset + UCDP history terms + sum of family weight x evidence / 5
    evidence = a family's z (stats.score_series, as the build scores a daily series) in its warning direction, 0 to 5, and 0 where
               the family has not passed its signal test for the country's continent

The build calls shadow() once a day. It appends one row per country to forward/country/log.csv, hash-chained like forward/log.csv,
with the hit chance (pulled toward the country's base rate where the codebook watched the country), the escalation-week chance
and, for the 48 countries theatres.json lists, the acts chance. Nothing here changes the page: `active` stays 0.
"""
import csv
import datetime as dt
import hashlib
import json
import math
import os

import countrysignals as CS
import escalation as E
import stats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
ROOT = os.path.dirname(HERE)
WEIGHTS = os.path.join(DATA, "country_weights.json")
TESTS = os.path.join(DATA, "signal_tests.json")
FORWARD = os.path.join(ROOT, "forward", "country", "log.csv")
KEEP = 450                       # newest points a score sees, as in the fit
READ_DAYS = KEEP + 30            # days of the record loaded: the year baseline needs 402 days, plus the lags
SCALE = {"count": "count", "share": ("share", 1.0), "level": None}
FIRES = {"firms_n20": "fires_n20", "firms_n21": "fires_n21"}
LEVELS = ("Normal", "Watch", "Elevated", "Critical")
FIELDS = ["date", "iso3", "p", "lo", "hi", "raw", "base", "level", "p_esc", "p_acts", "member", "active", "model", "prev_hash", "hash"]


def _json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


def shrink(p, base, gamma, phi):
    return max(sigmoid(logit(base) + gamma * (logit(p) - logit(base))), phi * base)


def points(vals, read, fam, spec, iso, cut):
    """One country's points for a family on or before day `cut` (ISO date), the newest KEEP. Counts read a read day with no row
    as 0; fires are the mean of the satellites read that day; shares and levels are the days with a value."""
    srcs, kind = spec["sources"], spec["kind"]
    if fam == "fires":
        days = sorted(set(read.get("firms_n20", [])) | set(read.get("firms_n21", [])))
        out = []
        for d in days:
            got = [vals.get(FIRES[s], {}).get(iso, {}).get(d, 0.0) for s in srcs if d in read.get(s, [])]
            out.append((d, sum(got) / len(got)))
    else:
        mine = vals.get(fam, {}).get(iso, {})
        if kind == "count":
            out = [(d, mine.get(d, 0.0)) for d in sorted(read.get(srcs[0], []))]
        else:
            out = sorted(mine.items())
    return [p for p in out if p[0] <= cut][-KEEP:]


def passed(tests, fam, cont):
    r = (tests or {}).get(fam, {})
    mine = r.get(cont, {}).get("pass")
    return bool(r.get("world", {}).get("pass")) if mine is None else bool(mine)


def evidence(vals, read, iso2, cont, m, tests, today):
    """{family: evidence 0..5} for the families the fit switched on."""
    out = {}
    on = set(m["joint"]["theta"]["w"]) | set(m["acts"]["theta"]["w"])
    for fam in on:
        spec = m["families"][fam]
        if not passed(tests, fam, cont):
            continue
        cut = (today - dt.timedelta(days=spec["lag"])).isoformat()
        pts = points(vals, read, fam, spec, iso2, cut)
        r = stats.score_series(pts, "daily", scale=SCALE[spec["kind"]]) if pts else None
        if r is None:
            continue
        z = r["z"] if spec["direction"] == "up" else -r["z"]
        out[fam] = min(5.0, max(0.0, z))
    return out


def history(esc_weeks, deaths_by_day, today, lag):
    """The four UCDP history terms on `today`, known `lag` days late (validate_country.history)."""
    o = today.toordinal()
    known = [w.toordinal() for w in esc_weeks if w.toordinal() + 6 <= o - lag]
    h1 = min(sum(k >= o - 365 for k in known), 3) / 3
    h3 = min(sum(k >= o - 1095 for k in known), 5) / 5
    since = min(o - max(known), 3650) if known else 3650
    lo, hi = (today - dt.timedelta(days=365)).isoformat(), (today - dt.timedelta(days=lag)).isoformat()
    n = sum(v for d, v in deaths_by_day.items() if lo <= d < hi)
    return [h1, h3, math.log1p(since) / math.log1p(3650), min(math.log1p(max(n, 0.0)) / math.log1p(10000), 1.0)]


def _z(th, task, iso3, cont, hist, ev):
    z = th["task"][task] + th["continent"].get(cont, 0.0) + th["country"].get(iso3, 0.0)
    z += sum(c * h for c, h in zip(th["hist"], hist))
    return z + sum(w * ev.get(f, 0.0) / 5.0 for f, w in th["w"].items())


def predict(m, iso3, cont, hist, ev):
    """-> dict(p, lo, hi, raw, base, level, p_esc, p_acts, member) for one country."""
    j = m["joint"]
    raw = sigmoid(_z(j["theta"], "hit", iso3, cont, hist, ev))
    base = m["base"]["hit"].get(iso3)
    sh = m["shrink"]["hit"]
    pub = (lambda q: shrink(q, base, sh["gamma"], sh["phi"])) if base is not None else (lambda q: q)
    p = pub(raw)
    bs = sorted(pub(sigmoid(_z(b, "hit", iso3, cont, hist, ev))) for b in j["boot"])
    lo, hi = (bs[int(0.05 * (len(bs) - 1))], bs[int(math.ceil(0.95 * (len(bs) - 1)))]) if bs else (p, p)
    be, se = m["base"]["esc"].get(iso3), m["shrink"]["esc"]
    q = sigmoid(_z(j["theta"], "esc", iso3, cont, hist, ev))
    p_esc = shrink(q, be, se["gamma"], se["phi"]) if be is not None else q
    member = iso3 in m["members"]
    p_acts = None
    if member:
        a, ba, sa = m["acts"]["theta"], m["base"]["acts"].get(iso3), m["shrink"]["acts"]
        q = sigmoid(_z(a, "acts", iso3, cont, hist, ev))
        p_acts = shrink(q, ba, sa["gamma"], sa["phi"]) if ba is not None else q
    return {"p": p, "lo": min(lo, p), "hi": max(hi, p), "raw": raw, "base": base, "level": LEVELS[sum(p >= b for b in m["bands"])],
            "p_esc": p_esc, "p_acts": p_acts, "member": member}


def chances(today=None, m=None, tests=None, rows=None, base=None):
    """-> {iso3: predict(...)} for every country in the table, from the record as it stands. {} without a weights file."""
    m = m or _json(WEIGHTS)
    if not m:
        return {}
    tests = tests if tests is not None else (_json(TESTS) or {}).get("tests", {})
    import countries as K
    rows = rows or K.load()
    today = today or dt.datetime.now(dt.timezone.utc).date()
    now = dt.datetime.combine(today, dt.time(12), dt.timezone.utc)
    vals, read = CS.load(base=base, now=now, days=READ_DAYS)
    esc, _ = E.build(base=base, rows=rows)
    weeks = {}
    for r in esc:
        weeks.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    deaths, _ = E.deaths(base)
    out = {}
    for r in rows:
        iso2, iso3, cont = r["iso2"], r["iso3"], r["continent"]
        hist = history(weeks.get(iso3, []), deaths.get(iso2, {}), today, m.get("known_lag", 60))
        ev = evidence(vals, read, iso2, cont, m, tests, today)
        out[iso3] = predict(m, iso3, cont, hist, ev)
    return out


def _digest(prev, row):
    body = "|".join(str(row[k]) for k in FIELDS[:-2])
    return hashlib.sha256((prev + "|" + body).encode()).hexdigest()


def _f(x):
    return "" if x is None else f"{x:.5f}"


def forward_append(per, version, day, path=None):
    """Appends one row per country for `day`, once per UTC day, each row's hash covering the previous row's."""
    path = path or FORWARD
    old = []
    try:
        with open(path, newline="") as f:
            old = list(csv.DictReader(f))
    except OSError:
        pass
    if not per or (old and old[-1]["date"] >= day):
        return 0
    prev = old[-1]["hash"] if old else "0" * 64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        if not old:
            w.writeheader()
        for iso3 in sorted(per):
            v = per[iso3]
            r = {"date": day, "iso3": iso3, "p": _f(v["p"]), "lo": _f(v["lo"]), "hi": _f(v["hi"]), "raw": _f(v["raw"]), "base": _f(v["base"]),
                 "level": v["level"], "p_esc": _f(v["p_esc"]), "p_acts": _f(v["p_acts"]), "member": int(v["member"]), "active": 0, "model": version}
            r["prev_hash"] = prev
            r["hash"] = prev = _digest(prev, r)
            w.writerow(r)
    return len(per)


def forward_verify(path=None):
    """-> (ok, first bad row number or None, rows)."""
    prev, rows = "0" * 64, []
    if not os.path.exists(path or FORWARD):
        return True, None, rows
    with open(path or FORWARD, newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 1):
            if r["prev_hash"] != prev or _digest(prev, r) != r["hash"]:
                return False, i, rows
            prev = r["hash"]
            rows.append(r)
    return True, None, rows


def shadow(today=None, path=None, base=None, keep=None, per=None):
    """The build's daily call: country chances for today to the forward record. Returns rows appended. keep: a dict that receives
    the chances, so theatremodel.py can use them without computing them again. per: today's chances when the build already
    computed them (run.py, for the theatre levels)."""
    m = _json(WEIGHTS)
    if not m:
        return 0
    today = today or dt.datetime.now(dt.timezone.utc).date()
    per = per or chances(today=today, m=m, base=base)
    if keep is not None:
        keep.update(per)
    return forward_append(per, m["version"], today.isoformat(), path=path)
