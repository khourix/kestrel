"""A forecast made for the theatre itself, from the summed deaths of its core countries (standard library only).
docs/THEATRE_FORECAST_PLAN.md set the rules, docs/THEATRE_FORECAST.md has the test, and tools/theatre-forecast-study.py --fit
writes data/theatre_forecast.json.

    size   how many deaths in organised violence the next 13 weeks bring: the chance of 25, 250 and 2,500 or more, and the range
           that held four in five past outcomes. It carried what follows from size well on the test years.
    jump   the chance that a week starting in the next four is an escalation week for the theatre's total (escalation.py's rule on
           the sum). It beat the old theatre chance and the theatre's own rate, and failed the test on timing: on trial.

Both read UCDP as soon as a month is in the country record, on the weeks since 1989. shadow() appends one row per theatre and
day to forward/theatre/forecast.csv, hash-chained like forward/log.csv. Nothing here sets a level.
"""
import bisect
import csv
import datetime as dt
import hashlib
import json
import math
import os
import statistics

import escalation as E

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "data", "theatre_forecast.json")
FORWARD = os.path.join(os.path.dirname(HERE), "forward", "theatre", "forecast.csv")
START = dt.date(1989, 1, 2)      # the first Monday of UCDP's record
SIZES = (25, 250, 2500)
AHEAD = 4                        # weeks ahead of the jump
FIRST = 60                       # the first Monday the fit and the usual rate count from
CAP = 520                        # weeks since the last escalation week, at most
LATE = 80                        # days: with nothing newer read than this, there is no forecast
FIELDS = ["date", "theatre", "core", "known", "p25", "p250", "p2500", "lo", "hi", "jump", "usual", "model", "prev_hash", "hash"]


def known_weeks(read):
    """How many whole weeks since START are in the record without a gap: the week of the first day not read ends the count."""
    d = START
    while d.isoformat() in read:
        d += dt.timedelta(days=1)
    return (d - START).days // 7


def weekly(by_day, n):
    """[deaths] for the first n weeks since START."""
    out = [0.0] * n
    for day, v in by_day.items():
        k = (dt.date.fromisoformat(day) - START).days // 7
        if 0 <= k < n:
            out[k] += v
    return out


def escalation_weeks(w):
    """escalation.py's rule on a weekly row, one flag a week."""
    return [j >= E.WEEKS_BEFORE and v >= E.MIN_DEATHS and v >= E.TIMES_MEDIAN * statistics.median(w[j - E.WEEKS_BEFORE:j])
            for j, v in enumerate(w)]


def features(w, e):
    """What both forecasts read, from every known week: the log of deaths in 52, 13 and 4 weeks, escalation weeks in one and three
    years, weeks since the last one, and whether the last weeks ran above or below the longer ones."""
    log = math.log1p
    d52, d13, d4 = sum(w[-52:]), sum(w[-13:]), sum(w[-4:])
    last = max((j for j, x in enumerate(e) if x), default=None)
    since = CAP if last is None else min(len(w) - last, CAP)
    return [log(d52), log(d13), log(d4), log(sum(e[-52:])), log(sum(e[-156:])), log(since), log(d4 * 13) - log(d13), log(d13 * 4) - log(d52)]


def usual(e, pooled):
    """The share of past Mondays followed by an escalation week within four weeks, with one year of the all-theatre rate."""
    at = range(FIRST, len(e) - AHEAD + 1, 2)
    return (sum(any(e[j:j + AHEAD]) for j in at) + 26 * pooled) / (len(at) + 26)


def _at(xs, row, x):
    """Between the two nearest points of the fitted table."""
    i = min(max(bisect.bisect_right(xs, x) - 1, 0), len(xs) - 2)
    f = min(max((x - xs[i]) / (xs[i + 1] - xs[i]), 0.0), 1.0)
    return row[i] + f * (row[i + 1] - row[i])


def predict(w, m):
    """-> {"p": {25, 250, 2500: chance}, "range": (lo, hi), "last13": deaths, "jump", "usual"} for one place's weeks."""
    e = escalation_weeks(w)
    f = features(w, e)
    s, j = m["size"], m["jump"]
    x = max(s["intercept"] + sum(c * (v - a) / b for c, v, a, b in zip(s["coef"], f, s["mean"], s["sd"])), 0.0)
    z = j["intercept"] + sum(c * v for c, v in zip(j["coef"], f))
    return {"p": {n: _at(s["x"], s["p"][str(n)], x) for n in SIZES},
            "range": (math.expm1(_at(s["x"], s["lo"], x)), math.expm1(_at(s["x"], s["hi"], x))),
            "last13": sum(w[-13:]), "jump": 1 / (1 + math.exp(-z)), "usual": usual(e, j["pooled"])}


def size(p):
    """The largest size more likely than not to be reached: 0 (under 25 deaths) to 3 (2,500 or more)."""
    return sum(p[n] >= .5 for n in SIZES)


def load(path=WEIGHTS):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def forecasts(theatres, today=None, m=None, rows=None, base=None):
    """-> {theatre: predict(...) and "known" (the last day read), "share" ({iso3: its part of the last 52 known weeks' deaths})}.
    theatres: {id: {"core": [iso3]}}. {} without a weights file, or when nothing newer than LATE days is read."""
    m = m or load()
    if not m:
        return {}
    import countries as K
    today = today or dt.datetime.now(dt.timezone.utc).date()
    iso2 = {r["iso3"]: r["iso2"] for r in (rows or K.load())}
    by, read = E.deaths(base)
    n = known_weeks(read)
    known = START + dt.timedelta(days=7 * n - 1)
    if (today - known).days > LATE:
        return {}
    out = {}
    for t, spec in theatres.items():
        ws = {c: weekly(by.get(iso2.get(c), {}), n) for c in spec["core"]}
        v = predict([sum(x) for x in zip(*ws.values())], m)
        year = {c: sum(w[-52:]) for c, w in ws.items()}
        tot = sum(year.values())
        out[t] = {**v, "known": known.isoformat(), "share": {c: x / tot for c, x in year.items()} if tot else {}}
    return out


def _digest(prev, row):
    return hashlib.sha256((prev + "|" + "|".join(str(row[k]) for k in FIELDS[:-2])).encode()).hexdigest()


def shadow(theatres, per, day, version, path=None):
    """Appends one row per theatre for `day`, once per day, each row's hash covering the previous row's. -> rows written."""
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
        for t in sorted(per):
            v = per[t]
            r = {"date": day, "theatre": t, "core": " ".join(sorted(theatres[t]["core"])), "known": v["known"],
                 **{f"p{n}": f"{v['p'][n]:.5f}" for n in SIZES}, "lo": round(v["range"][0]), "hi": round(v["range"][1]),
                 "jump": f"{v['jump']:.5f}", "usual": f"{v['usual']:.5f}", "model": version, "prev_hash": prev}
            r["hash"] = prev = _digest(prev, r)
            w.writerow(r)
    return len(per)
