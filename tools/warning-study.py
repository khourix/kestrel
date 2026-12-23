#!/usr/bin/env python3
"""The test of docs/WARNING_PLAN.md: does a theatre warning built from attack counts and betting markets come before the trouble?

    python3 tools/warning-study.py --look     # 2016 to 2022 only, attack counts alone: what the plan's lines were set on
    python3 tools/warning-study.py --report   # the test, written to docs/WARNING.md
    python3 tools/warning-study.py --fit      # weights on every year, written to warwatch/data/flareup.json
    python3 tools/warning-study.py --counts FILE --weights OUT    # the plan's rule for ACLED's own counts: the test, and its weights
                                              # FILE stays on the private runner: {"to": day, "countries": {ISO3: {"first": day, "weeks": {Monday: n}}}}
    --cache DIR keeps the old theatre chance between runs (validate.py's rolling fit takes a minute)

It scores with the code the build runs: flareup.py, marketwarn.py and warning.py. Needs numpy. docs/WARNING.md and data/flareup.json
are the first run's: since then marketwarn.py reads one more wording and counts a bet for the place attacked alone, so a rerun
differs a little (the report's section "After the test").
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import json
import math
import os
import pickle
import statistics
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import countries as K          # noqa: E402
import flareup as F            # noqa: E402
import marketwarn as M         # noqa: E402
import theatres as TH          # noqa: E402
import warning as W            # noqa: E402

PM = os.path.join(ROOT, "backtest", "predstudy", "data", "polymarket")
TEST = (dt.date(2023, 1, 2), dt.date(2026, 9, 14))
FRESH, LATE = 1, 5             # whole weeks missing before a Monday: ACLED's weekly table, and UCDP as it comes out
TRAIN_FROM = dt.date(1995, 1, 2)
RIDGE = 100.0
DRAWS = 1000
BANDS = ((0, .05), (.05, .10), (.10, .20), (.20, .35), (.35, 1.01))
CODED = ("onset", "strike", "maritime")


# ------------------------------------------------------------------ small tools
def auc(y, p):
    y, p = np.asarray(y, bool), np.asarray(p, float)
    a, b = int(y.sum()), int((~y).sum())
    if not a or not b:
        return float("nan")
    u, inv, n = np.unique(p, return_inverse=True, return_counts=True)
    rank = (np.cumsum(n) - (n - 1) / 2)[inv]
    return (rank[y].sum() - a * (a + 1) / 2) / (a * b)


def inside(Y, P):
    """The AUC inside each theatre, weighted by its number of positives. Y, P: {theatre: array}."""
    xs = [(auc(Y[t], P[t]), Y[t].sum()) for t in Y if 0 < Y[t].sum() < len(Y[t])]
    return sum(a * n for a, n in xs) / sum(n for _, n in xs) if xs else float("nan")


def logistic(X, y, lam):
    X1 = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X1.shape[1])
    w[0] = math.log(y.mean() / (1 - y.mean()))
    R = np.eye(len(w)) * lam
    R[0, 0] = 1e-6
    for _ in range(25):
        p = 1 / (1 + np.exp(-X1 @ w))
        step = np.linalg.solve((X1 * (p * (1 - p))[:, None]).T @ X1 + R, X1.T @ (y - p) - R @ w)
        w += step
        if np.abs(step).max() < 1e-7:
            break
    return w


def shifted(Y, P, stat, rng, draws=DRAWS):
    """p that the same chances, rotated in time inside each theatre by 13 weeks or more, do as well."""
    real, hits = stat(Y, P), 0
    for _ in range(draws):
        Q = {t: np.roll(v, int(rng.integers(13, len(v) - 12))) if len(v) > 26 else v for t, v in P.items()}
        hits += stat(Y, Q) >= real
    return (hits + 1) / (draws + 1)


# ------------------------------------------------------------------ attacks
class Attacks:
    """UCDP's events, by country and by theatre."""
    def __init__(self):
        self.rows = K.load()
        self.th = {t: v["core"] for t, v in TH.load(raw=True)["theatres"].items()}
        by, read = F.recorded()
        self.n = F.known_weeks(read)
        i3 = {r["iso2"]: r["iso3"] for r in self.rows}
        w = {i3[i]: F.weekly(d, self.n) for i, d in by.items() if i in i3}
        self.unit = {c: v for c, v in w.items() if sum(v) >= F.ALIVE}
        for t, core in self.th.items():
            self.unit["T:" + t] = [sum(x) for x in zip(*(w.get(c) or [0.0] * self.n for c in core))]
        self.counts = {u: F.Counts(v) for u, v in self.unit.items()}
        self.starts = {u: F.starts(c.js) for u, c in self.counts.items()}
        self.mon = [F.START + dt.timedelta(weeks=j) for j in range(self.n + 1)]

    def ahead(self, u, j):
        return any(self.starts[u][j:j + F.AHEAD])

    def f1(self, t, mondays):
        return np.array([self.ahead("T:" + t, (d - F.START).days // 7) for d in mondays], bool)

    def start_days(self, t, first, last):
        """The Mondays of the weeks a jump started in, from the first day to four weeks past the last."""
        return [self.mon[j] for j, s in enumerate(self.starts["T:" + t]) if s and first <= self.mon[j] <= last + dt.timedelta(days=27)]

    def free(self, t, mondays, late):
        """Mondays with no jump known in the last 13 weeks."""
        return np.array([not self.counts["T:" + t].jumped((d - F.START).days // 7 - late) for d in mondays], bool)

    def design(self, late):
        """Every place's features on every Monday since 1995, knowing all but the last `late` weeks."""
        X, y, who, when = [], [], [], []
        j0 = (TRAIN_FROM - F.START).days // 7
        for u, c in self.counts.items():
            for j in range(j0, self.n + 1):
                k = j - late
                if c.alive(k) and not c.jumped(k):
                    X.append(c.features(k))
                    y.append(j + F.AHEAD <= self.n and self.ahead(u, j))
                    who.append(u)
                    when.append(j)
        return np.array(X), np.array(y, float), np.array(who), np.array(when)

    def fit(self, D, before):
        """Weights from the Mondays whose four weeks had ended, and were known, before the date."""
        X, y, _, when = D
        m = when < (before - F.START).days // 7 - F.AHEAD - 2
        mu, sd = X[m].mean(0), X[m].std(0) + 1e-9
        return {"w": logistic((X[m] - mu) / sd, y[m], RIDGE).tolist(), "mu": mu.tolist(), "sd": sd.tolist()}

    def chances(self, late, first, last):
        """{theatre: {Monday: chance}} by models fitted on the years before each Monday's."""
        D, out = self.design(late), {t: {} for t in self.th}
        for y in range(first.year, last.year + 1):
            m = self.fit(D, dt.date(y, 1, 1))
            for t in self.th:
                for j, d in enumerate(self.mon):
                    if d.year == y and first <= d <= last:
                        out[t][d] = F.chance(self.counts["T:" + t], j - late, m) or 0.0
        return out


class Given(Attacks):
    """Another record's weekly counts, each country from its own first week."""
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        self.th = {t: v["core"] for t, v in TH.load(raw=True)["theatres"].items()}
        self.n = ((dt.date.fromisoformat(d["to"]) - F.START).days + 1) // 7
        w = {c: F.weekly(x["weeks"], self.n) for c, x in d["countries"].items()}
        gone = sorted({c for core in self.th.values() for c in core if c not in w})
        if gone:
            print("theatre countries this record has no counts for:", ", ".join(gone))
        at = {c: max(1, (dt.date.fromisoformat(x["first"]) - F.START).days // 7) for c, x in d["countries"].items()}
        self.counts = {c: F.Counts(v, at[c]) for c, v in w.items() if sum(v) >= F.ALIVE}
        for t, core in self.th.items():
            have = [c for c in core if c in w]
            self.counts["T:" + t] = F.Counts([sum(x) for x in zip(*(w[c] for c in have))] if have else [0.0] * self.n, max((at[c] for c in have), default=1))
        self.starts = {u: F.starts(c.js) for u, c in self.counts.items()}
        self.mon = [F.START + dt.timedelta(weeks=j) for j in range(self.n + 1)]


# ------------------------------------------------------------------ markets
class Markets:
    def __init__(self, cores):
        day = lambda s: dt.date.fromisoformat(s[:10]) if s else None
        rd = lambda f: csv.DictReader(gzip.open(os.path.join(PM, f), "rt"))
        self.cores, self.q, self.yes, self.clash = cores, {}, collections.defaultdict(set), collections.defaultdict(set)
        for r in rd("markets.csv.gz"):
            key = M.act(r["question"])
            if not key or not M.places(key, cores):
                continue
            made, end, shut = day(r["created"]), day(r["end"]), day(r["closed_time"])
            by = M.deadline(r["question"], made, end)
            if not by:
                continue
            won = r["final_prices"].split(";")[0]
            if shut and won and float(won) > 0.99:
                self.yes[key].add(shut)
            self.q[r["id"]] = (key, by, shut)
            if M.CLASH.search(r["question"]):
                self.clash[key].add(r["id"])
        self.price = collections.defaultdict(dict)
        for r in rd("prices_daily.csv.gz"):
            if r["id"] in self.q:
                self.price[r["id"]][day(r["date"])] = float(r["p_yes"])
        self.days, self.clashes = {}, {}

    def groups(self, d):
        """{group: chance as priced} on day d, from the last price at most 3 days old of every question still open."""
        if d not in self.days:
            g, clash = collections.defaultdict(list), set()
            for i, (key, by, shut) in self.q.items():
                if shut and shut <= d:
                    continue
                p = next((self.price[i][d - dt.timedelta(days=b)] for b in range(1, 4) if d - dt.timedelta(days=b) in self.price[i]), None)
                if p is not None:
                    g[key].append((p, (by - d).days))
                    if i in self.clash[key]:
                        clash.add(key)
            now = {k: M.group_chance(v) for k, v in g.items() if not any(0 <= (d - y).days <= M.AHEAD for y in self.yes[k])}
            self.days[d], self.clashes[d] = {k: v for k, v in now.items() if v is not None}, clash
        return self.days[d]

    def hit(self, t, d):
        """An attack a market asked about landed in the theatre in the 28 days before d, that day itself left out (warning.hits)."""
        return any(t in M.landed(k, self.cores) and any(0 < (d - y).days <= M.AHEAD for y in ys) for k, ys in self.yes.items())

    def came(self, key, d):
        return any(0 < (y - d).days <= M.AHEAD for y in self.yes[key])

    def curve(self, before):
        """The correction fitted on Mondays whose 28 days had ended before the date; the build's own before 2025."""
        x, y, d = [], [], dt.date(2024, 1, 1)
        while d < before - dt.timedelta(days=M.AHEAD + 1):
            for k, p in self.groups(d).items():
                p = min(max(p, .001), .999)
                x.append(math.log(p / (1 - p)))
                y.append(self.came(k, d))
            d += dt.timedelta(days=7)
        if before.year < 2025:
            return W.FIRST_CURVE, 0
        return [float(v) for v in logistic(np.array(x)[:, None], np.array(y, float), 1.0)], len(y)

    def chances(self, mondays):
        """{theatre: {Monday: (chance, group)}}, nothing where no question is open."""
        out, curve = {t: {} for t in self.cores}, {}
        for d in mondays:
            c = curve.setdefault(d.year, self.curve(dt.date(d.year, 1, 1))[0])
            for k, p in self.groups(d).items():
                p = M.corrected(p, c)
                for t in M.counts(k, self.cores, k in self.clashes[d]):
                    if p > out[t].get(d, (0, None))[0]:
                        out[t][d] = (p, k)
        self.curves = curve
        return out


# ------------------------------------------------------------------ the codebook and the old chance
def coded(cores):
    """{theatre: [day]} of onsets, strikes and attacks at sea that hit a core country or are filed under the theatre, and the
    theatres the codebook watched."""
    data = os.path.join(ROOT, "warwatch", "data")
    kind, out = {}, {t: set() for t in cores}
    for f in ("events.csv", "events_added.csv"):
        with open(os.path.join(data, f)) as h:
            for r in csv.DictReader(h):
                kind[(r["date"], r["theatre"], r["description"])] = r
    with open(os.path.join(data, "event_scope.csv")) as h:
        for r in csv.DictReader(h):
            e = kind.get((r["date"], r["theatre"], r["description"]))
            if not e or e["type"] not in CODED:
                continue
            hit = set(r["where"].split(";"))
            for t, core in cores.items():
                if t in (r["theatre"], e.get("site_theatre")) or hit & set(core):
                    out[t].add(dt.date.fromisoformat(r["date"]))
    return {t: sorted(v) for t, v in out.items()}


def old_chances():
    """{(theatre, day iso): old chance} for 2021 on: validate.py's rolling fit and shrink on every day."""
    import validate as V
    P, _, _, X, y, lab, _, _, _ = V.prepare(subs=True)
    raw, base = V.rolling(P, X, y, lab, 3)
    _, gp = V.nested_published(P, raw, base, y, lab)
    yr, days, th = P["date"].dt.year.values, P["date"].values, P["theatre"].values
    core, out = np.isin(th, V.TH), {}
    for Y in V.TEST_YEARS:
        tr = lab & (days < np.datetime64(f"{Y}-01-01") - np.timedelta64(V.EMBARGO, "D"))
        theta = V.sub_theta(X, y, V.fit(X[tr & core], y[tr & core], 3, nT=V.n_th(P)), P, tr)
        b, _ = V.base_rates(P, y, tr)
        te = np.flatnonzero(yr == Y)
        bs = np.array([b.get(t, np.nan) for t in th[te]])
        for i, p in zip(te, V.shrink(V.sigmoid(X[te] @ theta), bs, *gp[Y])):
            out[(th[i], str(days[i])[:10])] = float(p)
    return out


# ------------------------------------------------------------------ warnings
def warned(on, days, mondays):
    """[(day, notice in days or None)]: was the warning on at a Monday 7 to 28 days before each day, and since when?"""
    at, out = {d: bool(v) for d, v in zip(mondays, on)}, []
    for day in days:
        ms = [d for d in mondays if 7 <= (day - d).days <= 28]
        if not ms:
            continue
        hit = [d for d in ms if at[d]]
        if not hit:
            out.append((day, None))
            continue
        d = min(hit)
        while at.get(d - dt.timedelta(days=7)) and (day - d).days < 84:
            d -= dt.timedelta(days=7)
        out.append((day, (day - d).days))
    return out


def tally(on, flare, Y, mondays, theatres):
    got = [x for t in theatres for x in warned(on[t], flare[t], mondays)]
    note = [n for _, n in got if n is not None]
    rows = sum(len(on[t]) for t in theatres)
    ons = sum(int(np.sum(on[t])) for t in theatres)
    right = sum(int((np.asarray(on[t], bool) & Y[t]).sum()) for t in theatres)
    runs = sum(int(on[t][0]) + int(((~np.asarray(on[t][:-1], bool)) & np.asarray(on[t][1:], bool)).sum()) for t in theatres)
    return {"flareups": len(got), "warned": len(note), "notice": statistics.median(note) if note else None, "share_on": ons / rows if rows else 0,
            "right": right / ons if ons else float("nan"), "runs": runs, "a_year": runs / (rows / 52) if rows else 0}


def look():
    a = Attacks()
    first, last = dt.date(2016, 1, 4), dt.date(2022, 11, 28)
    ms = [d for d in a.mon if first <= d <= last]
    Y = {t: a.f1(t, ms) for t in a.th}
    days = {t: a.start_days(t, first, last) for t in a.th}
    for late in (FRESH, LATE):
        ch = a.chances(late, first, last)
        P = {t: np.array([ch[t][d] for d in ms]) for t in a.th}
        free = {t: a.free(t, ms, late) for t in a.th}
        print(f"{late} weeks missing: inside each theatre {inside({t: Y[t][free[t]] for t in Y}, {t: P[t][free[t]] for t in P}):.3f}")
        for line in (.10, .15, .20):
            print("   line", line, tally({t: P[t] >= line for t in P}, days, Y, ms, list(a.th)))
        for r in bands(np.concatenate(list(Y.values())), np.concatenate(list(P.values()))):
            print("   band", r)


def bands(y, p, quarter=None, rng=None):
    """[(from, to, Mondays, said, came true, low, high)]; the interval resamples theatre-quarters."""
    out = []
    for lo, hi in BANDS:
        m = (p >= lo) & (p < hi)
        if not m.any():
            continue
        lohi = (None, None)
        if quarter is not None:
            q, yy = quarter[m], y[m]
            u, inv = np.unique(q, return_inverse=True)
            n, k = np.bincount(inv), np.bincount(inv, weights=yy)
            pick = rng.integers(0, len(u), (2000, len(u)))
            lohi = tuple(np.percentile(k[pick].sum(1) / n[pick].sum(1), (2.5, 97.5)))
        out.append((lo, min(hi, 1.0), int(m.sum()), float(p[m].mean()), float(y[m].mean()), *lohi))
    return out


def report(cache):
    rng = np.random.default_rng(20261222)
    a = Attacks()
    T = list(a.th)
    ms = [d for d in a.mon if TEST[0] <= d <= TEST[1]]
    mk, ev = Markets(a.th), coded(a.th)
    watched = {t for t in T if len(ev[t]) >= 1}
    m = mk.chances(ms)
    rate = {}
    for t in T:
        for y in range(TEST[0].year, TEST[1].year + 1):
            past = [dt.date(2018, 1, 1) + dt.timedelta(weeks=i) for i in range(((dt.date(y, 1, 1) - dt.date(2018, 1, 1)).days - 28) // 7)]
            rate[(t, y)] = sum(any(0 <= (e - d).days < 28 for e in ev[t]) for d in past) / len(past) if t in watched else 0.0
    Y1 = {t: a.f1(t, ms) for t in T}
    Y2 = {t: np.array([any(0 <= (e - d).days < 28 for e in ev[t]) for d in ms]) for t in T}
    Y = {t: Y1[t] | Y2[t] for t in T}
    MP = {t: np.array([m[t].get(d, (0.0, None))[0] for d in ms]) for t in T}
    HAS = {t: np.array([d in m[t] for d in ms]) for t in T}
    R = {t: np.array([rate[(t, d.year)] for d in ms]) for t in T}
    A, sign, chance, free = {}, {}, {}, {}
    for late in (FRESH, LATE):
        ch = a.chances(late, *TEST)
        A[late] = {t: np.array([ch[t][d] for d in ms]) for t in T}
        sign[late] = {t: 1 - (1 - A[late][t]) * (1 - MP[t]) for t in T}
        chance[late] = {t: 1 - (1 - sign[late][t]) * (1 - R[t]) for t in T}
        free[late] = {t: a.free(t, ms, late) for t in T}
    fl1 = {t: a.start_days(t, *TEST) for t in T}
    fl2 = {t: [d for d in ev[t] if TEST[0] <= d <= TEST[1] + dt.timedelta(days=27)] for t in T}
    flare = {t: sorted(set(fl1[t]) | set(fl2[t])) for t in T}
    since24 = np.array([d.year >= 2024 for d in ms])
    cut = lambda X, w: {t: X[t][w[t]] for t in T}
    res = {"timing": {}, "tally": {}, "bands": {}}
    for late in (FRESH, LATE):
        f = free[late]
        for name, y, p, w in (("all", Y, sign[late], f), ("attacks", Y1, A[late], f)):
            y, p = cut(y, w), cut(p, w)
            res["timing"][(late, name)] = (inside(y, p), auc(np.concatenate(list(y.values())), np.concatenate(list(p.values()))), shifted(y, p, inside, rng))
    w = {t: since24 & HAS[t] for t in T}
    y, p = cut(Y2, w), cut(MP, w)
    res["timing"]["markets"] = (inside(y, p), auc(np.concatenate(list(y.values())), np.concatenate(list(p.values()))), shifted(y, p, inside, rng), sum(map(len, y.values())))
    q = np.concatenate([[f"{t}{d.year}{(d.month - 1) // 3}" for d in ms] for t in T])
    for late in (FRESH, LATE):
        res["bands"][late] = bands(np.concatenate([Y[t] for t in T]), np.concatenate([chance[late][t] for t in T]), q, rng)
        for line in (W.LINE, W.HIGH):
            on = {t: sign[late][t] >= line for t in T}
            res["tally"][(late, line, "all")] = tally(on, flare, Y, ms, T)
            res["tally"][(late, line, "fighting jumps")] = tally(on, fl1, Y, ms, T)
            res["tally"][(late, line, "coded attacks")] = tally(on, fl2, Y, ms, T)
    # against the old chance: the same Mondays, the same number of warnings
    old = None
    if cache and os.path.exists(os.path.join(cache, "old_chances.pkl")):
        with open(os.path.join(cache, "old_chances.pkl"), "rb") as h:
            old = {k: (v[0] if isinstance(v, tuple) else v) for k, v in pickle.load(h).items()}
    if old is None:
        old = old_chances()
        if cache:
            with open(os.path.join(cache, "old_chances.pkl"), "wb") as h:
                pickle.dump(old, h)
    for late in (FRESH, LATE):
        w = {t: free[late][t] & np.array([(t, d.isoformat()) in old for d in ms]) for t in T}
        OLD = {t: np.array([old.get((t, d.isoformat()), 0.0) for d in ms]) for t in T}
        th = [t for t in T if w[t].any()]
        on = {t: (sign[late][t] >= W.LINE) & w[t] for t in th}
        n = sum(int(v.sum()) for v in on.values())
        line = np.sort(np.concatenate([OLD[t][w[t]] for t in th]))[::-1][n - 1]
        on2 = {t: (OLD[t] >= line) & w[t] for t in th}
        rows = []
        for t in th:
            keep = [x for x in flare[t] if any(7 <= (x - d).days <= 28 and w[t][i] for i, d in enumerate(ms))]
            for (x, g), (_, h) in zip(warned(on[t], keep, ms), warned(on2[t], keep, ms)):
                rows.append((f"{t}{x.year}{(x.month - 1) // 3}", g is not None, h is not None))
        qs = sorted({r[0] for r in rows})
        by = {k: np.array([[g, h, 1] for r, g, h in rows if r == k], float).sum(0) for k in qs}
        B = np.array([by[k] for k in qs])[rng.integers(0, len(qs), (4000, len(qs)))].sum(1)
        diff = np.percentile((B[:, 0] - B[:, 1]) / B[:, 2], (2.5, 97.5))
        yy, pp, oo = cut(Y, w), cut(sign[late], w), cut(OLD, w)
        res[("old", late)] = {"theatres": len(th), "mondays": sum(int(v.sum()) for v in w.values()), "on": n, "on_old": sum(int(v.sum()) for v in on2.values()), "flareups": len(rows),
                              "new": sum(r[1] for r in rows), "old": sum(r[2] for r in rows), "diff": diff,
                              "right": sum(int((on[t] & Y[t]).sum()) for t in th) / n, "right_old": sum(int((on2[t] & Y[t]).sum()) for t in th) / max(1, sum(int(v.sum()) for v in on2.values())),
                              "inside": inside(yy, pp), "inside_old": inside(yy, oo)}
    res["each"] = {t: {**tally({t: sign[FRESH][t] >= W.LINE}, flare, Y, ms, [t]), "markets": float(HAS[t][since24].mean()),
                       "late": tally({t: sign[LATE][t] >= W.LINE}, flare, Y, ms, [t])["warned"]} for t in T}
    res["curves"], res["read"], res["markets_to"] = mk.curves, a.mon[a.n], max(max(v) for v in mk.price.values() if v)
    # as built: the stronger sign alone, in the states the page shows
    res["built"] = {}
    for late in (FRESH, LATE):
        st = {}
        for t in T:
            c = a.counts["T:" + t]
            for i, d in enumerate(ms):
                k = (d - F.START).days // 7 - late
                hot, few = W.fresh(c, k)
                st[(t, d)] = W.state(max(A[late][t][i], MP[t][i]), hot, few or mk.hit(t, d))
        res["built"][late] = as_built(st, Y, flare, ms, T)
    return res


def as_built(st, Y, flare, ms, T):
    """What each state came to, and what stood before each flare-up. st: {(theatre, Monday): state}."""
    by = {s_: [int(Y[t][i]) for t in T for i, d in enumerate(ms) if st[(t, d)] == s_] for s_ in W.STATES}
    got, notice = collections.Counter(), []
    for t in T:
        for day in flare[t]:
            seen = [st[(t, d)] for d in ms if 7 <= (day - d).days <= 28]
            if seen:
                got[next(s_ for s_ in ("warning", "flaring", "watch", "steady") if s_ in seen)] += 1
        notice += [n for _, n in warned([st[(t, d)] == "warning" for d in ms], flare[t], ms) if n is not None]
    return {"mondays": {k: len(v) for k, v in by.items()}, "came": {k: float(np.mean(v)) if v else None for k, v in by.items()},
            "flareups": sum(got.values()), "before": dict(got), "notice": statistics.median(notice) if notice else None}


def page_record(x):
    """as_built in the shape the site quotes (data/flareup.json, record)."""
    return {"flareups": x["flareups"], "warned": x["before"].get("warning", 0), "flaring": x["before"].get("flaring", 0), "watch": x["before"].get("watch", 0),
            "steady": x["before"].get("steady", 0), "notice": x["notice"], "came": {s_: None if v is None else round(v, 3) for s_, v in x["came"].items()}}


def pct(x, d=0):
    return "n/a" if x is None or x != x else f"{x * 100:.{d}f}%"


def write_report(r):
    names = {t: v["name"] if "name" in v else t for t, v in TH.load()["theatres"].items()}
    import contract
    names = {t: contract.theatre_name(t) for t in names}
    b, o = r["built"], r[("old", FRESH)]
    t1, t1a, tm = r["timing"][(FRESH, "all")], r["timing"][(FRESH, "attacks")], r["timing"]["markets"]
    l1, l1a = r["timing"][(LATE, "all")], r["timing"][(LATE, "attacks")]
    good = lambda p: "yes" if p < .05 else "**no**"
    L = ["# A theatre warning that comes before the trouble", "",
         "Written by `tools/warning-study.py --report` under [WARNING_PLAN.md](WARNING_PLAN.md), which was fixed before the test was run on",
         f"22 December 2026. Mondays from {TEST[0]:%-d %B %Y} to {TEST[1]:%-d %B %Y}, 25 theatres. Nothing here is edited by hand.", "",
         "## In short", "",
         f"- **It warns ahead, and it is the first theatre forecast here to pass the test on timing** (p {t1[2]:.3f}), when attack counts are 1 to 2 weeks old, as",
         f"  ACLED's are. With UCDP's counts, 3 to 7 weeks late, the two signs together do not pass (p {l1[2]:.2f}), though each does alone.",
         f"- **It misses most flare-ups.** A warning was on a week or more before {r['tally'][(FRESH, W.LINE, 'all')]['warned']} of {r['tally'][(FRESH, W.LINE, 'all')]['flareups']}, typically"
         f" {r['tally'][(FRESH, W.LINE, 'all')]['notice']:.0f} days ahead. About {pct(r['tally'][(FRESH, W.LINE, 'all')]['right'])} of warnings came true.",
         f"- **Against the old theatre chance**, with the same number of warnings, it saw {o['new']} of {o['flareups']} coming and the old one {o['old']}. The interval of the",
         f"  difference, {pct(o['diff'][0])} to {pct(o['diff'][1])}, just reaches zero, so this is likely and not proven.",
         "- **Its highest chances claim too much**, so the page says how often warnings came true and adds no second, higher step.", "",
         "## Test 1: timing", "",
         "The AUC inside each theatre asks whether the chance was higher before a flare-up than at other times in the same place (0.5 is no skill).", "",
         "| Forecast | Against | Attack counts | AUC inside each theatre | AUC overall | The same moved in time: p | Passes |", "|---|---|---|---|---|---|---|",
         f"| both signs | any flare-up | 1 to 2 weeks old | {t1[0]:.3f} | {t1[1]:.3f} | {t1[2]:.3f} | {good(t1[2])} |",
         f"| attack counts | fighting jumps | 1 to 2 weeks old | {t1a[0]:.3f} | {t1a[1]:.3f} | {t1a[2]:.3f} | {good(t1a[2])} |",
         f"| both signs | any flare-up | 5 to 6 weeks old | {l1[0]:.3f} | {l1[1]:.3f} | {l1[2]:.3f} | {good(l1[2])} |",
         f"| attack counts | fighting jumps | 5 to 6 weeks old | {l1a[0]:.3f} | {l1a[1]:.3f} | {l1a[2]:.3f} | {good(l1a[2])} |",
         f"| betting markets, 2024 on | coded attacks | not used | {tm[0]:.3f} | {tm[1]:.3f} | {tm[2]:.3f} | {good(tm[2])} |", "",
         "The market years were read before the plan was written, so their line is a repeat under fixed rules. The attack counts' years were not.", "",
         "## Test 2: against the old theatre chance", "",
         "| Attack counts | Theatres, Mondays | Warnings each | Flare-ups | Seen coming: new, old | Difference (95%) | Came true: new, old | AUC inside: new, old |", "|---|---|---|---|---|---|---|---|"]
    for late, say in ((FRESH, "1 to 2 weeks old"), (LATE, "5 to 6 weeks old")):
        x = r[("old", late)]
        L.append(f"| {say} | {x['theatres']}, {x['mondays']:,} | {x['on']} | {x['flareups']} | {x['new']}, {x['old']} | {pct((x['new'] - x['old']) / x['flareups'])} ({pct(x['diff'][0])} to {pct(x['diff'][1])}) |"
                 f" {pct(x['right'])}, {pct(x['right_old'])} | {x['inside']:.3f}, {x['inside_old']:.3f} |")
    L += ["", "**Does not pass**: the interval has to stay above zero." if o["diff"][0] <= 0 else "**Passes.**", "", "## Test 3: is the chance honest?", "",
          "| It said | Mondays | Said on average | Came true (95%) | Honest |", "|---|---|---|---|---|"]
    for lo, hi, n, said, came, a_, b_ in r["bands"][FRESH]:
        L.append(f"| {pct(lo)} to {pct(hi)} | {n:,} | {pct(said, 1)} | {pct(came, 1)} ({pct(a_, 1)} to {pct(b_, 1)}) | {'yes' if a_ <= said <= b_ else '**no**'} |")
    L += ["", "**Does not pass.** The top band says too much and the bottom band a little too little: it adds the two signs and the usual rate as if they had",
          "nothing to do with each other.", "", "## Warnings, flare-ups and days of notice", "",
          "| Attack counts | Line | Flare-ups | Of these | Warned a week or more ahead | Typical notice, days | Mondays with a warning | Of these, came true | Warnings a theatre a year |", "|---|---|---|---|---|---|---|---|---|"]
    for (late, line, what), x in r["tally"].items():
        L.append(f"| {'1 to 2' if late == FRESH else '5 to 6'} weeks old | {pct(line)} | {what} | {x['flareups']} | {x['warned']} ({pct(x['warned'] / x['flareups'])}) | {x['notice'] or 0:.0f} | {pct(x['share_on'], 1)} | {pct(x['right'])} | {x['a_year']:.1f} |")
    L += ["", "## What the site shows, and what changed after the test", "",
          "Seen in the test and changed after it, so the forward record (`forward/theatre/warning.csv`) decides on these:", "",
          "- The state comes from the **stronger sign alone**, not the two multiplied: as good on these years, and a reader can see which sign it is.",
          "- There is **no higher step** at 30%: those warnings came true no more often than those from 15%.",
          "- **Watch** starts at 5%. **Flaring up** marks a theatre whose attacks jumped in the last four weeks on record.",
          "- No chance is printed for the theatre as a whole. Each sign has its own.", "",
          "| State | Mondays | Followed by a flare-up within 28 days | The same with attack counts 1 to 2 weeks old |", "|---|---|---|---|"]
    for s_ in W.STATES:
        L.append(f"| {W.WORD[W.LEVEL[s_]]} | {b[LATE]['mondays'][s_]:,} | {pct(b[LATE]['came'][s_])} | {b[FRESH]['mondays'][s_]:,} Mondays, {pct(b[FRESH]['came'][s_])} |")
    for late, say in ((LATE, "With UCDP's counts, as the site runs until ACLED's are in"), (FRESH, "With counts 1 to 2 weeks old")):
        x = b[late]
        L += ["", f"{say}: of {x['flareups']} flare-ups, {x['before'].get('warning', 0)} had a warning a week or more ahead ({x['notice']:.0f} days typically), {x['before'].get('flaring', 0)} came in a theatre"
              f" already flaring up, {x['before'].get('watch', 0)} had only a Watch and {x['before'].get('steady', 0)} came out of a steady theatre."]
    L += ["", "## Theatre by theatre, with attack counts 1 to 2 weeks old", "",
          "| Theatre | Weeks with a market open, 2024 on | Flare-ups | Warned | Typical notice, days | Mondays with a warning | Of these, came true | Warned with counts 5 to 6 weeks old |", "|---|---|---|---|---|---|---|---|"]
    for t, x in r["each"].items():
        L.append(f"| {names[t]} | {pct(x['markets'])} | {x['flareups']} | {x['warned']} | {x['notice'] if x['notice'] is not None else '–'} | {pct(x['share_on'])} | {pct(x['right']) if x['share_on'] else '–'} | {x['late']} |")
    L += ["", "## What it cannot see", "",
          "- Surprise attacks: 7 October 2023, the pager attacks and the strike on Damascus's consulate came with no sign.",
          "- Attacks between states where no market is open, which on these years was every theatre in Africa.",
          "- A slow war getting slowly worse. A jump is measured against the year before, so a steady war reads Steady: the theatre's Now says it is a war.", "",
          f"UCDP's record was read to {r['read'] - dt.timedelta(days=1):%-d %B %Y}, Polymarket's prices to {r['markets_to']:%-d %B %Y}. The market correction by test year (log-odds, a + b x): "
          + "; ".join(f"{y}: {c[0]:.2f}, {c[1]:.2f}" for y, c in r["curves"].items()) + ".", ""]
    p = os.path.join(ROOT, "docs", "WARNING.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("wrote", p)


def fit(cache):
    """Weights on every year, one set for each number of weeks the counts may be behind, the market correction, and the record the page quotes."""
    a, r = Attacks(), report(cache)
    today = a.mon[a.n]
    short = lambda m: {k: [round(v, 6) for v in x] for k, x in m.items()}
    out = {"version": "1.0.0", "fitted": today.isoformat(), "features": list(F.NAMES),
           "late": {str(k): short(a.fit(a.design(k), today)) for k in range(1, W.OLDEST + 1)},
           "curve": [round(v, 4) for v in Markets(a.th).curve(dt.date(2026, 11, 1))[0]],
           "record": {"from": TEST[0].isoformat(), "to": TEST[1].isoformat(),
                      **{k: page_record(x) for k, x in (("UCDP", r["built"][LATE]), ("ACLED", r["built"][FRESH]))}}}
    with open(F.WEIGHTS, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print("wrote", F.WEIGHTS, out["curve"], json.dumps(out["record"]))


def own_jumps(b, rng):
    """The plan's second rule: the record's counts against its own jumps, on 2018 to 2022, and on the test's years beside it."""
    T, out = list(b.th), {}
    for name, first, last in (("THE SECOND TEST, 2018 to 2022", dt.date(2018, 1, 1), dt.date(2022, 12, 26)), ("beside it, 2023 to 2026", TEST[0], min(TEST[1], b.mon[b.n - F.AHEAD]))):
        ms = [d for d in b.mon if first <= d <= last]
        ch, free = b.chances(FRESH, first, last), {t: b.free(t, ms, FRESH) for t in T}
        Y, P = {t: b.f1(t, ms)[free[t]] for t in T}, {t: np.array([ch[t][d] for d in ms])[free[t]] for t in T}
        q = shifted(Y, P, inside, rng)
        y, p = np.concatenate(list(Y.values())), np.concatenate(list(P.values()))
        print(f"{name}, its own jumps: AUC inside each theatre {inside(Y, P):.3f}, moved in time p {q:.3f}, {'passes' if q < .05 else 'does not pass'}")
        for s, m in (("steady", p < W.WATCH), ("watch", (p >= W.WATCH) & (p < W.LINE)), ("warning", p >= W.LINE)):
            print(f"  {s}: {int(m.sum())} Mondays, followed by a jump {100 * y[m].mean() if m.any() else 0:.0f}%")
        seen = collections.Counter()
        for t in T:
            for day in b.start_days(t, first, last):
                x = [ch[t][d] for d in ms if 7 <= (day - d).days <= 28]
                if x:
                    seen["warning" if max(x) >= W.LINE else "watch" if max(x) >= W.WATCH else "steady"] += 1
        print(f"  {sum(seen.values())} jumps, a week or more ahead: {seen['warning']} on Warning, {seen['watch']} on Watch, {seen['steady']} on neither")
        out[name] = q
    return next(iter(out.values()))


def given(path, weights):
    """The plan's test of another record's counts, on the version the site shows. Prints totals only, never a country's counts."""
    rng = np.random.default_rng(20261222)
    a, b = Attacks(), Given(path)
    T = list(a.th)
    ms = [d for d in a.mon if TEST[0] <= d <= min(TEST[1], b.mon[b.n])]
    ev, mk, ch = coded(a.th), Markets(a.th), b.chances(FRESH, ms[0], ms[-1])
    m = mk.chances(ms)
    Y1, own = {t: a.f1(t, ms) for t in T}, {t: b.f1(t, ms) for t in T}
    Y = {t: Y1[t] | np.array([any(0 <= (e - d).days < 28 for e in ev[t]) for d in ms]) for t in T}
    A = {t: np.array([ch[t][d] for d in ms]) for t in T}
    P = {t: np.maximum(A[t], [m[t].get(d, (0.0, None))[0] for d in ms]) for t in T}

    def line(name, y, p, w):
        y, p = {t: y[t][w[t]] for t in T}, {t: p[t][w[t]] for t in T}
        q = shifted(y, p, inside, rng)
        print(f"{name}: AUC inside each theatre {inside(y, p):.3f}, moved in time p {q:.3f}")
        return q

    fa, fb = {t: a.free(t, ms, FRESH) for t in T}, {t: b.free(t, ms, FRESH) for t in T}
    p = line("THE TEST, both signs against any flare-up", Y, P, fa)
    print("passes" if p < .05 else "does not pass")
    line("its counts against its own jumps", own, A, fb)
    line("its counts against UCDP's jumps", Y1, A, fa)
    st, flare = {}, {t: sorted(set(a.start_days(t, ms[0], ms[-1])) | {d for d in ev[t] if ms[0] <= d <= ms[-1] + dt.timedelta(days=27)}) for t in T}
    for t in T:
        c = b.counts["T:" + t]
        for i, d in enumerate(ms):
            k = (d - F.START).days // 7 - FRESH
            hot, few = W.fresh(c, k)
            st[(t, d)] = W.state(P[t][i], hot, few or mk.hit(t, d))
    record = {"from": ms[0].isoformat(), "to": ms[-1].isoformat(), **page_record(as_built(st, Y, flare, ms, T))}
    print(json.dumps(record))
    second = own_jumps(b, np.random.default_rng(20261222))
    # looked at after both tests: what a page on these counts would promise, a coded attack or a jump in the counts it shows
    Yo = {t: own[t] | np.array([any(0 <= (e - d).days < 28 for e in ev[t]) for d in ms]) for t in T}
    line("after the tests, both signs against a coded attack or its own jump", Yo, P, fb)
    line("after the tests, the markets alone against the same", Yo, {t: np.array([m[t].get(d, (0.0, None))[0] for d in ms]) for t in T}, fb)
    line("after the tests, the markets alone against any flare-up as first defined", Y, {t: np.array([m[t].get(d, (0.0, None))[0] for d in ms]) for t in T}, fa)
    flare = {t: sorted(set(b.start_days(t, ms[0], ms[-1])) | {d for d in ev[t] if ms[0] <= d <= ms[-1] + dt.timedelta(days=27)}) for t in T}
    page = {"from": record["from"], "to": record["to"], **page_record(as_built(st, Yo, flare, ms, T))}
    print("as a page on its own counts:", json.dumps(page))
    if weights:
        today, short = b.mon[b.n], lambda x: {k: [round(v, 6) for v in y] for k, y in x.items()}
        with open(weights, "w") as f:
            json.dump({"version": "acled-1.0.0", "fitted": today.isoformat(), "features": list(F.NAMES), "passes": bool(second < .05), "p": round(second, 3), "first_p": round(p, 3), "record": page,
                       "late": {str(k): short(b.fit(b.design(k), today)) for k in range(1, W.OLDEST + 1)}}, f)
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for f in ("--look", "--report", "--fit"):
        ap.add_argument(f, action="store_true")
    for f in ("--cache", "--counts", "--weights"):
        ap.add_argument(f)
    o = ap.parse_args()
    if o.counts:
        given(o.counts, o.weights)
    if o.look:
        look()
    if o.report:
        write_report(report(o.cache))
    if o.fit:
        fit(o.cache)
