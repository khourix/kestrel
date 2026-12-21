#!/usr/bin/env python3
"""Round 2 of docs/ROLLUP_PLAN.md (its section of 21 December 2026, written before these numbers): the phase 5a escalation
chance as the country level (C6), and three roll-ups of it (R5 to R7), under round 1's labels, split, tests and skill rule.
Appends its section to docs/ROLLUP.md.

    python3 tools/rollup-study2.py [--report docs/ROLLUP.md] [--cache chances.json]

The chances are validate_country's, out of sample: for each test year the model is fitted on the years before it only (with
its 30-day embargo, lambda 0.3 as docs/COUNTRY_MODEL.md chose), and its published chance (the shrink fitted on earlier test
years) is given for every Monday of the year, not only the labelled ones, so every Wednesday of this plan has one. Nothing is
written but the report and the cache; the committed model and its report are not touched. It may use numpy; the build never
runs it.
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import validate_country as VC  # noqa: E402

_spec = importlib.util.spec_from_file_location("rollup_study", os.path.join(ROOT, "tools", "rollup-study.py"))
R1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R1)

LAM = 0.3
REPORT = os.path.join(ROOT, "docs", "ROLLUP.md")
HEADING = "## Round 2: the escalation chance (C6) and its roll-ups"
SAYS = {"C6": "phase 5a escalation chance", "R5": "any core member: 1 - product of (1 - chance)",
        "R6": "highest core member's chance", "R7": "population-weighted mean of core chances"}


def chances():
    """-> {iso3: {monday iso: published escalation chance}} for every Monday of the test years 2019 to 2026."""
    tb = VC.table(check_cells=0)
    conts = sorted(set(tb["cont"]))
    n_ctry = len(tb["iso3"])
    S = VC.stack(tb, ("esc", "hit", "acts"))
    joint = ["hit", "esc"]
    raw = np.full(len(S["y"]), np.nan)
    base = np.full(len(S["y"]), np.nan)
    for Y in VC.TEST_YEARS:
        cut = dt.date(Y, 1, 1).toordinal() - VC.EMBARGO
        tr = S["lab"] & (S["date"] < cut)
        te = (S["year"] == Y) & (S["task"] == "esc")
        fo = VC.Fold(S, tr, conts, n_ctry, joint)
        th = VC.fit(fo.X[fo.rows(tr)], S["y"][tr & fo.sub], fo.pen, fo.lower, LAM)
        m = te & fo.sub
        raw[m] = VC.sigmoid(fo.X[fo.rows(m)] @ th)
        b = VC.base_rates(S, tr, n_ctry)
        base[m] = [b.get(("esc", int(c)), np.nan) for c in S["country"][m]]
        print("fitted", Y, flush=True)
    _, gp = VC.published(S, raw, base, "esc")
    pub = np.full(len(raw), np.nan)
    for Y, (g, ph) in gp.items():
        m = (S["year"] == Y) & (S["task"] == "esc") & ~np.isnan(raw)
        pub[m] = VC.shrink(raw[m], base[m], g, ph)
    out = {}
    esc = (S["task"] == "esc") & ~np.isnan(pub)
    for c, d, p in zip(S["country"][esc], S["date"][esc], pub[esc]):
        out.setdefault(tb["iso3"][int(c)], {})[dt.date.fromordinal(int(d)).isoformat()] = float(p)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=REPORT)
    ap.add_argument("--cache", default="")
    a = ap.parse_args(argv)
    if a.cache and os.path.exists(a.cache):
        with open(a.cache) as f:
            ch = json.load(f)
    else:
        ch = chances()
        if a.cache:
            with open(a.cache, "w") as f:
                json.dump(ch, f)

    rows = R1.K.load()
    with open(R1.WEIGHTS) as f:
        through = dt.date.fromisoformat(json.load(f)["ucdp_through"]) - dt.timedelta(days=R1.AFTER)
    vals, _ = R1.CS.load(now=dt.datetime.combine(R1.TO, dt.time(), dt.timezone.utc), days=(R1.TO - R1.FROM).days + R1.BEFORE + 10)
    esc = R1.esc_weeks()
    clab = R1.country_labels(rows, through, vals.get("deaths", {}), esc)
    th = R1.TH.load()
    tlab = R1.theatre_labels(th, clab, through, esc)
    fit_days = {d.isoformat() for d in R1.wednesdays(R1.FROM, min(R1.FIT_TO, through))}
    test_days = {d.isoformat() for d in R1.wednesdays(R1.TEST_FROM, through)}
    pop = {r["iso3"]: float(r.get("population") or 0) for r in rows}

    def chance(iso, wed):
        """The chance published on the Monday on or before the day: a Wednesday reads the Monday two days before, and the
        shifted control's day (365 days earlier, a Tuesday) the Monday before it."""
        d = dt.date.fromisoformat(wed)
        mon = (d - dt.timedelta(days=d.weekday())).isoformat()
        return (ch.get(iso) or {}).get(mon)

    def lined(raw, lab):
        calm = np.array([x for x in (raw(p, w) for (p, w), v in lab.items() if v == "calm" and w in fit_days) if x is not None])
        q = [float(np.quantile(calm, p)) for p in (0.90, 0.95, 0.99)]

        def val(p, w):
            s = raw(p, w)
            return (None, None) if s is None else (s, R1.level_of(s, *q))
        return val, q

    c6, qc = lined(chance, clab)

    def core(t, w):
        xs = [(chance(c, w), pop.get(c, 0)) for c in th["theatres"][t]["core"]]
        return [(p, n) for p, n in xs if p is not None]

    def r5(t, w):
        xs = core(t, w)
        return None if not xs else 1 - float(np.prod([1 - p for p, _ in xs]))

    def r6(t, w):
        xs = core(t, w)
        return None if not xs else max(p for p, _ in xs)

    def r7(t, w):
        xs = [(p, n) for p, n in core(t, w) if n > 0]
        return None if not xs else sum(p * n for p, n in xs) / sum(n for _, n in xs)

    rv, rq = {}, {}
    for k, f in (("R5", r5), ("R6", r6), ("R7", r7)):
        rv[k], rq[k] = lined(f, tlab)

    cfit = R1.evaluate(clab, c6, fit_days)
    rfit = {k: R1.evaluate(tlab, rv[k], fit_days) for k in rv}
    ok = [k for k in rv if rfit[k]["gate"] and rfit[k]["auc"][0] is not None]
    best = max((rfit[k]["auc"][0] for k in ok), default=None)
    rch = min((k for k in ok if rfit[k]["auc"][0] >= best - 0.005), key=list(rv).index) if ok else None
    ctest = R1.evaluate(clab, c6, test_days)
    rtest = {k: R1.evaluate(tlab, rv[k], test_days) for k in dict.fromkeys(["R6", rch or "R6"])}
    cs = cfit["gate"] and R1.skill(ctest)
    rs = bool(rch) and R1.skill(rtest[rch])

    R1.SAYS.update(SAYS)
    pc = lambda x: f"{100 * x:.1f}%"
    L = ["", HEADING, "",
         "Written by `tools/rollup-study2.py`, under the plan's round 2 section (written before these numbers). Same labels,",
         "days, tests and skill rule as round 1.", "",
         f"C6 lines from the fit period's calm country-days: Watch {pc(qc[0])}, Elevated {pc(qc[1])}, Critical {pc(qc[2])} chance.",
         "Theatre lines, the same way: " + "; ".join(f"{k} {', '.join(pc(x) for x in rq[k])}" for k in rq) + ".", "",
         "### On the fit days", "", R1.HEAD, R1.row_of("C6", cfit)] + [R1.row_of(k, rfit[k]) for k in rv] + [
         "", f"**Roll-up chosen: {rch or 'none'}** ({SAYS.get(rch, 'no roll-up passed the calm test')}).", "",
         "### The test days, read once", "", R1.HEAD, R1.row_of("C6", ctest)] + [R1.row_of(k, rtest[k]) for k in rtest] + [
         "", f"- Country level (C6): **{'skill' if cs else 'no skill'}**"
         + (". A country's level is its C6 level, in colour; the reading stays beside it in grey." if cs
            else (" (it fails the calm test on the fit days)" if not cfit["gate"] else "") + ". Round 1's rule stands."),
         f"- Theatre level ({rch or 'none'}): **{'skill' if rs else 'no skill'}**"
         + (". Theatres take this level, in colour." if rs else ". R3 gives the level, as an outline and a grey chip."), ""]
    with open(a.report) as f:
        old = f.read()
    if HEADING in old:
        old = old[:old.index("\n" + HEADING)].rstrip("\n") + "\n"
    with open(a.report, "w") as f:
        f.write(old + "\n".join(L))
    print(json.dumps({"c6_gate": cfit["gate"], "c6_skill": cs, "rollup": rch, "rollup_skill": rs}))


if __name__ == "__main__":
    main()
