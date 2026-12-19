#!/usr/bin/env python3
"""Phase 5a: the country model's evidence table, its rolling-origin test, its gate and its fit (docs/COUNTRY_MODEL_PLAN.md, written
before the first run; this file follows it and does not change it).

    python3 warwatch/validate_country.py report   # the test and the gate -> docs/COUNTRY_MODEL.md
    python3 warwatch/validate_country.py fit      # the same, then the fit on all rows -> data/country_weights.json, data/signal_tests.json

Like validate.py it needs numpy, pandas and scipy and reads only committed data: the country record (history/country), the
codebook (data/events.csv, data/event_scope.csv, data/events_through.txt), the theatre members (data/theatres.json) and the
countries table. The escalation weeks are rebuilt from the record by escalation.py, the same rule the file holds.

Three targets, each a country-Monday that is positive when its event starts 1 to 30 days later: hit (the country is in a codebook
event's `where`), acts (in its `acting`), both for the 48 countries theatres.json lists; and escalation weeks (escalation.py) for
every country, used to train only. Hit and escalation are fitted together, sharing family weights, history terms and country
offsets, each with its own intercept; acts alone.
"""
import csv
import datetime as dt
import json
import math
import os
import sys
import time

import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from scipy.stats import rankdata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countries as K  # noqa: E402
import countrysignals as CS  # noqa: E402
import escalation as E  # noqa: E402
import stats  # noqa: E402

ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, "data")
WEIGHTS = os.path.join(DATA, "country_weights.json")
TESTS = os.path.join(DATA, "signal_tests.json")
REPORT = os.path.join(ROOT, "docs", "COUNTRY_MODEL.md")

DAY0 = dt.date(2013, 1, 1)          # the record's first source (OONI, GDELT) starts after this
FIRST_ROW = dt.date(2014, 1, 6)     # the first Monday row
TEST_YEARS = range(2019, 2027)
HORIZON, POST, EMBARGO = 30, 30, 30
BANDS = (0.05, 0.10, 0.25)
LEVELS = ("Normal", "Watch", "Elevated", "Critical")
LAMBDAS = (0.3, 1, 3, 10, 30, 100)
LAM_CONT, LAM_CTRY, LAM_H = 10.0, 10.0, 1.0
BASE_PRIOR = 150                    # pseudo-weeks of the continent's rate mixed into a country's base rate
BOOT = 40
MIN_ROWS = 5000                     # training rows with a reading before a family enters the fit
TEST_CUTS = (1.0, 1.5, 2.0, 2.5, 3.0)
TEST_MIN_EVENTS = 20
KNOWN_LAG = 60                      # days before UCDP's deaths are known
CODEBOOK_FROM = dt.date(2018, 1, 1)  # the codebook's first month (docs/EVENTS.md): hit and acts are unknown before it, not zero
KEEP = 450                          # newest points a score may see, as in validate.py
CHECK_CELLS = 2000

# family: (sources, kind, warning direction, lag in days). kind: count (a read day with no row is 0), share, level.
FAMILIES = {
    "news_conflict": (("gdelt",), "count", "up", 1),
    "news_preforce": (("gdelt",), "count", "up", 1),
    "tr_conflict": (("gdelt_tr",), "count", "up", 1),
    "tr_preforce": (("gdelt_tr",), "count", "up", 1),
    "fires": (("firms_n20", "firms_n21"), "count", "up", 1),
    "air_mil": (("adsb",), "count", "up", 1),
    "air_badgps": (("gpsjam",), "share", "up", 1),
    "net_blocked": (("ooni",), "share", "up", 1),
    "airspace_warn": (("notam",), "count", "up", 1),
    "news_headlines": (("gnews",), "level", "up", 1),
    "sea_incidents": (("ukmto",), "count", "up", 1),
    "wiki_en": (("wiki",), "level", "up", 1),
    "wiki_local": (("wiki",), "level", "up", 1),
    "air_aircraft": (("gpsjam",), "count", "down", 1),
    "net_bgp": (("ioda",), "level", "down", 1),
    "net_ping": (("ioda",), "level", "down", 1),
    "web_traffic": (("radar",), "level", "down", 1),
    "net_flows": (("radar",), "level", "down", 1),
    "port_calls": (("portwatch",), "count", "down", 8),
    "lights": (("lights",), "level", "down", 1),
    "power_mean": (("entsoe",), "level", "down", 1),
}
SCALE = {"count": "count", "share": ("share", 1.0), "level": None}
FIRES = {"firms_n20": "fires_n20", "firms_n21": "fires_n21"}
FAMS = list(FAMILIES)
HIST = ["esc_1y", "esc_3y", "since", "deaths_1y"]


# ------------------------------------------------------------------ the record as arrays
def day_index(d):
    return (dt.date.fromisoformat(d) if isinstance(d, str) else d).toordinal() - DAY0.toordinal()


def load_record(rows, base=None, extra=()):
    """-> (end day, {family: array [country, day] with NaN where there is no point}, {iso2: [UCDP deaths by day]}).
    Counts read a read day with no row as 0; fires are the mean of the satellites read that day. extra: (metric, source, kind)
    for metrics outside the families that a caller also needs as arrays (the theatre sums' denominators)."""
    base = base or CS.root()
    live = CS._live_days(base)
    ix = {r["iso2"]: i for i, r in enumerate(rows)}
    raw, read = {}, {}
    need = {s for f in FAMILIES.values() for s in f[0]} | {"ucdp"} | {src for _, src, _ in extra}
    last = DAY0
    for src in sorted(need):
        fields = CS.FIELDS[src]
        got = {m: {} for m in fields}
        days = set()
        for y in CS.years(base, src):
            r, by = CS.read_year(base, src, y, live.get(src, set()))
            days |= r
            for d, per in by.items():
                for iso, vs in per.items():
                    if iso not in ix:
                        continue
                    for m, v in zip(fields, vs):
                        if v != "":
                            got[m][(ix[iso], d)] = float(v)
        raw[src], read[src] = got, days
        if days:
            last = max(last, dt.date.fromisoformat(max(days)))
    n, D = len(rows), day_index(last) + 1

    def grid(src, metric, kind):
        a = np.full((n, D), np.nan)
        if kind == "count":
            rd = [day_index(d) for d in read[src] if DAY0.isoformat() <= d <= last.isoformat()]
            a[:, rd] = 0.0
        for (i, d), v in raw[src][metric].items():
            j = day_index(d)
            if 0 <= j < D:
                a[i, j] = v
        return a

    out = {}
    for f, (srcs, kind, _, _) in FAMILIES.items():
        if f == "fires":
            sats = [grid(s, FIRES[s], "count") for s in srcs]
            stack = np.stack(sats)
            cnt = (~np.isnan(stack)).sum(0)
            out[f] = np.where(cnt > 0, np.nansum(stack, 0) / np.maximum(cnt, 1), np.nan)
        else:
            out[f] = grid(srcs[0], f, kind)
    for metric, src, kind in extra:
        out[metric] = grid(src, metric, kind)
    deaths = grid("ucdp", "deaths", "count")
    return last, out, deaths, read


# ------------------------------------------------------------------ the build's score, vectorised
def _floor(scale, med):
    if scale is None:
        return np.zeros_like(med)
    if scale == "count":
        return np.sqrt(np.maximum(med, 1.0) / 7)
    return np.full_like(med, float(scale[1]))


def _mz(recent, B, scale):
    """modified_z then the noise floor, as stats._score_daily: rows of B are baselines (NaN = no mean)."""
    med = np.nanmedian(B, axis=1)
    dev = np.abs(B - med[:, None])
    mad = np.nanmedian(dev, axis=1)
    mean_ad = np.nanmean(dev, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        raw = np.where(mad > 0, 0.6745 * (recent - med) / mad,
                       np.where(mean_ad > 0, (recent - med) / (1.2533 * mean_ad),
                                np.where(recent == med, 0.0, np.where(recent > med, 2 * stats.WINSOR, -2 * stats.WINSOR))))
        sd = np.where(mad > 0, mad / 0.6745, mean_ad * 1.2533)
        fl = _floor(scale, med)
        raw = np.where(fl > sd, (recent - med) / fl, raw)
    return np.clip(raw, -stats.WINSOR, stats.WINSOR)


def zscores(vals, ends, lag, scale):
    """The z stats.score_series(points, "daily", scale=scale) gives on each day in `ends` (day indices), from the points on or
    before end - lag. vals: one country's values by day, NaN where there is no point. -> array of z, NaN where it gives None."""
    P = 410
    v = np.concatenate([np.full(P, np.nan), vals])
    n = len(v)
    ar = np.arange(n)
    obs = ~np.isnan(v)
    lastobs = np.maximum.accumulate(np.where(obs, ar, -1))
    src = np.where(obs, ar, np.where((lastobs >= 0) & (ar - lastobs <= stats.FILL_MAX), lastobs, -1))
    F = np.where(src >= 0, v[np.maximum(src, 0)], 0.0)
    ok = (src >= 0).astype(float)
    cs, cc = np.concatenate([[0.0], np.cumsum(F)]), np.concatenate([[0.0], np.cumsum(ok)])
    S7 = np.full(n, np.nan)
    C7 = np.zeros(n)
    S7[6:], C7[6:] = cs[7:] - cs[:-7], cc[7:] - cc[:-7]
    with np.errstate(invalid="ignore", divide="ignore"):
        M5 = np.where(C7 >= 5, S7 / C7, np.nan)
        R4 = np.where(C7 >= 4, S7 / C7, np.nan)
    cobs = np.cumsum(obs)
    cut = np.asarray(ends) - lag + P
    z = np.full(len(ends), np.nan)
    inside = (cut >= P) & (cut < n)
    cut = np.clip(cut, 0, n - 1)
    e = np.where(inside, lastobs[cut], -1)
    npts = np.where(inside, cobs[cut], 0)
    has = e >= 0
    recent = np.where(has, R4[np.maximum(e, 0)], np.nan)

    def exact_first(s, k0):
        """The 7-day mean that ends at window position k0 (6 or 7), with the fill restarted at the window's first day s."""
        pos = s[:, None] + (k0 - 6) + np.arange(7)[None, :]
        good = src[pos] >= s[:, None]
        vals_ = np.where(good, v[np.maximum(src[pos], 0)], 0.0)
        c = good.sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(c >= 5, vals_.sum(1) / c, np.nan)

    def path(sel, n_win, guard, min_roll):
        if not sel.any():
            return np.zeros(len(ends), bool)
        ee = e[sel]
        s = ee - n_win + 1
        width = n_win - guard - 6
        idx = (s + 6)[:, None] + np.arange(width)[None, :]
        B = M5[idx]
        B[:, 0] = exact_first(s, 6)
        B[:, 1] = exact_first(s, 7)
        enough = (~np.isnan(B)).sum(1) >= min_roll
        rec = recent[sel]
        good = enough & ~np.isnan(rec)
        zz = np.full(len(ee), np.nan)
        if good.any():
            zz[good] = _mz(rec[good], B[good], scale)
        out = np.zeros(len(ends), bool)
        where_ = np.where(sel)[0]
        z[where_[good]] = zz[good]
        out[where_[good]] = True
        return out

    year = has & (npts >= stats.YEAR_MIN)
    done = path(year, stats.YEAR_DAYS + 7 + stats.GUARD_DAYS, stats.GUARD_DAYS, stats.YEAR_MIN)
    short = has & ~done & (npts >= stats.BASE_DAYS // 2 + 7)
    path(short, stats.BASE_DAYS + 7, 0, stats.BASE_DAYS // 2)
    return z


def points_of(vals, end, lag):
    """The points score_series would see on day index `end`: the newest KEEP on or before end - lag, labelled by date."""
    j = np.where(~np.isnan(vals[:max(0, end - lag + 1)]))[0][-KEEP:]
    return [((DAY0 + dt.timedelta(days=int(k))).isoformat(), float(vals[k])) for k in j]


def check(rec, ends, Z, rng, n=CHECK_CELLS):
    """Compares zscores with stats.score_series on n random cells; -> (cells compared, worst difference)."""
    worst, done = 0.0, 0
    fams = list(rec)
    for _ in range(n):
        f = fams[rng.integers(len(fams))]
        i = rng.integers(rec[f].shape[0])
        k = rng.integers(len(ends))
        pts = points_of(rec[f][i], ends[k], FAMILIES[f][3])
        r = stats.score_series(pts, "daily", scale=SCALE[FAMILIES[f][1]]) if pts else None
        mine = Z[f][i, k]
        if r is None or np.isnan(mine):
            if (r is None) != bool(np.isnan(mine)):
                return done, float("inf"), (f, i, k, r, mine)
        else:
            worst = max(worst, abs(r["z"] - mine))
        done += 1
    return done, worst, None


# ------------------------------------------------------------------ labels and history
def codebook():
    """-> ([(date, [where iso3], [acting iso3])], labels' end date)."""
    with open(os.path.join(DATA, "event_scope.csv"), newline="") as f:
        sc = list(csv.DictReader(f))
    out = [(dt.date.fromisoformat(r["date"]), [x for x in r["where"].split(";") if x], [x for x in r["acting"].split(";") if x]) for r in sc]
    with open(os.path.join(DATA, "events_through.txt")) as f:
        through = dt.date.fromisoformat(f.read().strip())
    return out, through


def members():
    """The countries of the theatres the codebook has watched since 2018: a provisional theatre's members have no codebook labels
    for the years before it opened, so they are not among them."""
    import theatres as T
    d = T.load()
    return sorted({c for t in T.watched(d) for c in T.members(t, d=d)})


def label(mondays, starts, through, since=None):
    """y (an event starts 1..30 days ahead), excl (0..30 days after a start), unk (window not inside the labels, which run from
    `since` to `through`), eid."""
    m = np.array([d.toordinal() for d in mondays])
    y = np.zeros(len(m), int)
    excl = np.zeros(len(m), bool)
    eid = np.full(len(m), -1)
    for k, d in sorted(enumerate(starts), key=lambda kv: kv[1]):
        ahead = d.toordinal() - m
        hit = (ahead >= 1) & (ahead <= HORIZON)
        eid[hit & (eid < 0)] = k
        y[hit] = 1
        excl[(ahead <= 0) & (ahead >= -POST)] = True
    unk = m > through.toordinal() - HORIZON
    if since is not None:
        unk |= m + 1 < since.toordinal()
    return y, excl, unk, eid


def history(mondays, esc_weeks, deaths_row):
    """The four conflict-history terms on each Monday, from UCDP known KNOWN_LAG days late."""
    out = np.zeros((len(mondays), 4))
    wk = np.array(sorted(w.toordinal() for w in esc_weeks))
    cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(deaths_row))])
    for r, d in enumerate(mondays):
        o = d.toordinal()
        known = wk[wk + 6 <= o - KNOWN_LAG] if len(wk) else wk
        out[r, 0] = min(((known >= o - 365)).sum(), 3) / 3
        out[r, 1] = min(((known >= o - 1095)).sum(), 5) / 5
        since = min(o - known.max(), 3650) if len(known) else 3650
        out[r, 2] = math.log1p(since) / math.log1p(3650)
        lo, hi = max(0, day_index(d) - 365), max(0, day_index(d) - KNOWN_LAG)
        n = cs[min(hi, len(cs) - 1)] - cs[min(lo, len(cs) - 1)]
        out[r, 3] = min(math.log1p(max(n, 0.0)) / math.log1p(10000), 1.0)
    return out


# ------------------------------------------------------------------ the table
def table(refresh=False, check_cells=CHECK_CELLS):
    """-> dict with the rows (country, Monday, task), evidence, history, labels and the checks' results."""
    rows = K.load()
    iso2 = [r["iso2"] for r in rows]
    iso3 = [r["iso3"] for r in rows]
    cont = [r["continent"] for r in rows]
    t0 = time.time()
    last, rec, deaths, read = load_record(rows)
    print(f"record read through {last} in {time.time() - t0:.0f}s", flush=True)
    esc_rows, esc_through = E.build(rows=rows)
    esc_through = dt.date.fromisoformat(esc_through)
    events, cb_through = codebook()
    end = max(esc_through, cb_through)
    mondays = [FIRST_ROW + dt.timedelta(weeks=w) for w in range((end - FIRST_ROW).days // 7 + 1)]
    ends = np.array([day_index(d) for d in mondays])
    t0 = time.time()
    Z = {f: np.vstack([zscores(rec[f][i], ends, FAMILIES[f][3], SCALE[FAMILIES[f][1]]) for i in range(len(rows))]) for f in FAMS}
    print(f"scored {len(FAMS)} families x {len(rows)} countries x {len(mondays)} Mondays in {time.time() - t0:.0f}s", flush=True)
    rng = np.random.default_rng(5)
    done, worst, bad = check(rec, ends, Z, rng, check_cells) if check_cells else (0, 0.0, None)
    if bad or worst > 1e-6:
        sys.exit(f"the vectorised score differs from stats.score_series: worst {worst}, cell {bad}")
    print(f"checked {done} cells against stats.score_series: worst difference {worst:.2e}", flush=True)
    by3 = {}
    for r in esc_rows:
        by3.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    mem = set(members())
    T = []
    for i, c3 in enumerate(iso3):
        H = history(mondays, by3.get(c3, []), deaths[i])
        ev = {}
        for f in FAMS:
            sgn = 1 if FAMILIES[f][2] == "up" else -1
            ev[f] = np.clip(Z[f][i] * sgn, 0, 5)      # NaN stays NaN: no reading
        tasks = [("esc", by3.get(c3, []), esc_through, None)]
        if c3 in mem:
            tasks += [("hit", [d for d, w, a in events if c3 in w], cb_through, CODEBOOK_FROM),
                      ("acts", [d for d, w, a in events if c3 in a], cb_through, CODEBOOK_FROM)]
        for task, starts, thr, since in tasks:
            y, excl, unk, eid = label(mondays, starts, thr, since)
            T.append({"country": i, "task": task, "y": y, "excl": excl, "unk": unk, "eid": eid, "H": H, "E": ev})
    return {"rows": rows, "iso3": iso3, "iso2": iso2, "cont": cont, "mondays": mondays, "T": T, "esc_rows": esc_rows,
            "esc_through": esc_through, "cb_through": cb_through, "record_through": last, "check": (done, worst), "events": events,
            "members": sorted(mem), "read": {s: (min(d), max(d), len(d)) for s, d in read.items() if d}}


def stack(tb, task_set):
    """Flat arrays over the blocks of the given tasks."""
    B = [b for b in tb["T"] if b["task"] in task_set]
    n = len(tb["mondays"])
    out = {
        "task": np.concatenate([[b["task"]] * n for b in B]),
        "country": np.concatenate([[b["country"]] * n for b in B]),
        "date": np.tile(np.array([d.toordinal() for d in tb["mondays"]]), len(B)),
        "year": np.tile(np.array([d.year for d in tb["mondays"]]), len(B)),
        "y": np.concatenate([b["y"] for b in B]),
        "lab": np.concatenate([~b["excl"] & ~b["unk"] for b in B]),
        "eid": np.concatenate([np.where(b["eid"] >= 0, b["eid"] + 100000 * k, -1) for k, b in enumerate(B)]),
        "H": np.vstack([b["H"] for b in B]),
        "E": np.vstack([np.column_stack([b["E"][f] for f in FAMS]) for b in B]),
    }
    out["cont"] = np.array([tb["cont"][c] for c in out["country"]])
    return out


# ------------------------------------------------------------------ signal tests
def signal_tests(S, mask, conts):
    """{family: {continent or "world": passed}} on the escalation rows in mask (training rows only)."""
    out = {}
    esc = mask & (S["task"] == "esc")
    for j, f in enumerate(FAMS):
        x = S["E"][:, j]
        res = {}
        for g in list(conts) + ["world"]:
            m = esc & ~np.isnan(x) & ((S["cont"] == g) if g != "world" else True)
            pos = m & (S["y"] == 1)
            n_ev = len(set(S["eid"][pos]))
            ok = False
            if n_ev >= TEST_MIN_EVENTS and (m & (S["y"] == 0)).any():
                best = None
                for c in TEST_CUTS:
                    sig = x >= c
                    hit = (sig & pos).sum() / pos.sum()
                    fa = (sig & m & (S["y"] == 0)).sum() / (m & (S["y"] == 0)).sum()
                    if hit > 0 and (best is None or fa / hit < best):
                        best = fa / hit
                ok = bool(best is not None and best < 1)
                res[g] = {"pass": ok, "nsr": None if best is None else round(float(best), 3), "events": int(n_ev)}
            else:
                res[g] = {"pass": None, "nsr": None, "events": int(n_ev)}      # too few: the world's test decides
        out[f] = res
    return out


def passed(tests, f, g):
    r = tests[f].get(g, {})
    if r.get("pass") is None:
        return bool(tests[f]["world"]["pass"])
    return bool(r["pass"])


def gated_evidence(S, tests):
    E_ = np.nan_to_num(S["E"].copy())
    for j, f in enumerate(FAMS):
        for g in np.unique(S["cont"]):
            if not passed(tests, f, g):
                E_[S["cont"] == g, j] = 0.0
    return E_ / 5.0


# ------------------------------------------------------------------ the model
def design(S, E5, fams_on, tasks, conts, n_ctry):
    """Sparse design: task intercepts, continent offsets, country offsets, history, families (only those switched on)."""
    n = len(S["y"])
    ti = np.array([tasks.index(t) for t in S["task"]])
    ci = np.array([conts.index(c) for c in S["cont"]])
    rows = np.arange(n)
    nt, nc = len(tasks), len(conts)
    Ind = sparse.csr_matrix((np.ones(3 * n), (np.r_[rows, rows, rows], np.r_[ti, nt + ci, nt + nc + S["country"]])),
                            shape=(n, nt + nc + n_ctry))
    dense = np.hstack([S["H"], E5[:, fams_on]])
    X = sparse.hstack([Ind, sparse.csr_matrix(dense)]).tocsr()
    pen = np.r_[np.zeros(nt), np.full(nc, LAM_CONT), np.full(n_ctry, LAM_CTRY), np.full(len(HIST), LAM_H), np.zeros(len(fams_on))]
    lower = nt + nc + n_ctry + len(HIST)
    return X, pen, lower


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit(X, y, pen, lower, lam_w, w=None, theta0=None):
    k = X.shape[1]
    pen = pen.copy()
    pen[lower:] = lam_w
    wt = np.ones(len(y)) if w is None else w

    def f(th):
        z = X @ th
        p = sigmoid(z)
        return np.sum(wt * (np.logaddexp(0, z) - y * z)) + 0.5 * np.sum(pen * th * th), X.T @ (wt * (p - y)) + pen * th
    if theta0 is None:
        theta0 = np.zeros(k)
    bounds = [(None, None)] * lower + [(0, None)] * (k - lower)
    return minimize(f, theta0, jac=True, method="L-BFGS-B", bounds=bounds, options={"maxiter": 500}).x


def base_rates(S, mask, n_ctry):
    """Per (task, country): the country's rate on rows in mask, mixed with its continent's rate in that task at BASE_PRIOR weeks."""
    out = {}
    for t in np.unique(S["task"]):
        m = mask & (S["task"] == t)
        crate = {g: S["y"][m & (S["cont"] == g)].mean() for g in np.unique(S["cont"][m])}
        world = S["y"][m].mean() if m.any() else 0.0
        for c in np.unique(S["country"][S["task"] == t]):
            r = m & (S["country"] == c)
            g = S["cont"][S["country"] == c][0]
            prior = crate.get(g, world)
            out[(t, int(c))] = (S["y"][r].sum() + BASE_PRIOR * prior) / (r.sum() + BASE_PRIOR)
    return out


def shrink(p, b, g, ph):
    return np.maximum(sigmoid(logit(b) + g * (logit(p) - logit(b))), ph * b)


def brier(y, p):
    return float(np.mean((p - y) ** 2))


def auc(y, s):
    pos = y == 1
    n1, n0 = pos.sum(), (~pos).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return (r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def fit_shrink(raw, base, y, ok):
    best = None
    for g in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for ph in (0.0, 0.25, 0.5, 0.75):
            b = brier(y[ok], shrink(raw[ok], base[ok], g, ph))
            if best is None or b < best[0]:
                best = (b, g, ph)
    return best[1], best[2]


def take(S, m):
    return {k: v[m] for k, v in S.items()}


class Fold:
    """Signal tests on the training rows of one cut (escalation rows of every task's table), then the design over the rows of
    `tasks` only: self.sub marks them in S, and self.X has one row per marked row, in order."""

    def __init__(self, S, tr, conts, n_ctry, tasks):
        self.tests = signal_tests(S, tr, conts)
        self.sub = np.isin(S["task"], tasks)
        E5 = gated_evidence(S, self.tests)
        have = (~np.isnan(S["E"]) & tr[:, None] & (S["task"] == "esc")[:, None]).sum(0)
        self.fams_on = [j for j in range(len(FAMS)) if have[j] >= MIN_ROWS]
        self.X, self.pen, self.lower = design(take(S, self.sub), E5[self.sub], self.fams_on, tasks, conts, n_ctry)

    def rows(self, m):
        """A mask over S -> the same rows as a mask over self.X."""
        return m[self.sub]


def rolling(S, conts, n_ctry, tasks, lam):
    """Out-of-sample raw chances and base rates for each test year, for the rows of `tasks`."""
    raw = np.full(len(S["y"]), np.nan)
    base = np.full(len(S["y"]), np.nan)
    for Y in TEST_YEARS:
        cut = dt.date(Y, 1, 1).toordinal() - EMBARGO
        tr = S["lab"] & (S["date"] < cut)
        te = S["lab"] & (S["year"] == Y)
        fo = Fold(S, tr, conts, n_ctry, tasks)
        th = fit(fo.X[fo.rows(tr)], S["y"][tr & fo.sub], fo.pen, fo.lower, lam)
        raw[te & fo.sub] = sigmoid(fo.X[fo.rows(te)] @ th)
        b = base_rates(S, tr, n_ctry)
        m = te & fo.sub
        base[m] = [b.get((t, int(c)), np.nan) for t, c in zip(S["task"][m], S["country"][m])]
    return raw, base


def published(S, raw, base, task):
    """Each OOS row's published chance, (gamma, phi) fitted per task on earlier test years only (0.6, 0.5 for the first two)."""
    pub = np.full(len(raw), np.nan)
    gp = {}
    for Y in TEST_YEARS:
        te = S["lab"] & (S["year"] == Y) & (S["task"] == task) & ~np.isnan(raw)
        prev = S["lab"] & (S["task"] == task) & (S["year"] < Y) & (S["year"] >= TEST_YEARS[0]) & ~np.isnan(raw)
        g, ph = fit_shrink(raw, base, S["y"], prev) if Y >= TEST_YEARS[0] + 2 and prev.any() else (0.6, 0.5)
        gp[Y] = (g, ph)
        pub[te] = shrink(raw[te], base[te], g, ph)
    return pub, gp


def boot_auc(y, p, cl, n=500, seed=1):
    rng = np.random.default_rng(seed)
    uc = np.unique(cl)
    idx = {c: np.where(cl == c)[0] for c in uc}
    out = []
    for _ in range(n):
        ii = np.concatenate([idx[c] for c in rng.choice(uc, len(uc))])
        a = auc(y[ii], p[ii])
        if not np.isnan(a):
            out.append(a)
    return np.percentile(out, [2.5, 97.5])


def shifted(S, y, p, ok, n=300, seed=2):
    rng = np.random.default_rng(seed)
    rows = {c: np.where(ok & (S["country"] == c))[0] for c in np.unique(S["country"][ok])}
    a = []
    for _ in range(n):
        q = p.copy()
        for c, r in rows.items():
            if len(r) > 16:
                q[r] = np.roll(p[r], rng.integers(8, len(r) - 8))
        a.append(auc(y[ok], q[ok]))
    return np.array(a)


def gates(S, pub, base, ok):
    y = S["y"]
    bss = 1 - brier(y[ok], pub[ok]) / brier(y[ok], base[ok])
    a = auc(y[ok], pub[ok])
    cl = np.char.add(S["country"][ok].astype(str), S["year"][ok].astype(str))
    lo, hi = boot_auc(y[ok], pub[ok], cl)
    sa = shifted(S, y, pub, ok)
    p_auc = float((sa >= a).mean())
    return {"bss": round(float(bss), 4), "auc": round(float(a), 3), "auc_lo": round(float(lo), 3), "auc_hi": round(float(hi), 3),
            "shuffle_p": round(p_auc, 3), "shuffle_median": round(float(np.median(sa)), 3), "rows": int(ok.sum()), "positive": int(y[ok].sum()),
            "events": int(len(set(S["eid"][ok & (y == 1)]))), "pass": bool(bss > 0 and lo > 0.5 and p_auc < 0.05)}


# ------------------------------------------------------------------ run
def run(write, check_cells=CHECK_CELLS):
    tb = table(check_cells=check_cells)
    conts = sorted(set(tb["cont"]))
    n_ctry = len(tb["iso3"])
    S = stack(tb, ("esc", "hit", "acts"))
    joint, alone = ["hit", "esc"], ["acts"]
    sel = {}
    for lam in LAMBDAS:
        raw, base = rolling(S, conts, n_ctry, joint, lam)
        pub, gp = published(S, raw, base, "hit")
        ok = S["lab"] & (S["task"] == "hit") & ~np.isnan(pub)
        sel[lam] = (brier(S["y"][ok], pub[ok]), raw, base)
        print(f"lambda {lam}: OOS Brier on hit {sel[lam][0]:.5f}", flush=True)
    lam = min(sel, key=lambda k: sel[k][0])
    _, raw, base = sel[lam]
    res = {"lam": lam, "sel": {k: v[0] for k, v in sel.items()}}
    for task in ("hit", "esc"):
        pub, gp = published(S, raw, base, task)
        ok = S["lab"] & (S["task"] == task) & ~np.isnan(pub)
        res[task] = {"gates": gates(S, pub, base, ok), "gp": gp, "pub": pub, "ok": ok}
        print(task, json.dumps(res[task]["gates"]), flush=True)
    raw_a, base_a = rolling(S, conts, n_ctry, alone, lam)
    pub, gp = published(S, raw_a, base_a, "acts")
    ok = S["lab"] & (S["task"] == "acts") & ~np.isnan(pub)
    res["acts"] = {"gates": gates(S, pub, base_a, ok), "gp": gp, "pub": pub, "ok": ok}
    print("acts", json.dumps(res["acts"]["gates"]), flush=True)
    res["pass"] = bool(res["hit"]["gates"]["pass"] and res["esc"]["gates"]["pass"])
    res["base"] = base
    if write:
        res["model"] = final(tb, S, conts, n_ctry, res)
    write_report(tb, S, conts, res)
    return res


def final(tb, S, conts, n_ctry, res):
    lab = S["lab"]
    out = {}
    tests = None
    for name, tasks in (("joint", ["hit", "esc"]), ("acts", ["acts"])):
        fo = Fold(S, lab, conts, n_ctry, tasks)
        tests = tests or fo.tests
        m = lab & fo.sub
        Xm, ym = fo.X[fo.rows(lab)], S["y"][m]
        th = fit(Xm, ym, fo.pen, fo.lower, res["lam"])
        cl = np.char.add(S["country"][m].astype(str), S["year"][m].astype(str))
        uc = np.unique(cl)
        rng = np.random.default_rng(3)
        boots = []
        t0 = time.time()
        for _ in range(BOOT):
            cnt = dict(zip(*np.unique(rng.choice(uc, len(uc)), return_counts=True)))
            w = np.array([cnt.get(c, 0) for c in cl], float)
            boots.append(fit(Xm, ym, fo.pen, fo.lower, res["lam"], w=w, theta0=th))
        print(f"{name}: {BOOT} bootstrap refits in {time.time() - t0:.0f}s", flush=True)
        out[name] = (tasks, fo.fams_on, th, boots)
    b = base_rates(S, lab, n_ctry)
    def pack(tasks, fams_on, th):
        k = len(tasks)
        nc = len(conts)
        return {"task": {t: round(float(th[i]), 5) for i, t in enumerate(tasks)},
                "continent": {g: round(float(th[k + j]), 5) for j, g in enumerate(conts)},
                "country": {tb["iso3"][c]: round(float(th[k + nc + c]), 5) for c in range(n_ctry) if abs(th[k + nc + c]) > 1e-9},
                "hist": [round(float(x), 5) for x in th[k + nc + n_ctry:k + nc + n_ctry + len(HIST)]],
                "w": {FAMS[j]: round(float(th[k + nc + n_ctry + len(HIST) + i]), 5) for i, j in enumerate(fams_on)}}
    gp = {t: res[t]["gp"][max(res[t]["gp"])] for t in ("hit", "esc", "acts")}
    model = {"version": "0.1.1", "fitted": dt.date.today().isoformat(), "record_through": tb["record_through"].isoformat(),
             "codebook_through": tb["cb_through"].isoformat(), "ucdp_through": tb["esc_through"].isoformat(), "horizon": HORIZON,
             "lambda_w": res["lam"], "bands": list(BANDS), "levels": list(LEVELS), "known_lag": KNOWN_LAG,
             "families": {f: {"sources": list(FAMILIES[f][0]), "kind": FAMILIES[f][1], "direction": FAMILIES[f][2], "lag": FAMILIES[f][3]} for f in FAMS},
             "shrink": {t: {"gamma": g, "phi": ph} for t, (g, ph) in gp.items()},
             "base": {t: {tb["iso3"][c]: round(float(v), 5) for (tt, c), v in b.items() if tt == t} for t in ("hit", "esc", "acts")},
             "members": tb["members"], "continent_of": dict(zip(tb["iso3"], tb["cont"])),
             "joint": {"theta": pack(*out["joint"][:3]), "boot": [pack(out["joint"][0], out["joint"][1], bt) for bt in out["joint"][3]]},
             "acts": {"theta": pack(*out["acts"][:3]), "boot": [pack(out["acts"][0], out["acts"][1], bt) for bt in out["acts"][3]]},
             "gates": {t: {k: v for k, v in res[t]["gates"].items()} for t in ("hit", "esc", "acts")}, "pass": res["pass"], "active": False}
    with open(WEIGHTS, "w") as f:
        json.dump(model, f, indent=1)
    with open(TESTS, "w") as f:
        json.dump({"fitted": model["fitted"], "rule": "false alarms / hits below 1 at the best of 1, 1.5, 2, 2.5, 3, on escalation weeks; "
                   f"a continent with fewer than {TEST_MIN_EVENTS} weeks with a reading takes the world's result", "tests": tests}, f, indent=1)
    print("wrote", WEIGHTS, "and", TESTS)
    return model


FIRST_RUN = [
    "## The first run, 18 December 2026", "",
    "The first run read the hit and acts labels as zero from 2014 to 2017, before the codebook began in January 2018. Those rows are "
    "unknown, not zero (the plan reads codebook labels as unknown wherever the codebook did not watch), so every run since leaves them out. The test years, "
    "2019 to 2026, were labelled correctly in both runs; the training rows of every fold were not. The first run's numbers (model 0.1.0), kept as the plan asks:", "",
    "| Part | Brier skill | AUC (95% interval) | Shifted p | Pass |", "|---|---|---|---|---|",
    "| Hit, 48 countries | +0.0035 | 0.716 (0.677 to 0.752) | 0.023 | yes |",
    "| Escalation weeks, every country | +0.0268 | 0.950 (0.941 to 0.958) | 0.020 | yes |",
    "| Acts (not gated) | -0.0017 | 0.796 (0.753 to 0.837) | 0.240 | no |", ""]


def write_report(tb, S, conts, res):
    def gl(g):
        return (f"| Brier skill against each country's base rate is above zero | {g['bss']:+.4f} | {'yes' if g['bss'] > 0 else 'NO'} |\n"
                f"| Lower end of the AUC's 95% interval is above 0.5 | AUC {g['auc']:.3f}, interval {g['auc_lo']:.3f} to {g['auc_hi']:.3f} | {'yes' if g['auc_lo'] > 0.5 else 'NO'} |\n"
                f"| Beats chances shifted in time | p = {g['shuffle_p']:.3f} (shifted AUC median {g['shuffle_median']:.3f}) | {'yes' if g['shuffle_p'] < 0.05 else 'NO'} |")
    h, e, a = res["hit"]["gates"], res["esc"]["gates"], res["acts"]["gates"]
    L = ["# Country model: validation report (phase 5a)", "",
         "Generated by `warwatch/validate_country.py` under the rules of `docs/COUNTRY_MODEL_PLAN.md`, written before this run. "
         f"Rows: one per country per Monday from {FIRST_ROW} to {max(tb['esc_through'], tb['cb_through'])}. Test years {TEST_YEARS[0]} to {TEST_YEARS[-1]}, "
         "each scored by a model fitted on the years before it only, with a 30-day embargo. "
         f"The vectorised score matched `stats.score_series` on {tb['check'][0]:,} random cells (worst difference {tb['check'][1]:.1e}).", "",
         f"**Gate: {'PASS' if res['pass'] else 'FAIL'}.** " + ("Both parts pass: phase 5b may build theatre chances from these country chances." if res["pass"] else
          "Country chances stay in shadow: the forward record keeps running, the page does not change, and phase 5b's route A waits."), "",
         f"## Part 1: hit, on the {len(tb['members'])} countries the codebook watched", "",
         f"Codebook through {tb['cb_through']}. {h['rows']:,} out-of-sample rows, {h['positive']:,} positive, {h['events']} pairs of an event and a country it hit.", "",
         "| Gate | Result | Pass |", "|---|---|---|", gl(h), "",
         "## Part 2: escalation weeks, on every country", "",
         f"UCDP read through {tb['esc_through']}. {e['rows']:,} out-of-sample rows, {e['positive']:,} positive, {e['events']} escalation weeks.", "",
         "| Gate | Result | Pass |", "|---|---|---|", gl(e), "",
         "## Acts (reported, not part of the gate)", "",
         f"{a['rows']:,} out-of-sample rows, {a['positive']:,} positive, {a['events']} pairs of an event and a country that used force in it.", "",
         "| Gate | Result | Pass |", "|---|---|---|", gl(a), "",
         f"Ridge strength on the family weights, chosen by out-of-sample Brier on hit: {res['lam']}. "
         + ", ".join(f"{k}: {v:.5f}" for k, v in res["sel"].items()) + ". This one choice used the test years, so read the gates as a little optimistic.", ""]
    L += FIRST_RUN
    # bands and reliability for hit
    pub, ok = res["hit"]["pub"], res["hit"]["ok"]
    pu, yy = pub[ok], S["y"][ok]
    cuts = (0,) + BANDS + (1.01,)
    L += ["## Hit: bands and reliability", "", "| Level | Share of rows | Rate that followed | Mean chance |", "|---|---|---|---|"]
    for i, nm in enumerate(LEVELS):
        m = (pu >= cuts[i]) & (pu < cuts[i + 1])
        L.append(f"| {nm} | {m.mean():.1%} | {yy[m].mean():.1%} | {pu[m].mean():.1%} |" if m.any() else f"| {nm} | 0% | n/a | n/a |")
    L += ["", "## By continent (escalation weeks)", "", "| Continent | Rows | Positive | Brier skill | AUC |", "|---|---|---|---|---|"]
    pe, oe = res["esc"]["pub"], res["esc"]["ok"]
    for g in conts:
        m = oe & (S["cont"] == g)
        if not m.any() or S["y"][m].sum() == 0:
            L.append(f"| {g} | {int(m.sum()):,} | 0 | n/a | n/a |")
            continue
        bs = 1 - brier(S["y"][m], pe[m]) / brier(S["y"][m], res["base"][m])
        L.append(f"| {g} | {int(m.sum()):,} | {int(S['y'][m].sum()):,} | {bs:+.3f} | {auc(S['y'][m], pe[m]):.3f} |")
    if "model" in res:
        m = res["model"]
        w = m["joint"]["theta"]["w"]
        L += ["", "## Fitted model", "", f"Fitted {m['fitted']}. Family weights shared by hit and escalation weeks (log-odds per full reading, evidence = z / 5 in the warning direction):", "",
              "| Family | Weight |", "|---|---|"] + [f"| {k} | {v:.3f} |" for k, v in sorted(w.items(), key=lambda kv: -kv[1])]
        hh = m["joint"]["theta"]["hist"]
        L += ["", "History terms (UCDP, known 60 days late): " + ", ".join(f"{n} {v:+.2f}" for n, v in zip(HIST, hh)) + "."]
        with open(TESTS) as f:
            st = json.load(f)["tests"]
        L += ["", "## Signal tests (final fit)", "", "Passed where false alarms divided by hits is below 1 on escalation weeks; `world` decides where a continent has too few.", "",
              "| Family | " + " | ".join(conts) + " | world |", "|---|" + "---|" * (len(conts) + 1)]
        for f_ in FAMS:
            L.append(f"| {f_} | " + " | ".join({True: "yes", False: "no", None: "few"}[st[f_][g]["pass"]] for g in conts + ["world"]) + " |")
    recent = [r for r in tb["esc_rows"] if r["week"] >= (tb["esc_through"] - dt.timedelta(days=365)).isoformat()]
    named = {r["iso3"]: r["name"] for r in tb["rows"]}
    cb = {c for d, w, a in tb["events"] if d >= tb["esc_through"] - dt.timedelta(days=365) for c in w}
    L += ["", "## Escalation weeks of the last 12 months", "",
          "Candidates for the weekly review the spec proposes. Adding one to `events.csv` stays a step by hand under the codebook.", "",
          "| Country | Escalation weeks | Deaths in them | In a codebook event this year |", "|---|---|---|---|"]
    agg = {}
    for r in recent:
        a_ = agg.setdefault(r["iso3"], [0, 0])
        a_[0] += 1
        a_[1] += r["deaths"]
    for c, (nw, nd) in sorted(agg.items(), key=lambda kv: -kv[1][1]):
        L.append(f"| {named.get(c, c)} | {nw} | {nd:,} | {'yes' if c in cb else 'no'} |")
    with open(REPORT, "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote", REPORT)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd not in ("report", "fit"):
        sys.exit(__doc__)
    run(write=cmd == "fit")
