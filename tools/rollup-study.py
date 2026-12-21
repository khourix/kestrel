#!/usr/bin/env python3
"""Country levels that work, and theatres built from them: the study of docs/ROLLUP_PLAN.md (written on 21 December 2026
before any of its numbers were computed), on committed data only, and its report docs/ROLLUP.md.

    python3 tools/rollup-study.py [--out docs/ROLLUP.md] [--workers 4] [--cache scores.json]

Every country is scored on every Monday, Tuesday and Wednesday from 1 April 2024 to 30 November 2026, and on the same days a
year earlier for the shifted control, as the build would have scored it on that day (countryreading.rows with asof, the live
calibration, equal weights). Each country-day keeps its reading, its lines, each live domain's z, and the same reading with
the fires row left out. Country variants C0 to C5 and theatre roll-ups R1 to R4 are then built from those scores, chosen on
the fit days and read once on the test days, as the plan says.

It may use numpy and scipy; the build never runs it.
"""
import argparse
import bisect
import csv
import datetime as dt
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
from scipy.stats import rankdata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))

import countries as K  # noqa: E402
import countryreading as CR  # noqa: E402
import countrysignals as CS  # noqa: E402
import theatres as TH  # noqa: E402

FROM, TO = dt.date(2024, 4, 1), dt.date(2026, 11, 30)
FIT_TO, TEST_FROM = dt.date(2025, 3, 31), dt.date(2025, 4, 1)
BEFORE, AFTER, DEATHS_28 = 28, 56, 25
POS_FROM, POS_TO = 1, 30
SHIFT = 365
BOOT, SEED = 1000, 20261221
RANK = {"Normal": 0, "Watch": 1, "Elevated": 2, "Critical": 3}
LEVELS = ["Normal", "Watch", "Elevated", "Critical"]
ESC = os.path.join(ROOT, "warwatch", "data", "escalation_weeks.csv")
WEIGHTS = os.path.join(ROOT, "warwatch", "data", "country_weights.json")
OUT = os.path.join(ROOT, "docs", "ROLLUP.md")
VARIANTS = ["C0", "C1", "C2", "C3", "C4", "C5"]
ROLLUPS = ["R1", "R2", "R3", "R4"]
SAYS = {"C0": "today's rule", "C1": "breadth (two groups at z 1 or more)", "C2": "persistence (three-day mean)",
        "C3": "no fires", "C4": "breadth, no fires", "C5": "breadth, persistence, no fires",
        "R1": "highest core member", "R2": "highest member, parties and neighbours at half",
        "R3": "population-weighted mean of core", "R4": "any of several core members"}

_REC = _TESTS = None


def wednesdays(a, b):
    d = a + dt.timedelta(days=(2 - a.weekday()) % 7)
    while d <= b:
        yield d
        d += dt.timedelta(days=7)


def days_needed():
    """Each Wednesday and the two days before it, and the same three days a year earlier."""
    out = set()
    for w in wednesdays(FROM, TO):
        for back in (0, SHIFT):
            for k in range(3):
                out.add(w - dt.timedelta(days=back + k))
    return sorted(out)


def _init():
    global _REC, _TESTS
    first = min(days_needed()) - dt.timedelta(days=CR.KEEP + 30)
    _REC = CS.load(now=dt.datetime.combine(TO, dt.time(), dt.timezone.utc), days=(TO - first).days)
    _TESTS = CR.load_tests()


def _one(rs, iso3):
    rd = CR.from_rows(rs, iso3, shown=False)
    if rd["score"] is None:
        return None
    ln = rd["lines"] or {}
    return [rd["score"], ln.get("watch"), ln.get("elevated"), ln.get("critical"), {d["id"]: d["z"] for d in rd["domains"]}]


def score_country(row):
    """-> (iso3, {day: [with fires, without fires]}), each [score, watch, elevated, critical, {domain: z}] or None."""
    out = {}
    for d in days_needed():
        rs, _ = CR.rows(_REC, row["iso3"], row["continent"], _TESTS, row["iso2"], asof=d.isoformat())
        nf = [r for r in rs if not r["id"].startswith("fires.")]
        out[d.isoformat()] = [_one(rs, row["iso3"]), _one(nf, row["iso3"]) if len(nf) < len(rs) else _one(rs, row["iso3"])]
    return row["iso3"], out


# ---------- country variants ----------

def level_of(score, w, e, c):
    if score is None:
        return None
    return "Critical" if score >= c else "Elevated" if score >= e else "Watch" if score >= w else "Normal"


def broad(doms):
    return sum(1 for z in doms.values() if z is not None and z >= 1.0) >= 2


def variant(scores, iso, wed, v):
    """-> (reading, level) of one country on one Wednesday under variant v, or (None, None)."""
    fires_out = v in ("C3", "C4", "C5")
    k = 1 if fires_out else 0
    days = [(dt.date.fromisoformat(wed) - dt.timedelta(days=i)).isoformat() for i in range(3)]
    cur = scores.get(iso, {}).get(wed, [None, None])[k]
    if cur is None:
        return None, None
    s, w, e, c, doms = cur
    if v == "C5":
        xs = [scores[iso].get(d, [None, None])[k] for d in days]
        xs = [x[0] for x in xs if x is not None]
        s = sum(xs) / len(xs)
    if v == "C2":
        xs = [scores[iso].get(d, [None, None])[0] for d in days]
        xs = [x[0] for x in xs if x is not None]
        s = sum(xs) / len(xs)
    if v in ("C1", "C4", "C5") and s >= w and not broad(doms):
        s = min(s, w - 0.1)
    return s, level_of(s, w, e, c)


# ---------- labels ----------

def esc_weeks():
    esc = {}
    with open(ESC, newline="") as f:
        for r in csv.DictReader(f):
            esc.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    for v in esc.values():
        v.sort()
    return esc


def starts(dates, a, b):
    i = bisect.bisect_left(dates, a)
    return i < len(dates) and dates[i] <= b


def country_labels(rows, through, deaths, esc):
    out = {}
    for r in rows:
        weeks, dd = esc.get(r["iso3"], []), deaths.get(r["iso2"], {})
        for d in wednesdays(FROM, TO):
            if d > through:
                continue
            dead = sum(dd.get((d - dt.timedelta(days=k)).isoformat(), 0.0) for k in range(BEFORE))
            calm = not starts(weeks, d - dt.timedelta(days=BEFORE), d + dt.timedelta(days=AFTER)) and dead < DEATHS_28
            pos = starts(weeks, d + dt.timedelta(days=POS_FROM), d + dt.timedelta(days=POS_TO))
            if pos or calm:
                out[(r["iso3"], d.isoformat())] = "pos" if pos else "calm"
    return out


def theatre_labels(th, clab, through, esc):
    """A theatre-day is positive when a core member's escalation week starts 1 to 30 days after it or a labelling event falls
    1 to 30 days after it; calm when every core member is calm and no labelling event falls 28 days before to 56 after."""
    ev = TH.scope()
    out = {}
    for t, m in th["theatres"].items():
        dates = sorted(dt.date.fromisoformat(e["date"]) for e in ev if TH.touches(e, t, th))
        for d in wednesdays(FROM, TO):
            if d > through:
                continue
            w = d.isoformat()
            pos = (any(starts(esc.get(c, []), d + dt.timedelta(days=POS_FROM), d + dt.timedelta(days=POS_TO)) for c in m["core"])
                   or starts(dates, d + dt.timedelta(days=POS_FROM), d + dt.timedelta(days=POS_TO)))
            calm = (all(clab.get((c, w)) == "calm" for c in m["core"])
                    and not starts(dates, d - dt.timedelta(days=BEFORE), d + dt.timedelta(days=AFTER)))
            if pos or calm:
                out[(t, w)] = "pos" if pos else "calm"
    return out


# ---------- tests ----------

def auc(pos, neg):
    if not len(pos) or not len(neg):
        return None
    rk = rankdata(np.concatenate([pos, neg]))
    return float((rk[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def auc_ci(groups):
    """groups: {place: (positive readings, calm readings)} -> (auc, lo, hi, n pos, n calm), resampling places."""
    keys = sorted(groups)
    P = np.concatenate([groups[k][0] for k in keys]) if keys else np.array([])
    N = np.concatenate([groups[k][1] for k in keys]) if keys else np.array([])
    a = auc(P, N)
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(BOOT):
        pick = rng.choice(len(keys), len(keys), replace=True)
        b = auc(np.concatenate([groups[keys[i]][0] for i in pick]), np.concatenate([groups[keys[i]][1] for i in pick]))
        if b is not None:
            boots.append(b)
    lo, hi = (float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))) if boots else (None, None)
    return a, lo, hi, len(P), len(N)


def evaluate(lab, val, days):
    """lab: {(place, wed): pos|calm}; val(place, wed) -> (reading, level). -> dict of the plan's four tests on these days."""
    own, shifted = {}, {}
    calm_n = calm_w = calm_c = pos_n = pos_w = 0
    for (p, w), v in lab.items():
        if w not in days:
            continue
        s, lv = val(p, w)
        if s is None:
            continue
        g = own.setdefault(p, ([], []))
        (g[0] if v == "pos" else g[1]).append(s)
        if v == "calm":
            calm_n += 1
            calm_w += RANK[lv] >= 1
            calm_c += lv == "Critical"
        else:
            pos_n += 1
            pos_w += RANK[lv] >= 1
        s2, _ = val(p, (dt.date.fromisoformat(w) - dt.timedelta(days=SHIFT)).isoformat())
        if s2 is not None:
            g2 = shifted.setdefault(p, ([], []))
            (g2[0] if v == "pos" else g2[1]).append(s2)
    arr = lambda g: {k: (np.array(a, float), np.array(b, float)) for k, (a, b) in g.items()}
    a = auc_ci(arr(own))
    sh = auc_ci(arr(shifted))
    share_w = calm_w / calm_n if calm_n else None
    share_c = calm_c / calm_n if calm_n else None
    return {"auc": a, "shift": sh, "calm_watch": share_w, "calm_crit": share_c, "calm_n": calm_n,
            "hit": pos_w / pos_n if pos_n else None, "pos_n": pos_n,
            "gate": share_w is not None and 0.05 <= share_w <= 0.15 and share_c is not None and share_c <= 0.03}


def skill(r):
    a, lo = r["auc"][0], r["auc"][1]
    return a is not None and lo is not None and r["shift"][0] is not None and a >= 0.60 and lo > r["shift"][0]


# ---------- roll-ups ----------

def rollup_values(th, cval, pop, fit_days, tlab):
    """-> {rollup: val(theatre, wed)}; R3 and R4 get lines from the fit period's calm theatre-days (90%, 95%, 99%)."""
    def members(t):
        m = th["theatres"][t]
        return m["core"], m["party"] + m["spillover"]

    def r1(t, w):
        core, _ = members(t)
        best = None
        for c in core:
            s, lv = cval(c, w)
            if s is not None and (best is None or s > best[0]):
                best = (s, lv)
        return best or (None, None)

    def r2(t, w):
        best = r1(t, w)
        _, rest = members(t)
        for c in rest:
            s, lv = cval(c, w)
            if s is None:
                continue
            s2, lv2 = s / 2, LEVELS[max(0, RANK[lv] - 1)]
            if best[0] is None or s2 > best[0]:
                best = (s2, lv2 if best[1] is None or RANK[lv2] >= RANK[best[1]] else best[1])
            elif best[1] is not None and RANK[lv2] > RANK[best[1]]:
                best = (best[0], lv2)
        return best

    def r3raw(t, w):
        core, _ = members(t)
        xs = [(cval(c, w)[0], pop.get(c, 0)) for c in core]
        xs = [(s, p) for s, p in xs if s is not None and p > 0]
        if not xs:
            return None
        return sum(s * p for s, p in xs) / sum(p for _, p in xs)

    def r4raw(t, w):
        core, _ = members(t)
        xs = [cval(c, w)[0] for c in core]
        xs = [s for s in xs if s is not None]
        if not xs:
            return None
        prod = 1.0
        for s in xs:
            prod *= 1 - min(max(s, 0), 100) / 100
        return 100 * (1 - prod)

    def lined(raw):
        calm = [raw(t, w) for (t, w), v in tlab.items() if v == "calm" and w in fit_days]
        calm = np.array([x for x in calm if x is not None])
        q = [float(np.quantile(calm, p)) for p in (0.90, 0.95, 0.99)] if len(calm) else [50, 68, 90]

        def val(t, w):
            s = raw(t, w)
            return (None, None) if s is None else (s, level_of(s, *q))
        return val, q

    v3, q3 = lined(r3raw)
    v4, q4 = lined(r4raw)
    return {"R1": r1, "R2": r2, "R3": v3, "R4": v4}, {"R3": q3, "R4": q4}


# ---------- report ----------

def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def fa(r):
    a, lo, hi, _, _ = r
    return "n/a" if a is None else f"{a:.3f} ({lo:.3f} to {hi:.3f})"


def row_of(i, r):
    return (f"| {i} | {SAYS[i]} | {pct(r['calm_watch'])} | {pct(r['calm_crit'])} | {'yes' if r['gate'] else 'no'} | "
            f"{fa(r['auc'])} | {fa(r['shift'])} | {pct(r['hit'])} | {r['auc'][3]:,} / {r['auc'][4]:,} |")


HEAD = ("| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | "
        "Positives at Watch+ | Positive / calm days |\n|---|---|---|---|---|---|---|---|---|")


def choose(results, ids):
    ok = [i for i in ids if results[i]["gate"] and results[i]["auc"][0] is not None]
    if not ok:
        return None
    best = max(results[i]["auc"][0] for i in ok)
    return min((i for i in ok if results[i]["auc"][0] >= best - 0.005), key=ids.index)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="score only the first N countries (a code check, never the report)")
    ap.add_argument("--cache", default="")
    a = ap.parse_args(argv)
    if a.limit and a.out == OUT:
        ap.error("--limit is a code check: give --out")
    rows = K.load()[:a.limit] if a.limit else K.load()
    with open(WEIGHTS) as f:
        through = dt.date.fromisoformat(json.load(f)["ucdp_through"]) - dt.timedelta(days=AFTER)
    if a.cache and os.path.exists(a.cache):
        with open(a.cache) as f:
            scores = json.load(f)
    else:
        with Pool(a.workers, initializer=_init) as pool:
            scores = dict(pool.map(score_country, rows, chunksize=2))
        if a.cache:
            with open(a.cache, "w") as f:
                json.dump(scores, f)

    vals, _ = CS.load(now=dt.datetime.combine(TO, dt.time(), dt.timezone.utc), days=(TO - FROM).days + BEFORE + 10)
    deaths = vals.get("deaths", {})
    esc = esc_weeks()
    clab = country_labels(rows, through, deaths, esc)
    th = TH.load()
    tlab = theatre_labels(th, clab, through, esc)
    fit_days = {d.isoformat() for d in wednesdays(FROM, min(FIT_TO, through))}
    test_days = {d.isoformat() for d in wednesdays(TEST_FROM, through)}
    pop = {r["iso3"]: float(r.get("population") or 0) for r in rows}

    cfit = {v: evaluate(clab, lambda p, w, v=v: variant(scores, p, w, v), fit_days) for v in VARIANTS}
    cv = choose(cfit, VARIANTS)
    cval = (lambda p, w: variant(scores, p, w, cv)) if cv else (lambda p, w: variant(scores, p, w, "C0"))
    rvals, rq = rollup_values(th, cval, pop, fit_days, tlab)
    rfit = {r: evaluate(tlab, rvals[r], fit_days) for r in ROLLUPS}
    rv = choose(rfit, ROLLUPS)

    ctest = {v: evaluate(clab, lambda p, w, v=v: variant(scores, p, w, v), test_days) for v in dict.fromkeys(["C0", cv or "C0"])}
    rtest = {r: evaluate(tlab, rvals[r], test_days) for r in dict.fromkeys(["R1", rv or "R1"])}

    # today's levels under the chosen rules, for the report's closing table
    last = max(d for d in scores[next(iter(scores))])
    lastw = max(d.isoformat() for d in wednesdays(FROM, dt.date.fromisoformat(last)))
    now_rows = []
    for t in th["theatres"]:
        s, lv = rvals[rv or "R1"](t, lastw)
        now_rows.append((t, s, lv))

    L = ["# Country levels and theatres built from them: the study", "",
         f"Written by `tools/rollup-study.py` on {dt.date.today().isoformat()}, on committed data, under `docs/ROLLUP_PLAN.md`",
         "(written on 21 December 2026, before any of these numbers were computed). Nothing here is edited by hand; rerun the",
         "tool to rewrite it.", "",
         f"Fit days: Wednesdays {FROM} to {min(FIT_TO, through)}. Test days: Wednesdays {TEST_FROM} to {through} (UCDP is",
         f"published through {through + dt.timedelta(days=AFTER)}, so a day needs its 56 days after inside that).", "",
         "## Countries, on the fit days", "", HEAD] + [row_of(v, cfit[v]) for v in VARIANTS] + [
         "", f"**Chosen: {cv or 'none'}** ({SAYS.get(cv, 'no variant passed the calm test')}). The highest fit AUC among the",
         "variants that pass the calm test; a tie within 0.005 goes to the lower id.", "",
         "## Theatres, on the fit days", "",
         f"Each roll-up reads the members' readings under {cv or 'C0'}. R3 and R4 lines from the fit period's calm theatre-days:",
         f"R3 {', '.join(f'{x:.1f}' for x in rq['R3'])}; R4 {', '.join(f'{x:.1f}' for x in rq['R4'])} (Watch, Elevated, Critical).", "",
         HEAD] + [row_of(r, rfit[r]) for r in ROLLUPS] + [
         "", f"**Chosen: {rv or 'none'}** ({SAYS.get(rv, 'no roll-up passed the calm test')}).", "",
         "## The test days, read once", "", HEAD] + [row_of(v, ctest[v]) for v in ctest] + [row_of(r, rtest[r]) for r in rtest]
    cs = skill(ctest[cv]) if cv else False
    rs = skill(rtest[rv]) if rv else False
    L += ["", "Skill (the plan's rule): an AUC of 0.60 or more on the test days, with the lower end of its 95% interval above the",
          "shifted control's AUC.", "",
          f"- Country level ({cv or 'C0'}): **{'skill' if cs else 'no skill'}**. "
          + ("Its levels may be drawn in colour." if cs else "Its levels are drawn as outlines with grey chips."),
          f"- Theatre level ({rv or 'R1'}): **{'skill' if rs else 'no skill'}**. "
          + ("Its levels may be drawn in colour." if rs else "Its levels are drawn as outlines with grey chips."), "",
          f"## Every theatre on {lastw}, under the chosen rules", "", "| Theatre | Reading | Level |", "|---|---|---|"]
    L += [f"| {t} | {'n/a' if s is None else f'{s:.1f}'} | {lv or 'n/a'} |" for t, s, lv in now_rows]
    L += ["", "## Notes", "",
          "- Positive and calm days follow the plan; a day in neither is left out. Theatre positives count an escalation week",
          "  of any core member or an event in `events.csv` that labels the theatre by THEATRES.md's member rule.",
          "- The shifted control pairs each day's label with the same place's reading 365 days earlier; a level with skill beats it.",
          "- Today's theatre reading (route B, K9) has history only from October 2026, after the last labelled day, so it is not",
          "  compared here."]
    with open(a.out, "w") as f:
        f.write("\n".join(L) + "\n")
    print(json.dumps({"country": cv, "rollup": rv, "country_skill": cs, "rollup_skill": rs}))


if __name__ == "__main__":
    main()
