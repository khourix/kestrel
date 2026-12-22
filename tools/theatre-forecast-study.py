#!/usr/bin/env python3
"""A forecast made for the theatre itself, under docs/THEATRE_FORECAST_PLAN.md (written before these numbers). Writes
docs/THEATRE_FORECAST.md.

    python3 tools/theatre-forecast-study.py --ucdp DIR [--cache DIR] [--report docs/THEATRE_FORECAST.md]
    python3 tools/theatre-forecast-study.py --fit       # warwatch/data/theatre_forecast.json, from the site's own record

DIR holds UCDP's event files as downloaded from ucdp.uu.se/downloads: ged261-csv.zip (GED 26.1, to 2025) and the candidate
releases of 2026 (GEDEvent_v26_*.csv). Only weekly sums are kept from them. --cache keeps the live country chances and the old
theatre chances, both out of sample, which take about two minutes to compute. It may use numpy; the build never runs it.
"""
import argparse
import csv
import datetime as dt
import glob
import importlib.util
import io
import json
import os
import pickle
import sys
import zipfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import countries as K  # noqa: E402
import countrydata as D  # noqa: E402
import countrysignals as CS  # noqa: E402
import geo  # noqa: E402
import escalation as E  # noqa: E402
import theatreforecast as TF  # noqa: E402
import theatres as TH  # noqa: E402

REPORT = os.path.join(ROOT, "docs", "THEATRE_FORECAST.md")
START = dt.date(1989, 1, 2)                     # the first Monday
H1, H3 = 4, 13                                  # weeks ahead: T1, T3 and T4
LATE = 9                                        # D1 and R6 know deaths 60 days late: nine whole weeks
CHOOSE, FIRST_OOS, TEST_FROM = (2021, 2022), 2019, 2023
SIZES = (25, 250, 2500)
BANDS = (0, .05, .10, .20, .35, 1.01)
SAYS = {"base": "the theatre's own rate", "R5": "any member's country chance", "R6": "highest member's country chance",
        "D1": "the theatre's own fighting, 60 days late", "D2": "the theatre's own fighting, as published",
        "D3": "D2 joined with R6", "old": "the old theatre chance, refitted to this target"}
STANDOFFS = ("europe_east", "taiwan", "korea", "scs", "gulf")
WARS = {"Middle East war": ["ISR", "PSE", "LBN", "SYR", "IRQ", "IRN", "YEM", "SAU", "ARE", "QAT", "BHR", "KWT", "OMN"],
        "Sahel and Lake Chad": ["MLI", "BFA", "NER", "BEN", "NGA", "TCD", "CMR"], "Somalia": ["SOM"]}
INSTEAD = ("israel", "lebanon", "syria", "iraq", "iran", "yemen", "gulf", "sahel", "lake_chad")       # fronts of the first two


# ------------------------------------------------------------------ the data
def weekly(folder, iso3):
    """-> (deaths by country and week, the last day read). Each event once: the yearly file, then the candidate releases."""
    rows = K.load()
    named, named2, to3 = D._ucdp_iso3(rows), CS.ucdp_namer(rows), {r["iso2"]: r["iso3"] for r in rows}
    locate = CS.locator(rows, D.shapes(geo.load(), rows))
    ix, memo = {c: i for i, c in enumerate(iso3)}, {"Bosnia-Herzegovina": "BIH"}
    W, seen, last = np.zeros((len(iso3), 2100)), set(), START.isoformat()

    def take(f, after):
        end = after
        for e in csv.DictReader(f):
            day = e["date_start"][:10]
            if day <= after or e["id"] in seen:
                continue
            seen.add(e["id"])
            end = max(end, day)
            c = e["country"]
            if c not in memo and c not in ("Israel", "Morocco"):
                memo[c] = named(c)
            at = to3.get(CS.ucdp_place(e, locate, named2)) if c in ("Israel", "Morocco") else memo[c]
            j = (dt.date.fromisoformat(day) - START).days // 7
            if at in ix and j >= 0:
                W[ix[at], j] += float(e["best"] or 0)
        return end
    for z in sorted(glob.glob(os.path.join(folder, "ged*-csv.zip"))):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                with zf.open(n) as f:
                    last = max(last, take(io.TextIOWrapper(f, encoding="utf-8-sig"), ""))
    for p in sorted(glob.glob(os.path.join(folder, "GEDEvent_v*.csv"))):
        with open(p, encoding="utf-8-sig", newline="") as f:
            last = max(last, take(f, yearly_end(folder)))
    return W, dt.date.fromisoformat(last)


def recorded(rows):
    """The same weeks from the site's own record (escalation.deaths), which is what the build reads."""
    by, read = E.deaths()
    n = TF.known_weeks(read)
    return np.array([TF.weekly(by.get(r["iso2"], {}), n) for r in rows]), START + dt.timedelta(days=7 * n - 1)


def yearly_end(folder):
    """The last day of the yearly file: the candidate releases count from the day after it. GED YY.1 runs to the year before."""
    z = sorted(glob.glob(os.path.join(folder, "ged*-csv.zip")))[-1]
    return f"20{int(os.path.basename(z)[3:5]) - 1}-12-31"


def escalation_weeks(w):
    """escalation.py's rule on a weekly row: 25 deaths or more, and three times the median of the 52 weeks before."""
    out = np.zeros(len(w), bool)
    med = np.median(np.lib.stride_tricks.sliding_window_view(w, 52), axis=1)
    out[52:] = (w[52:] >= 25) & (w[52:] >= 3 * med[:len(w) - 52])
    return out


def known_weeks(mondays):
    """For each Monday, how many whole weeks since START are published: a month is out on the 21st of the month after it."""
    out = []
    for d in mondays:
        first = d.replace(day=1)
        end = first if d.day >= 21 else (first - dt.timedelta(days=1)).replace(day=1)     # the first day not yet published
        out.append((end - START).days // 7)
    return np.array(out)


def cum(x):
    return np.concatenate([[0.], np.cumsum(x)])


def own_fighting(w, e, k):
    """The inputs of D1 and D2 for every Monday, from the weeks before index k."""
    c, ce, idx = cum(w), cum(e.astype(float)), np.flatnonzero(e)
    k = np.clip(k, 0, len(w))
    back = lambda s, n: s[k] - s[np.maximum(k - n, 0)]
    pos = np.searchsorted(idx, k) - 1
    since = np.where(pos >= 0, np.minimum(k - (idx[np.maximum(pos, 0)] if len(idx) else 0), 520), 520)
    d52, d13, d4 = back(c, 52), back(c, 13), back(c, 4)
    return np.column_stack([np.log1p(d52), np.log1p(d13), np.log1p(d4), np.log1p(back(ce, 52)), np.log1p(back(ce, 156)), np.log1p(since),
                            np.log1p(d4 * 13) - np.log1p(d13), np.log1p(d13 * 4) - np.log1p(d52)])


def ahead(x, h):
    c = cum(x)
    j = np.arange(len(x))
    return c[np.minimum(j + h, len(x))] - c[j]


# ------------------------------------------------------------------ the fits
def sig(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def logistic(X, y, ridge=3.0):
    X = np.column_stack([np.ones(len(X)), X])
    w, pen = np.zeros(X.shape[1]), np.array([1e-9] + [ridge] * (X.shape[1] - 1))
    for _ in range(40):
        p = sig(X @ w)
        s = np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]) + np.diag(pen), X.T @ (p - y) + pen * w)
        w -= s
        if np.abs(s).max() < 1e-8:
            break
    return w


def ridge(X, y, lam=3.0):
    m, s = X.mean(0), X.std(0) + 1e-9
    Z = np.column_stack([np.ones(len(X)), (X - m) / s])
    w = np.linalg.solve(Z.T @ Z + np.diag([0.] + [lam] * X.shape[1]), Z.T @ y)
    return lambda F: w[0] + ((F - m) / s) @ w[1:]


def auc(y, p):
    y = np.asarray(y, bool)
    n1, n0 = y.sum(), (~y).sum()
    if not n1 or not n0:
        return float("nan")
    _, inv, cnt = np.unique(p, return_inverse=True, return_counts=True)
    r = (np.cumsum(cnt) - (cnt - 1) / 2)[inv]
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# ------------------------------------------------------------------ the two chances the site has had
def cached(folder, name, make):
    p = folder and os.path.join(folder, name)
    if p and os.path.exists(p):
        with open(p, "rb") as f:
            return pickle.load(f)
    x = make()
    if p:
        os.makedirs(folder, exist_ok=True)
        with open(p, "wb") as f:
            pickle.dump(x, f)
    return x


def country_chances():
    s = importlib.util.spec_from_file_location("rollup_study2", os.path.join(ROOT, "tools", "rollup-study2.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m.chances()


def old_chances():
    """-> {(theatre, day iso): (old chance, codebook label or None)} for 2021 on: validate.py's rolling fit and shrink, on every day
    (its own test leaves out the 30 days after an event; a forecast is read on those days too, so they are kept here)."""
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
            out[(th[i], str(days[i])[:10])] = (float(p), int(y[i]) if lab[i] else None)
    return out


# ------------------------------------------------------------------ the study
class Study:
    def __init__(self, ucdp, cache, wars=False, score=True):
        rows = K.load()
        self.iso3 = [r["iso3"] for r in rows]
        W, self.last = weekly(ucdp, self.iso3) if ucdp else recorded(rows)
        self.nw = ((self.last + dt.timedelta(days=1)) - START).days // 7
        self.th = TH.load(raw=True)["theatres"]
        if wars:                                # today's list with the linked wars whole, and Somalia
            self.th = {**{k: {"core": c} for k, c in WARS.items()}, **{t: m for t, m in self.th.items() if t not in INSTEAD}}
        self.mondays = [START + dt.timedelta(weeks=j) for j in range(self.nw + 8)]      # past the last week read: today's forecast
        n, self.year = len(self.mondays), np.array([d.year for d in self.mondays])
        ix = {c: i for i, c in enumerate(self.iso3)}
        self.w = {c: W[i, :self.nw] for c, i in ix.items() if W[i, :self.nw].sum() >= 25}
        for t, m in self.th.items():
            self.w[t] = W[[ix[c] for c in m["core"]], :self.nw].sum(0)
        self.e = {u: escalation_weeks(w) for u, w in self.w.items()}
        pad = lambda x, h: np.concatenate([ahead(x, h)[:self.nw - h + 1], np.full(n - (self.nw - h + 1), np.nan)])
        self.y1 = {u: np.where(np.isnan(v := pad(e.astype(float), H1)), np.nan, v > 0) for u, e in self.e.items()}
        self.y3 = {u: np.log1p(pad(w, H3)) for u, w in self.w.items()}
        j = np.arange(n)
        self.f1 = {u: own_fighting(w, self.e[u], j - LATE) for u, w in self.w.items()}
        self.f2 = {u: own_fighting(w, self.e[u], known_weeks(self.mondays)) for u, w in self.w.items()}
        if not score:
            return
        self.ch = cached(cache, "country_chances.pkl", country_chances)
        self.old = cached(cache, "old_chances.pkl", old_chances)
        self.forecast()

    def train(self, Y, h):
        """Mondays from 1990 whose target closed before the year began, every second one (they overlap)."""
        cut = (dt.date(Y, 1, 1) - START).days // 7 - h - LATE
        return np.arange(60, cut, 2)

    def forecast(self):
        n, units, T = len(self.mondays), list(self.w), list(self.th)
        nan = lambda: {t: np.full(n, np.nan) for t in T}
        self.p = {k: nan() for k in SAYS}
        self.q = {k: nan() for k in ("none", "sum", "direct")}
        self.size = {k: {s: nan() for s in SIZES} for k in ("base", "direct")}
        self.lo, self.hi = nan(), nan()
        for t in T:
            core = self.th[t]["core"]
            c = np.array([[(self.ch.get(x) or {}).get(d.isoformat(), np.nan) for d in self.mondays] for x in core])
            self.p["R5"][t], self.p["R6"][t] = 1 - np.prod(1 - c, 0), c.max(0)
        self.codebook = {t: np.array([(self.old.get((t, d.isoformat())) or (np.nan, None))[1] is not None and
                                      self.old[(t, d.isoformat())][1] or 0 for d in self.mondays], float) for t in T}
        self.known2 = {t: np.array([(self.old.get((t, d.isoformat())) or (0, None))[1] is not None for d in self.mondays]) for t in T}
        self.raw_old = {t: np.array([(self.old.get((t, d.isoformat())) or (np.nan, None))[0] for d in self.mondays]) for t in T}
        for Y in range(FIRST_OOS, self.year[-1] + 1):
            te = self.year == Y
            tr = self.train(Y, H1)
            y = np.concatenate([self.y1[u][tr] for u in units])
            for k, F in (("D1", self.f1), ("D2", self.f2)):
                w = logistic(np.vstack([F[u][tr] for u in units]), y)
                for t in T:
                    self.p[k][t][te] = sig(w[0] + F[t][te] @ w[1:])
            pooled = np.mean([self.y1[t][tr].mean() for t in T])
            for t in T:
                self.p["base"][t][te] = (self.y1[t][tr].sum() + 26 * pooled) / (len(tr) + 26)
            prev = np.flatnonzero((self.year >= FIRST_OOS) & (np.arange(n) < (dt.date(Y, 1, 1) - START).days // 7 - H1 - LATE))
            if Y >= CHOOSE[0]:
                X = np.vstack([np.column_stack([logit(self.p["D2"][t][prev]), logit(self.p["R6"][t][prev])]) for t in T])
                w = logistic(X, np.concatenate([self.y1[t][prev] for t in T]), 1.0)
                for t in T:
                    self.p["D3"][t][te] = sig(w[0] + np.column_stack([logit(self.p["D2"][t][te]), logit(self.p["R6"][t][te])]) @ w[1:])
            prev = prev[self.year[prev] >= CHOOSE[0]]
            if Y >= TEST_FROM:
                a = np.concatenate([self.raw_old[t][prev] for t in T])
                b = np.concatenate([self.y1[t][prev] for t in T])
                ok = ~np.isnan(a) & ~np.isnan(b)
                w = logistic(logit(a[ok])[:, None], b[ok], 1.0)
                for t in T:
                    self.p["old"][t][te] = sig(w[0] + w[1] * logit(self.raw_old[t][te]))
            tr = self.train(Y, H3)
            z = np.concatenate([self.y3[u][tr] for u in units])
            fit = ridge(np.vstack([self.f2[u][tr] for u in units]), z)
            said = np.concatenate([fit(self.f2[u][tr]) for u in units])
            order = np.argsort(said)
            said, came = said[order], z[order]
            for t in T:
                F = self.f2[t][te]
                self.q["direct"][t][te] = x = np.maximum(fit(F), 0)
                self.q["none"][t][te] = F[:, 1]
                self.q["sum"][t][te] = np.log1p(sum(np.expm1(np.maximum(fit(self.f2[c][te]), 0)) for c in self.th[t]["core"] if c in self.f2))
                near = [came[max(0, min(len(said) - 1000, i - 500)):][:1000] for i in np.searchsorted(said, x)]
                self.lo[t][te], self.hi[t][te] = [np.quantile(a, .1) for a in near], [np.quantile(a, .9) for a in near]
                for s in SIZES:
                    self.size["direct"][s][t][te] = [(a >= np.log1p(s) - 1e-9).mean() for a in near]
                    self.size["base"][s][t][te] = (self.y3[t][tr] >= np.log1p(s) - 1e-9).mean()

    def rows(self, years, ths=None, y=None):
        """The Mondays of these years whose target is known, as (theatre, week index)."""
        y = y or self.y1
        return [(t, j) for t in (ths or self.th) for j in np.flatnonzero(np.isin(self.year, years) & ~np.isnan(y[t]))]


def col(x, rows):
    return np.array([x[t][j] for t, j in rows], float)


def boot(loss_a, loss_b, rows, year, n=1000, seed=20261222):
    """The skill 1 - a / b and its 95% interval, theatre-years drawn again."""
    keys = {}
    for i, (t, j) in enumerate(rows):
        keys.setdefault((t, int(year[j])), []).append(i)
    A = np.array([loss_a[v].sum() for v in keys.values()])
    B = np.array([loss_b[v].sum() for v in keys.values()])
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(A), (n, len(A)))
    s = 1 - A[pick].sum(1) / B[pick].sum(1)
    return 1 - A.sum() / B.sum(), float(np.quantile(s, .025)), float(np.quantile(s, .975))


def shifted(p, y, rows, n=300, seed=20261222):
    """The share of random moves in time, inside each theatre, whose Brier score is as good as the real one."""
    rng = np.random.default_rng(seed)
    by = {}
    for i, (t, _) in enumerate(rows):
        by.setdefault(t, []).append(i)
    real, hits = ((p - y) ** 2).mean(), 0
    for _ in range(n):
        q = p.copy()
        for v in by.values():
            q[v] = np.roll(p[v], rng.integers(8, max(9, len(v) - 8)))
        hits += ((q - y) ** 2).mean() <= real
    return (hits + 1) / (n + 1)


def bands(p, y, rows, year, seed=20261222):
    out = []
    for a, b in zip(BANDS, BANDS[1:]):
        m = np.flatnonzero((p >= a) & (p < b))
        if len(m) < 20:
            continue
        keys = {}
        for i in m:
            t, j = rows[i]
            keys.setdefault((t, int(year[j])), []).append(i)
        rng, vs = np.random.default_rng(seed), list(keys.values())
        s = [y[np.concatenate([vs[k] for k in rng.integers(0, len(vs), len(vs))])].mean() for _ in range(1000)]
        lo, hi = np.quantile(s, [.025, .975])
        said, came = p[m].mean(), y[m].mean()
        out.append((a, b, len(m), said, came, lo, hi, bool(lo <= said <= hi or abs(said - came) <= .05)))
    return out


def fit(path=TF.WEIGHTS):
    """The weights the build reads: D2 and the size chances, fitted as in the test on every Monday since 1990 whose target is known."""
    S = Study(None, None, score=False)
    units, T = list(S.w), list(S.th)
    at = lambda h: np.arange(TF.FIRST, S.nw - h + 1, 2)
    j, k = at(H1), at(H3)
    w = logistic(np.vstack([S.f2[u][j] for u in units]), np.concatenate([S.y1[u][j] for u in units]))
    F, z = np.vstack([S.f2[u][k] for u in units]), np.concatenate([S.y3[u][k] for u in units])
    mean, sd = F.mean(0), F.std(0) + 1e-9
    Z = np.column_stack([np.ones(len(F)), (F - mean) / sd])
    b = np.linalg.solve(Z.T @ Z + np.diag([0.] + [3.0] * F.shape[1]), Z.T @ z)
    said = Z @ b
    order = np.argsort(said)
    said, came = said[order], z[order]
    grid = np.round(np.arange(0, max(said.max(), 1) + .1, .1), 1)
    near = [came[max(0, min(len(said) - 1000, i - 500)):][:1000] for i in np.searchsorted(said, grid)]
    up = lambda x: [round(float(v), 4) for v in np.maximum.accumulate(x)]        # more expected deaths never mean a lower chance
    out = {"version": "1.0.0", "fitted_through": S.last.isoformat(), "places": len(units),
           "size": {"intercept": float(b[0]), "coef": b[1:].tolist(), "mean": mean.tolist(), "sd": sd.tolist(), "x": grid.tolist(),
                    "p": {str(s): up([(a >= np.log1p(s) - 1e-9).mean() for a in near]) for s in SIZES},
                    "lo": up([np.quantile(a, .1) for a in near]), "hi": up([np.quantile(a, .9) for a in near])},
           "jump": {"intercept": float(w[0]), "coef": w[1:].tolist(), "pooled": float(np.mean([S.y1[t][j].mean() for t in T]))}}
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return out


def by_size(S, rows, s):
    """The chance that the next 13 weeks reach s deaths, from the size of the last 13 known weeks alone: what followed such a
    quarter, in every country and theatre, before each year."""
    cut, units = np.log1p([1, 25, 100, 250, 1000, 2500]) - 1e-9, list(S.w)
    at = lambda u, j: np.searchsorted(cut, S.f2[u][j][..., 1], side="right")
    yr, out = np.array([S.year[j] for _, j in rows]), np.zeros(len(rows))
    for Y in np.unique(yr):
        tr = S.train(Y, H3)
        b, z = np.concatenate([at(u, tr) for u in units]), np.concatenate([S.y3[u][tr] for u in units]) >= np.log1p(s) - 1e-9
        tab = np.array([(z[b == k].sum() + .5) / ((b == k).sum() + 1) for k in range(len(cut) + 1)])
        for i in np.flatnonzero(yr == Y):
            out[i] = tab[at(*rows[i])]
    return out


def after(S, ch, r1, r3):
    """Read after the test, to describe it. Nothing here was planned and nothing here decides."""
    brier = lambda p, y: ((p - y) ** 2)
    L = ["", "## After the test: what the forecast is good for", "",
         "Read after the test to describe it. Nothing in this part was planned with a pass mark, so nothing in it counts as a pass.", "",
         "**The chance of an escalation, year by year:**", "", "| Year | Better than the theatre's own rate | AUC |", "|---|---|---|"]
    for Y in range(TEST_FROM, S.year[-1] + 1):
        r = [x for x in r1 if S.year[x[1]] == Y]
        if r:
            y, p = col(S.y1, r), col(S.p[ch], r)
            L.append(f"| {Y} | {pc(1 - brier(p, y).mean() / brier(col(S.p['base'], r), y).mean())} | {auc(y, p):.3f} |")
    L += ["", "**The size of the fighting, against a reader who only looks at the last known 13 weeks:** the table's rival gives the share of "
          "earlier quarters of that size that were followed by this many deaths.", "",
          "| Deaths in 13 weeks | Better than that reader (95%) | Moved in time inside each theatre, p |", "|---|---|---|"]
    said = {s: col(S.size["direct"][s], r3) for s in SIZES}
    came = {s: (col(S.y3, r3) >= np.log1p(s) - 1e-9).astype(float) for s in SIZES}
    for s in SIZES:
        g = boot(brier(said[s], came[s]), brier(by_size(S, r3, s), came[s]), r3, S.year)
        L.append(f"| {s:,} or more | {pc(g[0])} ({pc(g[1])} to {pc(g[2])}) | {shifted(said[s], came[s], r3):.3f} |")
    L += ["", "**Is the size chance honest?**", "", "| Deaths in 13 weeks | It said | Theatre-weeks | Said on average | Came true |", "|---|---|---|---|---|"]
    for s in SIZES:
        for a, b in ((0, .05), (.05, .2), (.2, .5), (.5, .8), (.8, 1.01)):
            m = (said[s] >= a) & (said[s] < b)
            if m.sum() >= 20:
                L.append(f"| {s:,} or more | {pc(a, 0)} to {pc(min(b, 1), 0)} | {m.sum():,} | {pc(said[s][m].mean(), 0)} | {pc(came[s][m].mean(), 0)} |")
    size = lambda c: sum((c[s] >= .5).astype(int) for s in SIZES)
    last = {s: (col(S.q["none"], r3) >= np.log1p(s) - 1e-9).astype(float) for s in SIZES}
    L += ["", f"The likeliest of the four sizes was the right one {pc((size(said) == size(came)).mean(), 0)} of the time. Repeating the last known quarter's size was "
          f"right {pc((size(last) == size(came)).mean(), 0)} of the time. The gain is in the chances, not in the single best guess.", ""]

    K_ = [c for c in S.ch if c in S.w]
    C = {c: np.array([S.ch[c].get(d.isoformat(), np.nan) for d in S.mondays]) for c in K_}
    rows = [(c, j) for c in K_ for j in np.flatnonzero((S.year >= TEST_FROM) & ~np.isnan(S.y1[c]) & ~np.isnan(C[c]))]
    own, new = {}, {c: np.full(len(S.mondays), np.nan) for c in K_}
    for Y in range(TEST_FROM, S.year[-1] + 1):
        tr, te = S.train(Y, H1), S.year == Y
        pooled = np.mean([S.y1[c][tr].mean() for c in K_])
        w = logistic(np.vstack([S.f2[u][tr] for u in S.w]), np.concatenate([S.y1[u][tr] for u in S.w]))
        for c in K_:
            own.setdefault(c, np.full(len(S.mondays), np.nan))[te] = (S.y1[c][tr].sum() + 26 * pooled) / (len(tr) + 26)
            new[c][te] = sig(w[0] + S.f2[c][te] @ w[1:])
    y, b = col(S.y1, rows), col(own, rows)
    L += [f"**The same tests on the country chances the site shows today** ({len(K_)} countries with 25 deaths or more since 1989, {len(rows):,} country-weeks):", "",
          "| Forecast for a country | Better than its own rate (95%) | AUC | Moved in time inside each country, p |", "|---|---|---|---|"]
    for n, x in (("the live country chance", C), ("this study's forecast, made for the country", new)):
        p = col(x, rows)
        g = boot(brier(p, y), brier(b, y), rows, S.year)
        L.append(f"| {n} | {pc(g[0])} ({pc(g[1])} to {pc(g[2])}) | {auc(y, p):.3f} | {shifted(p, y, rows, n=200):.3f} |")
    g = boot(brier(col(new, rows), y), brier(col(C, rows), y), rows, S.year)
    L += ["", f"This study's forecast is {pc(g[0])} ({pc(g[1])} to {pc(g[2])}) better than the live country chance on those rows."]
    return L


def outlook(S, ch, now, names):
    """What the forecast says on one Monday, for each of these places."""
    n0 = lambda v: f"{np.expm1(v):,.0f}"
    L = ["| Theatre | Deaths, last 13 known weeks | 25 or more in the next 13 weeks | 250 or more | 2,500 or more | 80% range | Escalation in 4 weeks | Usual |",
         "|---|---|---|---|---|---|---|---|"]
    for t in names:
        L.append(f"| {t} | {n0(S.f2[t][now][1])} | " + " | ".join(pc(S.size["direct"][s][t][now], 0) for s in SIZES) +
                 f" | {n0(S.lo[t][now])} to {n0(S.hi[t][now])} | {pc(S.p[ch][t][now], 0)} | {pc(S.p['base'][t][now], 0)} |")
    return L


# ------------------------------------------------------------------ the report
pc = lambda x, d=1: "n/a" if x is None or np.isnan(x) else f"{100 * x:.{d}f}%"
yes = lambda b: "yes" if b else "**no**"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ucdp", default="", help="UCDP's files; without it the site's own record is read")
    ap.add_argument("--fit", action="store_true", help="write the build's weights and stop")
    ap.add_argument("--cache", default="")
    ap.add_argument("--report", default=REPORT)
    a = ap.parse_args(argv)
    if a.fit:
        return print("fitted through", fit()["fitted_through"])
    S = Study(a.ucdp, a.cache)
    out = {}

    def table(rows, names):
        rows = [(t, j) for t, j in rows if not any(np.isnan(S.p[k][t][j]) for k in names)]      # the days every one of them has
        y, b = col(S.y1, rows), col(S.p["base"], rows)
        L = ["| Forecast | What it is | Brier | Better than the theatre's own rate (95%) | AUC | AUC inside each theatre |", "|---|---|---|---|---|---|"]
        for k in names:
            p = col(S.p[k], rows)
            sk = boot((p - y) ** 2, (b - y) ** 2, rows, S.year)
            ins = [auc(y[m], p[m]) for t in S.th if 5 <= y[m := np.array([x[0] == t for x in rows])].sum() <= m.sum() - 5]
            out[k] = ((p - y) ** 2).mean()
            L.append(f"| {k} | {SAYS[k]} | {out[k]:.4f} | " + ("" if k == "base" else f"{pc(sk[0])} ({pc(sk[1])} to {pc(sk[2])})") +
                     f" | {auc(y, p):.3f} | {np.mean(ins):.3f} |")
        return L
    cand = ["R5", "R6", "D1", "D2", "D3"]
    r0 = S.rows(CHOOSE)
    choose = table(r0, ["base"] + cand)
    best = min(out[k] for k in cand)
    ch = next(k for k in ("R6", "R5", "D1", "D2", "D3") if out[k] <= best * 1.01)
    years = range(TEST_FROM, S.year[-1] + 1)
    r1 = S.rows(years)
    y, p, b = col(S.y1, r1), col(S.p[ch], r1), col(S.p["base"], r1)
    test = table(r1, ["base"] + [k for k in cand if k == ch or k in ("R5", "R6")])
    g1 = boot((p - y) ** 2, (b - y) ** 2, r1, S.year)
    had = [(t, j) for t, j in r1 if not np.isnan(S.p["old"][t][j])]
    yo, po, oo, bo = (col(x, had) for x in (S.y1, S.p[ch], S.p["old"], S.p["base"]))
    g2 = boot((po - yo) ** 2, (oo - yo) ** 2, had, S.year)
    g3 = shifted(p, y, r1)
    bd = bands(p, y, r1, S.year)
    gates = [g1[1] > 0, g2[0] > 0, g3 < .05, all(x[-1] for x in bd)]

    r3 = S.rows(CHOOSE, y=S.y3)
    err = lambda k, rows: (col(S.q[k], rows) - col(S.y3, rows)) ** 2
    e0 = {k: err(k, r3).mean() for k in S.q}
    c3 = "sum" if e0["sum"] <= e0["direct"] * 1.01 else "direct"
    r3 = S.rows(years, y=S.y3)
    e1 = {k: err(k, r3) for k in S.q}
    g4 = boot(e1[c3], e1["none"], r3, S.year)
    inside = np.mean([(S.lo[t][j] - 1e-9 <= S.y3[t][j] <= S.hi[t][j] + 1e-9) for t, j in r3])

    # T2, the old target, on the days the old model scores
    r2 = [(t, j) for t, j in had if S.known2[t][j]]
    y2 = col(S.codebook, r2)
    t2 = {k: auc(y2, col(x, r2)) for k, x in (("old", S.raw_old), (ch, S.p[ch]))}

    L = ["# A forecast made for the theatre itself", "",
         f"Written by `tools/theatre-forecast-study.py` under `THEATRE_FORECAST_PLAN.md` (written before these numbers). UCDP deaths to {S.last}.",
         "Nothing here is edited by hand; rerun the tool to rewrite it.", "",
         "## T1: will the theatre's fighting escalate in the next four weeks?", "",
         f"### Choice, Mondays of {CHOOSE[0]} and {CHOOSE[1]} ({len(r0):,} theatre-weeks, {pc(col(S.y1, r0).mean())} followed by an escalation)", ""] + choose + [
         "", f"**Chosen: {ch}** ({SAYS[ch]}).", "",
         f"### Test, Mondays from {TEST_FROM} to {S.mondays[max(j for _, j in r1)]} ({len(r1):,} theatre-weeks, {pc(y.mean())} followed), read once", ""] + test + [
         "", "| Test | Result | Passes |", "|---|---|---|",
         f"| 1. Beats the theatre's own rate | {pc(g1[0])} better, 95% interval {pc(g1[1])} to {pc(g1[2])} | {yes(gates[0])} |",
         f"| 2. Beats the old theatre chance, refitted to this target ({len(had):,} theatre-weeks) | {pc(g2[0])} better, {pc(g2[1])} to {pc(g2[2])}; AUC "
         f"{auc(yo, po):.3f} against {auc(yo, oo):.3f} | {yes(gates[1])} |",
         f"| 3. Beats itself moved in time | p = {g3:.3f} | {yes(gates[2])} |",
         f"| 4. Is honest in every band | see below | {yes(gates[3])} |", "",
         f"**{'Passes' if all(gates) else 'Does not pass'}.** The old chance itself is {pc(1 - ((oo - yo) ** 2).mean() / ((bo - yo) ** 2).mean())} better than the "
         "theatre's own rate on those rows.", "",
         "| It said | Theatre-weeks | Said on average | Came true (95%) | Honest |", "|---|---|---|---|---|"] + [
         f"| {pc(x[0], 0)} to {pc(min(x[1], 1), 0)} | {x[2]:,} | {pc(x[3])} | {pc(x[4])} ({pc(x[5])} to {pc(x[6])}) | {yes(x[7])} |" for x in bd] + [
         "", "## T2: the old model's own target, a coded event within 30 days (reported, decides nothing)", "",
         f"On the {len(r2):,} theatre-weeks the old model scores, AUC {t2['old']:.3f} for the old chance and {t2[ch]:.3f} for {ch}, which was never fitted to it.", "",
         "## T3 and T4: deaths in the next 13 weeks", "",
         "| Forecast | Squared error in logs, choice years | Test years | Better than no change (95%) |", "|---|---|---|---|"]
    for k, s in (("none", "no change"), ("sum", "sum of country forecasts"), ("direct", "direct for the theatre")):
        g = boot(e1[k], e1["none"], r3, S.year)
        L.append(f"| {s}{' (chosen)' if k == c3 else ''} | {e0[k]:.3f} | {e1[k].mean():.3f} | " + ("" if k == "none" else f"{pc(g[0])} ({pc(g[1])} to {pc(g[2])})") + " |")
    L += ["", f"**{'Passes' if g4[1] > 0 else 'Does not pass'}.** The range that should hold 80% of outcomes held {pc(inside)} of {len(r3):,}.", "",
          "| Deaths in 13 weeks | Came true | Better than the theatre's own rate (95%) | AUC |", "|---|---|---|---|"]
    for s in SIZES:
        ys = (col(S.y3, r3) >= np.log1p(s) - 1e-9).astype(float)
        a1, b1 = col(S.size["direct"][s], r3), col(S.size["base"][s], r3)
        g = boot((a1 - ys) ** 2, (b1 - ys) ** 2, r3, S.year)
        L.append(f"| {s:,} or more | {pc(ys.mean())} | {pc(g[0])} ({pc(g[1])} to {pc(g[2])}) | {auc(ys, a1):.3f} |")
    L += after(S, ch, r1, r3)
    now = int(np.flatnonzero(known_weeks(S.mondays) >= S.nw)[0])          # the first Monday that knows everything read here
    L += ["", f"## Theatre by theatre, and what it would say on {S.mondays[now]}", "",
          "| Theatre | Weeks an escalation followed, test years | Better than own rate |", "|---|---|---|"]
    for t in S.th:
        m = np.array([x[0] == t for x in r1])
        L.append(f"| {t} | {pc(y[m].mean(), 0)} | " + ("n/a: none followed" if not y[m].any() else pc(1 - ((p[m] - y[m]) ** 2).mean() / ((b[m] - y[m]) ** 2).mean(), 0)) + " |")
    L += [""] + outlook(S, ch, now, S.th)
    quiet = np.array([x[0] in STANDOFFS for x in r1])
    r2s = [x for x in r2 if x[0] in STANDOFFS]
    L += ["", f"Five theatres are standoffs with little or no fighting ({', '.join(STANDOFFS)}). An escalation of deaths followed {pc(y[quiet].mean())} of their weeks, so a "
          f"forecast of deaths says almost nothing about them. The old chance does not either: on its own target its AUC there was {auc(col(S.codebook, r2s), col(S.raw_old, r2s)):.3f} "
          f"on {len(r2s):,} theatre-weeks, where 0.5 is a coin toss.", ""]
    Z = Study(a.ucdp, a.cache, wars=True)
    rz = Z.rows(years)
    yz, pz, bz = (col(x, rz) for x in (Z.y1, Z.p[ch], Z.p["base"]))
    g = boot((pz - yz) ** 2, (bz - yz) ** 2, rz, Z.year)
    L += ["## The same forecast on whole wars", "",
          "Read after the test. Seven Middle East theatres are one linked war and two Sahel ones another; here each is one place, with Somalia added and the other "
          f"theatres as they are ({len(Z.th)} places). The chance of an escalation is then {pc(g[0])} ({pc(g[1])} to {pc(g[2])}) better than each place's own rate, AUC {auc(yz, pz):.3f}.", ""] + \
        outlook(Z, ch, now, WARS) + [""]
    with open(a.report, "w") as f:
        f.write("\n".join(L))
    print(json.dumps({"chosen": ch, "gates": [bool(g) for g in gates], "g1": g1, "g2": g2, "g3": g3, "t3": c3, "g4": g4, "t2": t2}, default=float))


if __name__ == "__main__":
    main()
