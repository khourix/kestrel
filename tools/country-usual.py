#!/usr/bin/env python3
"""How many countries usually stand at each level: warwatch/data/country_usual.json, for the headline ("24 countries read
Critical, about as many as usual").

The levels are the escalation chance's (theatrelife.CHANCE_LINES) from chances made out of sample, week by week, by models
fitted only on the years before (rollup-study2.chances), so no week is counted with a model that had seen it. Run it after a
refit of the country model: python3 tools/country-usual.py (about 5 minutes, needs numpy); --from reads chances already saved
as JSON.
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import theatrelife as TL  # noqa: E402

OUT = os.path.join(ROOT, "warwatch", "data", "country_usual.json")


def usual(ch):
    """{iso3: {week: chance}} -> the file: per level, the median and the 10th and 90th percentiles of the countries at it in a week."""
    by = {}
    for weeks in ch.values():
        for w, p in weeks.items():
            c = by.setdefault(w, {"Watch": 0, "Elevated": 0, "Critical": 0})
            lv = TL.chance_level(p)
            if lv in c:
                c[lv] += 1
    ws = sorted(by)
    q = lambda xs, f: sorted(xs)[min(len(xs) - 1, int(f * len(xs)))]
    out = {"made": dt.date.today().isoformat(), "from": ws[0], "to": ws[-1], "weeks": len(ws)}
    for lv in ("Watch", "Elevated", "Critical"):
        xs = [by[w][lv] for w in ws]
        out[lv] = {"median": round(statistics.median(xs)), "low": q(xs, .1), "high": q(xs, .9)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", help="chances already saved as JSON, instead of making them")
    a = ap.parse_args()
    if a.src:
        with open(a.src, encoding="utf-8") as f:
            ch = json.load(f)
    else:
        s = importlib.util.spec_from_file_location("rs2", os.path.join(HERE, "rollup-study2.py"))
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        ch = m.chances()
    out = usual(ch)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
