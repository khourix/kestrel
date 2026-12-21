#!/usr/bin/env python3
"""Round 3 of docs/ROLLUP_PLAN.md (its note of 21 December 2026): the theatre rule that was live on 21 December 2026, on the
plan's own test days. That rule (R8) gave a theatre its most at-risk core country's escalation chance, read on the countries'
lines (theatrelife.chance_level), and it had not been through the plan's calm test. Replaces its section of docs/ROLLUP.md.

    python3 tools/rollup-study3.py [--report docs/ROLLUP.md] [--cache chances.json]

The chances, labels, days, tests and skill rule are round 2's (tools/rollup-study2.py); nothing is fitted here. It may use
numpy; the build never runs it.
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import theatrelife as TL  # noqa: E402

_spec = importlib.util.spec_from_file_location("rollup_study2", os.path.join(ROOT, "tools", "rollup-study2.py"))
R2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R2)
R1 = R2.R1

REPORT = os.path.join(ROOT, "docs", "ROLLUP.md")
HEADING = "## Round 3: the theatre rule that was live, on the same test"
SAYS = {"R8": "highest core member's chance, on the countries' lines", "R8 one": "R8, theatres with one core country",
        "R8 several": "R8, theatres with several core countries"}


def study(cache=""):
    """Round 2's chances and labels: -> (chance(iso3, wednesday), theatre labels, theatres, fit days, test days)."""
    if cache and os.path.exists(cache):
        with open(cache) as f:
            ch = json.load(f)
    else:
        ch = R2.chances()
        if cache:
            with open(cache, "w") as f:
                json.dump(ch, f)
    rows = R1.K.load()
    with open(R1.WEIGHTS) as f:
        through = dt.date.fromisoformat(json.load(f)["ucdp_through"]) - dt.timedelta(days=R1.AFTER)
    vals, _ = R1.CS.load(now=dt.datetime.combine(R1.TO, dt.time(), dt.timezone.utc), days=(R1.TO - R1.FROM).days + R1.BEFORE + 10)
    esc = R1.esc_weeks()
    clab = R1.country_labels(rows, through, vals.get("deaths", {}), esc)
    th = R1.TH.load(raw=True)
    tlab = R1.theatre_labels(th, clab, through, esc)

    def chance(iso, wed):
        """The chance published on the Monday on or before the day, as round 2 reads it."""
        d = dt.date.fromisoformat(wed)
        return (ch.get(iso) or {}).get((d - dt.timedelta(days=d.weekday())).isoformat())
    return (chance, tlab, th["theatres"], {d.isoformat() for d in R1.wednesdays(R1.FROM, min(R1.FIT_TO, through))},
            {d.isoformat() for d in R1.wednesdays(R1.TEST_FROM, through)})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=REPORT)
    ap.add_argument("--cache", default="")
    a = ap.parse_args(argv)
    chance, tlab, ths, _, test_days = study(a.cache)

    def r8(t, w):
        xs = [p for p in (chance(c, w) for c in ths[t]["core"]) if p is not None]
        return (None, None) if not xs else (max(xs), TL.chance_level(max(xs)))

    one = {t for t, m in ths.items() if len(m["core"]) == 1}
    res = {"R8": R1.evaluate(tlab, r8, test_days),
           "R8 one": R1.evaluate({k: v for k, v in tlab.items() if k[0] in one}, r8, test_days),
           "R8 several": R1.evaluate({k: v for k, v in tlab.items() if k[0] not in one}, r8, test_days)}
    R1.SAYS.update(SAYS)
    L = ["", HEADING, "",
         "Written by `tools/rollup-study3.py`. The rule that was live on 21 December 2026 (R8) had not been through the plan's calm",
         "test. Here it is on round 2's test days, with round 2's labels, tests and skill rule. Nothing was fitted.", "",
         R1.HEAD] + [R1.row_of(k, r) for k, r in res.items()] + [
         "", f"- The live rule: **{'passes' if res['R8']['gate'] else 'fails'} the calm test** "
         f"and has **{'skill' if R1.skill(res['R8']) else 'no skill'}**.", ""]
    with open(a.report) as f:
        old = f.read()
    if HEADING in old:
        at = old.index("\n" + HEADING)
        end = old.find("\n## ", at + 5)
        old = old[:at].rstrip("\n") + "\n" + (old[end:] if end > 0 else "")
    with open(a.report, "w") as f:
        f.write(old.rstrip("\n") + "\n" + "\n".join(L))
    print(json.dumps({k: {x: r[x] for x in ("gate", "auc")} for k, r in res.items()}, default=str))


if __name__ == "__main__":
    main()
