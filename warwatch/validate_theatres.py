#!/usr/bin/env python3
"""Phase 5b: theatre chances built from their countries, by two routes, tested side by side (docs/THEATRE_ROUTES_PLAN.md, written
before the first run; this file follows it and does not change it).

    python3 warwatch/validate_theatres.py report   # both routes' tests and the choice between them -> docs/THEATRE_ROUTES.md
    python3 warwatch/validate_theatres.py fit      # the same, then the fit on all rows -> data/theatre_weights.json

Like validate.py it needs numpy, pandas and scipy and reads only committed data: the country record, the codebook, theatres.json
and the country model's rules (validate_country.py, whose folds give route A its members' out-of-sample chances).

Route B: validate.py's model (global intercept, theatre offsets, three codebook-history terms, family weights >= 0) on the theatre
sums of theatresums.py. Route A: each core and spillover member's escalation-week chance from the country model, combined as
1 - prod(1 - w p) and calibrated as logit P = a_theatre + b logit(raw). Rows are theatre-days from 2018; labels follow
theatres.touches (the member rule); test years 2021 to 2026, each scored by models fitted on earlier years only.
"""
import csv
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countries as K  # noqa: E402
import stats  # noqa: E402
import theatres as T  # noqa: E402
import theatresums as TS  # noqa: E402
import validate_country as V  # noqa: E402

ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, "data")
WEIGHTS = os.path.join(DATA, "theatre_weights.json")
REPORT = os.path.join(ROOT, "docs", "THEATRE_ROUTES.md")

FIRST_DAY = dt.date(2018, 1, 1)
TEST_YEARS = range(2021, 2027)
HORIZON, POST, EMBARGO = 30, 30, 30
BANDS = (0.05, 0.10, 0.25)
LEVELS = ("Normal", "Watch", "Elevated", "Critical")
LAMBDAS = (0.3, 1, 3, 10, 30, 100)
LAM_T, LAM_H = 10.0, 1.0
BASE_PRIOR = 1000                 # pseudo-days of the 17 theatres' pooled rate mixed into each theatre's base rate
BOOT = 40
CHANCE_W = {"core": 1.0, "spillover": 0.5, "party": 0.0}   # parties wait for an acts model that passes (the plan, Route A)
FAMS = list(V.FAMS)
SIGN = {f: 1 if V.FAMILIES[f][2] == "up" else -1 for f in FAMS}
LAG = {f: V.FAMILIES[f][3] for f in FAMS}
SCALE = {f: V.SCALE[V.FAMILIES[f][1]] for f in FAMS}
EXTRA = (("net_tests", "ooni", "count"),)
HIST = ["ev_1y", "ev_3y", "since"]
CHECK_CELLS = 2000


# ------------------------------------------------------------------ theatre series (theatresums, as arrays)
def sum_z(vals, ends, lag, scale):
    """vals: [member, day]. z on each end of the sum over the members that count there (theatresums.summed), grouped by which
    members count so each group's series is scored once."""
    k, D = vals.shape
    obs = ~np.isnan(vals)
    cs = np.concatenate([np.zeros((k, 1)), np.cumsum(obs, 1)], 1)
    cut = np.asarray(ends) - lag
    hi = np.clip(cut + 1, 0, D)
    lo = np.clip(cut - TS.LOOKBACK + 1, 0, D)
    act = (cs[:, hi] - cs[:, lo]) > 0                   # [member, end]
    z = np.full(len(ends), np.nan)
    keys = [tuple(col) for col in act.T]
    for key in set(keys):
        if not any(key):
            continue
        sel = np.array([kk == key for kk in keys])
        A = np.array(key)
        all_ = obs[A].all(0)
        series = np.where(all_, np.nansum(vals[A], 0), np.nan)
        z[sel] = V.zscores(series, np.asarray(ends)[sel], lag, scale)
    return z


def pool_series(shares, dens, minimum):
    both = ~np.isnan(shares) & ~np.isnan(dens)
    num = np.where(both, shares / 100.0 * dens, 0.0).sum(0)
    den = np.where(both, dens, 0.0).sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where((den >= minimum) & (den > 0), 100.0 * num / den, np.nan)


def theatre_evidence(rec, core_ix, ends):
    """{family: evidence 0..5 (NaN where none) on each end} for one theatre."""
    out = {}
    for f in FAMS:
        kind = TS.how(f)
        if kind == "sum":
            z = sum_z(rec[f][core_ix], ends, LAG[f], SCALE[f])
        elif kind == "pool":
            den, mn = TS.POOL[f]
            z = V.zscores(pool_series(rec[f][core_ix], rec[den][core_ix], mn), ends, LAG[f], SCALE[f])
        else:
            zs = np.vstack([V.zscores(rec[f][i], ends, LAG[f], SCALE[f]) for i in core_ix])
            e = np.clip(zs * SIGN[f], 0, 5)
            out[f] = np.where(np.isnan(e).all(0), np.nan, np.nanmax(np.where(np.isnan(e), -1, e), 0))
            continue
        out[f] = np.clip(z * SIGN[f], 0, 5)
    return out


def _series_dict(row):
    j = np.where(~np.isnan(row))[0]
    return {(V.DAY0 + dt.timedelta(days=int(k))).isoformat(): float(row[k]) for k in j}


def check(rec, core, ends, E, rng, n=CHECK_CELLS):
    """theatresums + stats.score_series against the arrays on n random (theatre, family, day) cells -> (cells, worst difference, bad)."""
    worst, done = 0.0, 0
    ths = list(core)
    cache = {}
    for _ in range(n):
        t = ths[rng.integers(len(ths))]
        f = FAMS[rng.integers(len(FAMS))]
        k = int(rng.integers(len(ends)))
        cut = (V.DAY0 + dt.timedelta(days=int(ends[k] - LAG[f]))).isoformat()
        kind = TS.how(f)

        def member(metric, i):
            key = (metric, i)
            if key not in cache:
                cache[key] = _series_dict(rec[metric][i])
            return cache[key]
        if kind == "strongest":
            best = None
            for i in core[t]:
                pts = [p for p in sorted(member(f, i).items()) if p[0] <= cut][-V.KEEP:]
                r = stats.score_series(pts, "daily", scale=SCALE[f]) if pts else None
                if r is not None:
                    e = min(5.0, max(0.0, SIGN[f] * r["z"]))
                    best = e if best is None else max(best, e)
            mine, theirs = E[t][f][k], best
        else:
            if kind == "sum":
                s = TS.summed({i: member(f, i) for i in core[t]}, cut)
            else:
                den, mn = TS.POOL[f]
                s = TS.pooled({i: member(f, i) for i in core[t]}, {i: member(den, i) for i in core[t]}, mn, cut)
            pts = sorted(s.items())[-V.KEEP:]
            r = stats.score_series(pts, "daily", scale=SCALE[f]) if pts else None
            mine, theirs = E[t][f][k], (None if r is None else min(5.0, max(0.0, SIGN[f] * r["z"])))
        if theirs is None or np.isnan(mine):
            if (theirs is None) != bool(np.isnan(mine)):
                return done, float("inf"), (t, f, k, theirs, mine)
        else:
            worst = max(worst, abs(theirs - mine))
        done += 1
    return done, worst, None


# ------------------------------------------------------------------ labels and history
def filing_dates():
    """{theatre: [dates]} as events.csv files them, with one copy per site_theatre, as validate.py reads them."""
    out = {}
    with open(os.path.join(DATA, "events.csv"), newline="") as f:
        for r in csv.DictReader(f):
            d = dt.date.fromisoformat(r["date"])
            out.setdefault(r["theatre"], []).append(d)
            for s in [x for x in r["site_theatre"].split(";") if x]:
                out.setdefault(s, []).append(d)
    return out


def history(days, starts):
    """validate.py's three history terms on each day, from the event starts strictly before it."""
    ed = np.array(sorted(d.toordinal() for d in starts))
    o = np.array([d.toordinal() for d in days])
    if not len(ed):
        return np.column_stack([np.zeros(len(o)), np.zeros(len(o)), np.full(len(o), 1.0)])
    n_before = np.searchsorted(ed, o, side="left")
    h1 = n_before - np.searchsorted(ed, o - 365, side="left")
    h3 = n_before - np.searchsorted(ed, o - 1095, side="left")
    last = np.where(n_before > 0, ed[np.maximum(n_before - 1, 0)], -10 ** 9)
    since = np.minimum(np.where(n_before > 0, o - last, 3650), 3650)
    return np.column_stack([np.minimum(h1, 3) / 3, np.minimum(h3, 5) / 5, np.log1p(since) / np.log1p(3650)])


# ------------------------------------------------------------------ the table
def table(check_cells=CHECK_CELLS):
    rows = K.load()
    ix3 = {r["iso3"]: i for i, r in enumerate(rows)}
    spec = T.load()
    names = list(spec["theatres"])
    watched = T.watched(spec)
    t0 = time.time()
    last, rec, deaths, read = V.load_record(rows, extra=EXTRA)
    print(f"record read through {last} in {time.time() - t0:.0f}s", flush=True)
    scope = T.scope()
    _, through = V.codebook()
    days = [FIRST_DAY + dt.timedelta(days=k) for k in range((through - FIRST_DAY).days + 1)]
    ends = np.array([V.day_index(d) for d in days])
    core = {t: [ix3[c] for c in spec["theatres"][t]["core"]] for t in names}
    t0 = time.time()
    E = {t: theatre_evidence(rec, core[t], ends) for t in names}
    print(f"scored {len(FAMS)} families x {len(names)} theatres x {len(days)} days in {time.time() - t0:.0f}s", flush=True)
    done, worst, bad = check(rec, core, ends, E, np.random.default_rng(7), check_cells) if check_cells else (0, 0.0, None)
    if bad or worst > 1e-6:
        sys.exit(f"theatre series differ from theatresums and stats.score_series: worst {worst}, cell {bad}")
    print(f"checked {done} cells against theatresums and stats.score_series: worst difference {worst:.2e}", flush=True)
    filing = filing_dates()
    B = []
    for t in names:
        starts = [dt.date.fromisoformat(x) for x in T.theatre_dates(t, events=scope, d=spec)]
        since = T.watched_from(t, spec)
        known = [d for d in starts if d >= since]
        y, excl, unk, eid = V.label(days, known, through, since)
        fy, fexcl, funk, _ = V.label(days, filing.get(t, []), through, since)
        B.append({"theatre": t, "y": y, "lab": ~excl & ~unk, "eid": eid, "fy": fy, "flab": ~fexcl & ~funk,
                  "H": history(days, known), "E": np.column_stack([E[t][f] for f in FAMS])})
    n = len(days)
    S = {
        "theatre": np.concatenate([[b["theatre"]] * n for b in B]),
        "date": np.tile(np.array([d.toordinal() for d in days]), len(B)),
        "year": np.tile(np.array([d.year for d in days]), len(B)),
        "y": np.concatenate([b["y"] for b in B]), "lab": np.concatenate([b["lab"] for b in B]),
        "eid": np.concatenate([np.where(b["eid"] >= 0, b["eid"] + 100000 * k, -1) for k, b in enumerate(B)]),
        "fy": np.concatenate([b["fy"] for b in B]), "flab": np.concatenate([b["flab"] for b in B]),
        "H": np.vstack([b["H"] for b in B]), "E": np.vstack([b["E"] for b in B]),
    }
    S["watched"] = np.isin(S["theatre"], watched)
    return {"rows": rows, "ix3": ix3, "spec": spec, "names": names, "watched": watched, "days": days, "ends": ends, "S": S,
            "through": through, "record_through": last, "check": (done, worst), "core": core, "rec": rec, "deaths": deaths}


# ------------------------------------------------------------------ route B
def design_b(S, watched):
    Off = np.column_stack([(S["theatre"] == t).astype(float) for t in watched])
    X = np.hstack([np.ones((len(S["y"]), 1)), Off, S["H"], np.nan_to_num(S["E"]) / 5.0])
    pen = np.r_[0.0, np.full(len(watched), LAM_T), np.full(len(HIST), LAM_H), np.zeros(len(FAMS))]
    return X, pen, 1 + len(watched) + len(HIST)


def base_rates(S, y, mask, watched):
    g = y[mask & S["watched"]].mean()
    out = {t: (y[mask & (S["theatre"] == t)].sum() + BASE_PRIOR * g) / ((mask & (S["theatre"] == t)).sum() + BASE_PRIOR) for t in watched}
    return out, float(g)


def base_of(S, b, g):
    return np.array([b.get(t, g) for t in S["theatre"]])


def published(S, raw, base, lab):
    """(gamma, phi) refitted each test year on earlier test years only, (0.6, 0.5) for the first two, as validate.py."""
    pub = np.full(len(raw), np.nan)
    gp = {}
    for Y in TEST_YEARS:
        te = lab & (S["year"] == Y) & ~np.isnan(raw)
        prev = lab & S["watched"] & (S["year"] < Y) & (S["year"] >= TEST_YEARS[0]) & ~np.isnan(raw)
        g, ph = V.fit_shrink(raw, base, S["y"], prev) if Y >= TEST_YEARS[0] + 2 and prev.any() else (0.6, 0.5)
        gp[Y] = (g, ph)
        pub[te] = V.shrink(raw[te], base[te], g, ph)
    return pub, gp


def rolling_b(S, X, pen, lower, watched, lam):
    raw, base = np.full(len(S["y"]), np.nan), np.full(len(S["y"]), np.nan)
    thetas = {}
    for Y in TEST_YEARS:
        cut = dt.date(Y, 1, 1).toordinal() - EMBARGO
        tr = S["lab"] & S["watched"] & (S["date"] < cut)
        te = S["lab"] & S["watched"] & (S["year"] == Y)
        th = V.fit(X[tr], S["y"][tr], pen, lower, lam)
        thetas[Y] = th
        raw[te] = V.sigmoid(X[te] @ th)
        b, g = base_rates(S, S["y"], tr, watched)
        base[te] = base_of(S, b, g)[te]
    return raw, base, thetas


# ------------------------------------------------------------------ route A: members' escalation chances
def country_folds(lam):
    """5a's rolling test, refitted with its own rules and ridge strength, keeping each fold: -> (table, S, folds, gp_esc, conts).
    folds[Y] = (theta, tests, families on, base rates); gp_esc[Y] = the escalation shrink 5a publishes with in year Y."""
    tb = V.table(check_cells=0)
    conts = sorted(set(tb["cont"]))
    n_ctry = len(tb["iso3"])
    S = V.stack(tb, ("esc", "hit", "acts"))
    raw = np.full(len(S["y"]), np.nan)
    base = np.full(len(S["y"]), np.nan)
    folds = {}
    t0 = time.time()
    for Y in V.TEST_YEARS:
        cut = dt.date(Y, 1, 1).toordinal() - V.EMBARGO
        tr = S["lab"] & (S["date"] < cut)
        te = S["lab"] & (S["year"] == Y)
        fo = V.Fold(S, tr, conts, n_ctry, ["hit", "esc"])
        th = V.fit(fo.X[fo.rows(tr)], S["y"][tr & fo.sub], fo.pen, fo.lower, lam)
        raw[te & fo.sub] = V.sigmoid(fo.X[fo.rows(te)] @ th)
        b = V.base_rates(S, tr, n_ctry)
        m = te & fo.sub
        base[m] = [b.get((t, int(c)), np.nan) for t, c in zip(S["task"][m], S["country"][m])]
        folds[Y] = (th, fo.tests, fo.fams_on, b)
    _, gp = V.published(S, raw, base, "esc")
    pub, _ = V.published(S, raw, base, "esc")
    ok = S["lab"] & (S["task"] == "esc") & ~np.isnan(pub)
    print(f"country folds refitted in {time.time() - t0:.0f}s; escalation Brier skill "
          f"{1 - V.brier(S['y'][ok], pub[ok]) / V.brier(S['y'][ok], base[ok]):+.4f} (5a's report: the same rules)", flush=True)
    return tb, S, folds, gp, conts


def member_chances(tb, folds, gp, conts, isos, days):
    """{iso3: escalation chance on each day}, each year's from the country fold that held it out (NaN before the first test year)."""
    ix = {c: i for i, c in enumerate(tb["iso3"])}
    by3 = {}
    for r in tb["esc_rows"]:
        by3.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    last, rec, deaths, _ = V.load_record(tb["rows"])
    ends = np.array([V.day_index(d) for d in days])
    years = np.array([d.year for d in days])
    nt, nc, n_ctry = 2, len(conts), len(tb["iso3"])
    out = {}
    for c3 in isos:
        i = ix[c3]
        cont = tb["cont"][i]
        H = V.history(days, by3.get(c3, []), deaths[i])
        Ev = {f: np.nan_to_num(np.clip(V.zscores(rec[f][i], ends, V.FAMILIES[f][3], V.SCALE[V.FAMILIES[f][1]]) * SIGN[f], 0, 5)) / 5.0 for f in FAMS}
        p = np.full(len(days), np.nan)
        for Y, (th, tests, fams_on, b) in folds.items():
            m = years == Y
            if not m.any():
                continue
            z = th[1] + th[nt + conts.index(cont)] + th[nt + nc + i] + H[m] @ th[nt + nc + n_ctry:nt + nc + n_ctry + len(V.HIST)]
            for k, j in enumerate(fams_on):
                f = FAMS[j]
                if V.passed(tests, f, cont):
                    z = z + th[nt + nc + n_ctry + len(V.HIST) + k] * Ev[f][m]
            g, ph = gp[Y]
            p[m] = V.shrink(V.sigmoid(z), np.full(m.sum(), b[("esc", i)]), g, ph)
        out[c3] = p
    return out


def raw_a(S, spec, names, chance, n_days):
    """1 - prod(1 - w p) over each theatre's core and spillover members, on the table's rows."""
    out = np.full(len(S["y"]), np.nan)
    for k, t in enumerate(names):
        m = spec["theatres"][t]
        q = np.ones(n_days)
        for role in ("core", "spillover", "party"):
            w = CHANCE_W[role]
            for c in m[role]:
                if w > 0:
                    q = q * (1 - w * chance[c])
        out[k * n_days:(k + 1) * n_days] = 1 - q
    return out


def design_a(S, watched, ra):
    Off = np.column_stack([(S["theatre"] == t).astype(float) for t in watched])
    X = np.hstack([np.ones((len(S["y"]), 1)), Off, V.logit(np.nan_to_num(ra, nan=0.5))[:, None]])
    pen = np.r_[0.0, np.full(len(watched), LAM_T), 0.0]
    return X, pen, 1 + len(watched)


def rolling_a(S, XA, penA, lowA, ra, watched):
    raw, base = np.full(len(S["y"]), np.nan), np.full(len(S["y"]), np.nan)
    thetas = {}
    have = ~np.isnan(ra)
    for Y in TEST_YEARS:
        cut = dt.date(Y, 1, 1).toordinal() - EMBARGO
        tr = S["lab"] & S["watched"] & (S["date"] < cut) & have
        te = S["lab"] & S["watched"] & (S["year"] == Y) & have
        th = V.fit(XA[tr], S["y"][tr], penA, lowA, 0.0)
        thetas[Y] = th
        raw[te] = V.sigmoid(XA[te] @ th)
        b, g = base_rates(S, S["y"], S["lab"] & (S["date"] < cut), watched)
        base[te] = base_of(S, b, g)[te]
    return raw, base, thetas


# ------------------------------------------------------------------ gates and the choice
def clusters(S, ok):
    return np.char.add(S["theatre"][ok].astype(str), S["year"][ok].astype(str))


def shifted(S, y, p, ok, n=300, seed=2):
    """validate.py's control: each theatre's chances shifted circularly by at least 60 days, 300 times."""
    rng = np.random.default_rng(seed)
    rows = {t: np.where(ok & (S["theatre"] == t))[0] for t in np.unique(S["theatre"][ok])}
    a = []
    for _ in range(n):
        q = p.copy()
        for t, r in rows.items():
            if len(r) > 200:
                q[r] = np.roll(p[r], rng.integers(60, len(r) - 60))
        a.append(V.auc(y[ok], q[ok]))
    return np.array(a)


def gates(S, y, pub, base, ok):
    bss = 1 - V.brier(y[ok], pub[ok]) / V.brier(y[ok], base[ok])
    a = V.auc(y[ok], pub[ok])
    lo, hi = V.boot_auc(y[ok], pub[ok], clusters(S, ok))
    sa = shifted(S, y, pub, ok)
    p_auc = float((sa >= a).mean())
    return {"bss": round(float(bss), 4), "brier": round(V.brier(y[ok], pub[ok]), 5), "auc": round(float(a), 3), "auc_lo": round(float(lo), 3),
            "auc_hi": round(float(hi), 3), "shuffle_p": round(p_auc, 3), "shuffle_median": round(float(np.median(sa)), 3),
            "rows": int(ok.sum()), "positive": int(y[ok].sum()), "events": int(len(set(S["eid"][ok & (y == 1)]))),
            "pass": bool(bss > 0 and lo > 0.5 and p_auc < 0.05)}


def brier_diff(S, y, pa, pb, ok, n=500, seed=4):
    """Brier(A) - Brier(B) on the rows in ok, and its 95% interval from theatre-years resampled n times."""
    cl = clusters(S, ok)
    da = (pa[ok] - y[ok]) ** 2 - (pb[ok] - y[ok]) ** 2
    uc = np.unique(cl)
    idx = {c: np.where(cl == c)[0] for c in uc}
    rng = np.random.default_rng(seed)
    bs = [np.mean(np.concatenate([da[idx[c]] for c in rng.choice(uc, len(uc))])) for _ in range(n)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return float(da.mean()), float(lo), float(hi)


def blend(pa, pb):
    return V.sigmoid((V.logit(pa) + V.logit(pb)) / 2)


def filing_scores(S, pub, ok_rows):
    """The same chances against the filing labels (reference): AUC with its interval, Brier skill against each theatre's
    filing-label rate on the years before."""
    y, lab = S["fy"], S["flab"]
    ok = ok_rows & lab
    base = np.full(len(y), np.nan)
    for Y in TEST_YEARS:
        cut = dt.date(Y, 1, 1).toordinal() - EMBARGO
        b, g = base_rates(S, y, lab & (S["date"] < cut), sorted(set(S["theatre"][S["watched"]])))
        m = ok & (S["year"] == Y)
        base[m] = base_of(S, b, g)[m]
    bss = 1 - V.brier(y[ok], pub[ok]) / V.brier(y[ok], base[ok])
    a = V.auc(y[ok], pub[ok])
    lo, hi = V.boot_auc(y[ok], pub[ok], clusters(S, ok))
    return {"bss": round(float(bss), 4), "auc": round(float(a), 3), "auc_lo": round(float(lo), 3), "auc_hi": round(float(hi), 3),
            "rows": int(ok.sum()), "positive": int(y[ok].sum())}


# ------------------------------------------------------------------ run
def run(write, check_cells=CHECK_CELLS):
    tt = table(check_cells=check_cells)
    S, watched, names, spec = tt["S"], tt["watched"], tt["names"], tt["spec"]
    y = S["y"]
    XB, penB, lowB = design_b(S, watched)
    sel = {}
    for lam in LAMBDAS:
        rawb, baseb, thb = rolling_b(S, XB, penB, lowB, watched, lam)
        pubb, gpb = published(S, rawb, baseb, S["lab"] & S["watched"])
        ok = S["lab"] & S["watched"] & ~np.isnan(pubb)
        sel[lam] = (V.brier(y[ok], pubb[ok]), rawb, baseb, pubb, gpb, thb)
        print(f"route B, lambda {lam}: OOS Brier {sel[lam][0]:.5f}", flush=True)
    lam = min(sel, key=lambda k: sel[k][0])
    _, rawb, baseb, pubb, gpb, thb = sel[lam]
    cw = json.load(open(V.WEIGHTS))
    ctb, cS, folds, gpe, conts = country_folds(cw["lambda_w"])
    isos = sorted({c for t in names for r in ("core", "spillover") for c in spec["theatres"][t][r]})
    t0 = time.time()
    chance = member_chances(ctb, folds, gpe, conts, isos, tt["days"])
    print(f"daily escalation chances for {len(isos)} members in {time.time() - t0:.0f}s", flush=True)
    ra = raw_a(S, spec, names, chance, len(tt["days"]))
    XA, penA, lowA = design_a(S, watched, ra)
    rawa, basea, tha = rolling_a(S, XA, penA, lowA, ra, watched)
    puba, gpa = published(S, rawa, basea, S["lab"] & S["watched"])
    ok = S["lab"] & S["watched"] & ~np.isnan(pubb) & ~np.isnan(puba)
    res = {"lam": lam, "sel": {k: v[0] for k, v in sel.items()}, "gpb": gpb, "gpa": gpa}
    res["B"] = gates(S, y, pubb, baseb, ok)
    print("route B", json.dumps(res["B"]), flush=True)
    res["A"] = gates(S, y, puba, baseb, ok)
    print("route A", json.dumps(res["A"]), flush=True)
    d, lo, hi = brier_diff(S, y, puba, pubb, ok)
    choice = ("A" if d < 0 else "B") if (lo > 0 or hi < 0) else "blend"
    pubc = {"A": puba, "B": pubb, "blend": blend(puba, pubb)}[choice]
    res.update(diff=(d, lo, hi), choice=choice)
    res["chosen"] = gates(S, y, pubc, baseb, ok)
    print("choice", choice, round(d, 6), round(lo, 6), round(hi, 6), json.dumps(res["chosen"]), flush=True)
    res["filing"] = {"A": filing_scores(S, puba, ok), "B": filing_scores(S, pubb, ok), "chosen": filing_scores(S, pubc, ok)}
    res.update(pub={"A": puba, "B": pubb, "chosen": pubc}, base=baseb, ok=ok, ra=ra, chance=chance, thb=thb, tha=tha)
    if write:
        res["model"] = final(tt, res, XB, penB, lowB, XA, penA, lowA)
    write_report(tt, res)
    return res


def final(tt, res, XB, penB, lowB, XA, penA, lowA):
    S, watched = tt["S"], tt["watched"]
    y = S["y"]
    rng = np.random.default_rng(3)
    mB = S["lab"] & S["watched"]
    mA = mB & ~np.isnan(res["ra"])
    thB = V.fit(XB[mB], y[mB], penB, lowB, res["lam"])
    thA = V.fit(XA[mA], y[mA], penA, lowA, 0.0)
    bootB, bootA = [], []
    t0 = time.time()
    clB, clA = clusters(S, mB), clusters(S, mA)
    uc = np.unique(clB)
    for _ in range(BOOT):
        cnt = dict(zip(*np.unique(rng.choice(uc, len(uc)), return_counts=True)))
        bootB.append(V.fit(XB[mB], y[mB], penB, lowB, res["lam"], w=np.array([cnt.get(c, 0) for c in clB], float), theta0=thB))
        bootA.append(V.fit(XA[mA], y[mA], penA, lowA, 0.0, w=np.array([cnt.get(c, 0) for c in clA], float), theta0=thA))
    print(f"{BOOT} bootstrap refits of both routes in {time.time() - t0:.0f}s", flush=True)
    b, g = base_rates(S, y, mB, watched)
    nw = len(watched)

    def packB(th):
        return {"intercept": round(float(th[0]), 5), "offset": {t: round(float(th[1 + k]), 5) for k, t in enumerate(watched)},
                "hist": [round(float(x), 5) for x in th[1 + nw:1 + nw + len(HIST)]],
                "w": {f: round(float(th[1 + nw + len(HIST) + j]), 5) for j, f in enumerate(FAMS)}}

    def packA(th):
        return {"a0": round(float(th[0]), 5), "a": {t: round(float(th[1 + k]), 5) for k, t in enumerate(watched)}, "b": round(float(th[1 + nw]), 5)}
    last = max(TEST_YEARS)
    model = {"version": "0.1.0", "fitted": dt.date.today().isoformat(), "record_through": tt["record_through"].isoformat(),
             "codebook_through": tt["through"].isoformat(), "horizon": HORIZON, "bands": list(BANDS), "levels": list(LEVELS),
             "choice": res["choice"], "lambda_w": res["lam"], "lookback": TS.LOOKBACK, "chance_weights": CHANCE_W,
             "families": {f: {"how": TS.how(f), "kind": V.FAMILIES[f][1], "direction": V.FAMILIES[f][2], "lag": V.FAMILIES[f][3]} for f in FAMS},
             "pool": {f: {"denominator": d, "minimum": mn} for f, (d, mn) in TS.POOL.items()},
             "watched": watched, "base": {t: round(float(v), 6) for t, v in b.items()}, "pooled_base": round(g, 6),
             "shrink": {"A": dict(zip(("gamma", "phi"), res["gpa"][last])), "B": dict(zip(("gamma", "phi"), res["gpb"][last]))},
             "B": {"theta": packB(thB), "boot": [packB(x) for x in bootB]},
             "A": {"theta": packA(thA), "boot": [packA(x) for x in bootA]},
             "gates": {"A": res["A"], "B": res["B"], "chosen": res["chosen"]},
             "brier_diff": [round(x, 6) for x in res["diff"]], "active": False}
    with open(WEIGHTS, "w") as f:
        json.dump(model, f, indent=1)
    print("wrote", WEIGHTS)
    return model


# ------------------------------------------------------------------ report
def _g(g):
    return [("Brier skill against each theatre's base rate is above zero", f"{g['bss']:+.4f}", g["bss"] > 0),
            ("Lower end of the AUC's 95% interval is above 0.5", f"AUC {g['auc']:.3f}, interval {g['auc_lo']:.3f} to {g['auc_hi']:.3f}", g["auc_lo"] > 0.5),
            ("Beats chances shifted in time", f"p = {g['shuffle_p']:.3f} (shifted AUC median {g['shuffle_median']:.3f})", g["shuffle_p"] < 0.05)]


def write_report(tt, res):
    S, ok, y = tt["S"], res["ok"], tt["S"]["y"]
    L = ["# Theatre chances from their countries: validation report (phase 5b)", "",
         f"Generated by `warwatch/validate_theatres.py` under the rules of `docs/THEATRE_ROUTES_PLAN.md`, written before this run. "
         f"Rows: one per theatre per day from {FIRST_DAY} to {tt['through']} (the codebook's end). Labels: the member rule "
         f"(`theatres.touches`). Test years {TEST_YEARS[0]} to {TEST_YEARS[-1]}, each scored by models fitted on the years before it "
         f"only, with a 30-day embargo, on the {len(tt['watched'])} theatres the codebook has watched since 2018. The theatre series "
         f"matched `theatresums` and `stats.score_series` on {tt['check'][0]:,} random cells (worst difference {tt['check'][1]:.1e}).", ""]
    d, lo, hi = res["diff"]
    word = {"A": "route A", "B": "route B", "blend": "an even blend of the two in log-odds"}[res["choice"]]
    L += [f"**The rule chooses {word}.** Brier score of route A minus route B: {d:+.5f}, 95% interval {lo:+.5f} to {hi:+.5f} "
          f"(theatre-years resampled 500 times). " + ("The interval holds zero, so neither route beats the other." if res["choice"] == "blend"
                                                      else "The interval leaves out zero."), ""]
    L += [f"Out-of-sample rows: {res['B']['rows']:,} theatre-days, {res['B']['positive']:,} positive, {res['B']['events']} events. "
          "Both routes are scored on the same rows.", ""]
    for key, title in (("B", "Route B: the theatre model on its members' summed signals"),
                       ("A", "Route A: members' escalation-week chances, calibrated per theatre"),
                       ("chosen", "The chosen chance")):
        g = res[key]
        L += [f"## {title}", "", "| Gate | Result | Pass |", "|---|---|---|"]
        L += [f"| {a} | {b} | {'yes' if c else 'NO'} |" for a, b, c in _g(g)]
        L += ["", f"Brier score {g['brier']:.5f}. **{'Passes' if g['pass'] else 'Fails'} its three gates.**", ""]
    L += [f"Route B's ridge strength, chosen by out-of-sample Brier: {res['lam']}. "
          + ", ".join(f"{k}: {v:.5f}" for k, v in res["sel"].items()) + ". This one choice used the test years.", "",
          "Route A has no out-of-sample country chances for 2018 (the country model's first test year is 2019), so its calibration "
          "is fitted on training days from 2019.", ""]
    L += ["## Beside today's model", "",
          "Today's theatre model (MODEL.md) reads other series, the theatre boxes, and files events by theatre. The same chances scored "
          "against those filing labels, for reference:", "", "| Chance | Brier skill | AUC (95% interval) |", "|---|---|---|"]
    for key, nm in (("B", "Route B"), ("A", "Route A"), ("chosen", "Chosen")):
        f = res["filing"][key]
        L.append(f"| {nm} | {f['bss']:+.4f} | {f['auc']:.3f} ({f['auc_lo']:.3f} to {f['auc_hi']:.3f}) |")
    L += ["", "Today's model on the same test years, from MODEL.md: Brier skill +0.0050, AUC 0.633 (0.564 to 0.696), shifted p 0.180.", ""]
    pu, yy, th = res["pub"]["chosen"][ok], y[ok], S["theatre"][ok]
    L += ["## Each theatre (chosen chance)", "", "| Theatre | Events | Brier skill | AUC |", "|---|---|---|---|"]
    for t in tt["watched"]:
        m = th == t
        ev = len(set(S["eid"][ok][m & (yy == 1)]))
        if yy[m].sum() == 0:
            L.append(f"| {t} | 0 | n/a | n/a |")
            continue
        L.append(f"| {t} | {ev} | {1 - V.brier(yy[m], pu[m]) / V.brier(yy[m], res['base'][ok][m]):+.3f} | {V.auc(yy[m], pu[m]):.3f} |")
    cuts = (0,) + BANDS + (1.01,)
    L += ["", "## Bands (chosen chance)", "", "| Level | Share of days | Rate that followed | Mean chance |", "|---|---|---|---|"]
    for i, nm in enumerate(LEVELS):
        m = (pu >= cuts[i]) & (pu < cuts[i + 1])
        L.append(f"| {nm} | {m.mean():.1%} | {(yy[m].mean() if m.any() else 0):.1%} | {(pu[m].mean() if m.any() else 0):.1%} |")
    if "model" in res:
        m = res["model"]
        L += ["", "## Fitted model", "", f"Fitted {m['fitted']}. Route B's family weights (log-odds per full reading of the theatre sum's "
              "evidence, z / 5 in the warning direction):", "", "| Family | How members add up | Weight |", "|---|---|---|"]
        for f, w in sorted(m["B"]["theta"]["w"].items(), key=lambda kv: -kv[1]):
            L.append(f"| {f} | {TS.how(f)} | {w:.3f} |")
        L += ["", "Route B's history terms (events in the year before, in three years, log days since): "
              + ", ".join(f"{x:+.2f}" for x in m["B"]["theta"]["hist"]) + ".",
              f"Route A's calibration: shared a {m['A']['theta']['a0']:+.3f}, b {m['A']['theta']['b']:.3f}.", ""]
    prov = [t for t in tt["names"] if t not in tt["watched"]]
    L += ["## The provisional theatres", "",
          f"{', '.join(prov)} opened on {tt['spec']['theatres'][prov[0]]['opened']} and have no labelled history, so they are neither "
          "fitted nor scored here. Their chances in the side-by-side run come from the shared terms of each route.", ""]
    with open(REPORT, "w") as f:
        f.write("\n".join(L).rstrip() + "\n")
    print("wrote", REPORT)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd not in ("report", "fit"):
        sys.exit(__doc__)
    run(write=(cmd == "fit"))
