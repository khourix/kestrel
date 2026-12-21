#!/usr/bin/env python3
"""Round 4 of docs/ROLLUP_PLAN.md (its section of 21 December 2026, written before these numbers): a level for theatres with
several core countries that counts only the fighting between the theatre's own sides (O1 to O3). Replaces its section of
docs/ROLLUP.md.

    python3 tools/rollup-study4.py --ucdp DIR [--report docs/ROLLUP.md] [--cache chances.json]

DIR holds UCDP's event files as downloaded from ucdp.uu.se/downloads: ged261-csv.zip (GED 26.1, to 2025) and the candidate
releases of 2026 (GEDEvent_v26_*.csv). They are read for who fought whom, which the country record does not keep; nothing of
them is written but this report's counts. Countries' chances, days and tests are round 2's. It may use numpy; the build never
runs it.
"""
import argparse
import csv
import datetime as dt
import glob
import importlib.util
import io
import json
import os
import re
import statistics
import sys
import zipfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import countries as K  # noqa: E402
import countrydata as D  # noqa: E402
import countrysignals as CS  # noqa: E402
import geo  # noqa: E402
import theatrelife as TL  # noqa: E402
import theatres as TH  # noqa: E402

_spec = importlib.util.spec_from_file_location("rollup_study3", os.path.join(ROOT, "tools", "rollup-study3.py"))
R3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R3)
R1 = R3.R1

REPORT = os.path.join(ROOT, "docs", "ROLLUP.md")
HEADING = "## Round 4: a theatre's own conflict"
LAG, YEAR = 60, 365
SINCE = dt.date(2017, 1, 1)
FIT_FROM = dt.date(2019, 1, 2)
GROUP_DEATHS = TL.PARTY_DEATHS
SAYS = {"O1": "own share of each country's chance, countries' lines", "O2": "O1 on its own fitted lines",
        "O3": "logistic on the theatre's own fighting, countries' lines"}
NOT_A_GROUP = re.compile(r"Government of |XXX\d*|Civilians$|Supporters of ")


def events(folder):
    """UCDP's events since SINCE as (day, iso3, type, governments a, governments b, groups, deaths), each event id once: the yearly
    file for the years it covers, the candidate releases for the days after it."""
    rows = K.load()
    named, named2, to3 = D._ucdp_iso3(rows), CS.ucdp_namer(rows), {r["iso2"]: r["iso3"] for r in rows}
    locate = CS.locator(rows, D.shapes(geo.load(), rows))
    out, seen, end = [], set(), ""

    def place(e):
        """The country record's own rule. Only Israel's and Morocco's events need the map: UCDP files Gaza, the West Bank and Western
        Sahara under them."""
        return to3.get(CS.ucdp_place(e, locate, named2)) if e["country"] in ("Israel", "Morocco") else named(e["country"])

    def take(f, after):
        last = after
        for e in csv.DictReader(f):
            day = e["date_start"][:10]
            if day < SINCE.isoformat() or day <= after or e["id"] in seen:
                continue
            seen.add(e["id"])
            last = max(last, day)
            sides = [[p.strip() for p in e[s].split(",") if p.strip()] for s in ("side_a", "side_b")]
            govs = [frozenset(g for g in (TL._gov(p, named) for p in side) if g) for side in sides]
            out.append((dt.date.fromisoformat(day), place(e), e["type_of_violence"], govs[0], govs[1],
                        frozenset(p for side in sides for p in side if not NOT_A_GROUP.match(p)), float(e["best"] or 0)))
        return last
    for z in sorted(glob.glob(os.path.join(folder, "ged*-csv.zip"))):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                with zf.open(n) as f:
                    end = max(end, take(io.TextIOWrapper(f, encoding="utf-8-sig"), ""))
    for p in sorted(glob.glob(os.path.join(folder, "GEDEvent_v*.csv"))):
        with open(p, encoding="utf-8-sig", newline="") as f:
            take(f, end)
    return sorted((e for e in out if e[1]), key=lambda e: e[0])


def groups_across(ev, core):
    """Case 3: the index of every event by an armed group that, in the 12 months to that event's day, killed or lost 25 or more
    in each of two or more core countries."""
    by, hit = {}, set()
    for i, e in enumerate(ev):
        if e[1] in core and e[2] in ("1", "2"):
            for g in e[5]:
                by.setdefault(g, []).append(i)
    for idx in by.values():
        if len({ev[i][1] for i in idx}) < 2:
            continue
        a, tot = 0, {}
        for k, i in enumerate(idx):
            tot[ev[i][1]] = tot.get(ev[i][1], 0) + ev[i][6]
            while (ev[i][0] - ev[idx[a]][0]).days >= YEAR:
                tot[ev[idx[a]][1]] -= ev[idx[a]][6]
                a += 1
            if sum(v >= GROUP_DEATHS for v in tot.values()) >= 2:
                hit.add(i)
    return hit


def own(ev, m):
    """{iso3: {day: own deaths}} for one theatre, by the plan's three cases."""
    core, members = set(m["core"]), set(m["core"]) | set(m["party"])
    across, out = groups_across(ev, core), {}
    for i, (day, where, kind, a, b, _, n) in enumerate(ev):
        if where not in members or not n:
            continue
        sides = i in across
        if kind == "1" and not sides:
            pairs = {(x, y) for x in a & members for y in b & members if x != y}
            sides = any(where in core or x in core or y in core for x, y in pairs) or \
                any(g != where and (g in core or where in core) for g in (a | b) & members)
        if sides:
            d = out.setdefault(where, {})
            d[day] = d.get(day, 0) + n
    return out


class Series:
    """Daily deaths as a running sum, so any window is one subtraction."""
    def __init__(self, days):
        self.a = np.zeros((dt.date(2027, 1, 1) - SINCE).days + 1)
        for d, n in days.items():
            self.a[(d - SINCE).days + 1] += n
        self.a = np.cumsum(self.a)

    def between(self, a, b):
        """Deaths on the days a <= day < b."""
        at = lambda d: self.a[max(0, min(len(self.a) - 1, (d - SINCE).days))]
        return float(at(b) - at(a))


def own_weeks(s, through):
    """The Mondays of the theatre's own escalation weeks: escalation.py's rule on its own deaths."""
    w, m = [], SINCE + dt.timedelta(days=(7 - SINCE.weekday()) % 7)
    while m + dt.timedelta(days=7) <= through:
        w.append((m, s.between(m, m + dt.timedelta(days=7))))
        m += dt.timedelta(days=7)
    return [w[i][0] for i in range(52, len(w)) if w[i][1] >= 25 and w[i][1] >= 3 * statistics.median(x for _, x in w[i - 52:i])]


def between_members(e, m):
    """An events.csv row in which a member acts against, or inside, another member, one of the two a core country."""
    core, members = set(m["core"]), set(m["core"]) | set(m["party"])
    return any(x != y and (x in core or y in core) for x in set(e["acting"]) & members for y in set(e["where"]) & members)


def features(s, d):
    k = d - dt.timedelta(days=LAG)
    return [np.log1p(s.between(k - dt.timedelta(days=n), k)) for n in (365, 91)]


def logistic(X, y, ridge=1.0):
    X = np.column_stack([np.ones(len(X)), X])
    w, pen = np.zeros(X.shape[1]), np.array([0.0] + [ridge] * (X.shape[1] - 1))
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w))
        w -= np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]) + np.diag(pen) + 1e-9 * np.eye(len(w)), X.T @ (p - y) + pen * w)
    return w


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ucdp", required=True)
    ap.add_argument("--report", default=REPORT)
    ap.add_argument("--cache", default="")
    a = ap.parse_args(argv)
    chance, tlab, ths, fit_days, test_days = R3.study(a.cache)
    ths = {t: m for t, m in ths.items() if len(m["core"]) > 1}
    through = dt.date.fromisoformat(max(test_days))
    ev = events(a.ucdp)
    last = ev[-1][0]
    print(f"{len(ev):,} events, {ev[0][0]} to {last}", flush=True)
    total = {}
    for day, where, *_, n in ev:
        d = total.setdefault(where, {})
        d[day] = d.get(day, 0) + n
    total = {c: Series(d) for c, d in total.items()}
    by = {t: own(ev, m) for t, m in ths.items()}
    ownc = {t: {c: Series(d) for c, d in x.items()} for t, x in by.items()}
    owns, weeks, marks = {}, {}, {}
    for t, x in by.items():
        s = {}
        for d in x.values():
            for k, n in d.items():
                s[k] = s.get(k, 0) + n
        owns[t], weeks[t] = Series(s), own_weeks(Series(s), last)
        marks[t] = sorted(dt.date.fromisoformat(e["date"]) for e in TH.scope() if TH.touches(e, t, {"theatres": ths}) and between_members(e, ths[t]))

    def label(t, d):
        pos = any(R1.starts(x, d + dt.timedelta(days=R1.POS_FROM), d + dt.timedelta(days=R1.POS_TO)) for x in (weeks[t], marks[t]))
        if pos:
            return "pos"
        near = any(R1.starts(x, d - dt.timedelta(days=R1.BEFORE), d + dt.timedelta(days=R1.AFTER)) for x in (weeks[t], marks[t]))
        return None if near or owns[t].between(d - dt.timedelta(days=R1.BEFORE), d) >= R1.DEATHS_28 else "calm"

    olab = {(t, d.isoformat()): v for t in ths for d in R1.wednesdays(R1.FROM, through) if (v := label(t, d))}
    blab = {k: v for k, v in tlab.items() if k[0] in ths}

    def share(t, c, d):
        k = d - dt.timedelta(days=LAG)
        n = total[c].between(k - dt.timedelta(days=YEAR), k) if c in total else 0
        return 0.0 if not n or c not in ownc[t] else min(1.0, ownc[t][c].between(k - dt.timedelta(days=YEAR), k) / n)

    def o1(t, w):
        d = dt.date.fromisoformat(w)
        xs = [(chance(c, w), share(t, c, d)) for c in ths[t]["core"]]
        return None if any(p is None for p, _ in xs) else 1 - float(np.prod([1 - p * s for p, s in xs]))

    known = R1.TEST_FROM - dt.timedelta(days=R1.POS_TO + 1)
    tr = [(t, d) for t in ths for d in R1.wednesdays(FIT_FROM, known)]
    w3 = logistic(np.array([features(owns[t], d) for t, d in tr]), np.array([label(t, d) == "pos" for t, d in tr], float))

    def o3(t, w):
        return float(1 / (1 + np.exp(-(w3[0] + np.dot(w3[1:], features(owns[t], dt.date.fromisoformat(w)))))))

    q = [float(np.quantile([o1(t, w) for (t, w), v in olab.items() if v == "calm" and w in fit_days], p)) for p in (.90, .95, .99)]
    lined = lambda f, lv: lambda t, w: (None, None) if (p := f(t, w)) is None else (p, lv(p))
    rules = {"O1": lined(o1, TL.chance_level), "O2": lined(o1, lambda p: R1.level_of(p, *q) if p > 0 else "Normal"), "O3": lined(o3, TL.chance_level)}
    calm_ok = lambda r: r["calm_watch"] is not None and r["calm_watch"] <= .15 and r["calm_crit"] <= .03

    def judge(k, days):
        r, b = R1.evaluate(olab, rules[k], days), R1.evaluate(blab, rules[k], days)
        r["gate"] = calm_ok(r) and calm_ok(b)
        b["gate"] = calm_ok(b)
        return r, b, r["gate"] and r["hit"] is not None and r["hit"] >= .5
    fit = {k: judge(k, fit_days) for k in rules}
    ok = [k for k in rules if fit[k][2] and fit[k][0]["auc"][0] is not None]
    best = max((fit[k][0]["auc"][0] for k in ok), default=None)
    ch = min((k for k in ok if fit[k][0]["auc"][0] >= best - .005), default=None)
    test = judge(ch, test_days) if ch else None

    R1.SAYS.update({k: v for k, v in SAYS.items()} | {f"{k} old": f"{k}, on round 1's labels" for k in SAYS})
    pc = lambda x: f"{100 * x:.1f}%"
    two = lambda k, j: [R1.row_of(k, j[0]), R1.row_of(f"{k} old", j[1])]
    L = ["", HEADING, "",
         "Written by `tools/rollup-study4.py`, under the plan's round 4 section (written before these numbers), for the "
         f"{len(ths)} theatres with", "several core countries. Each rule has two rows: on the own labels, then on round 1's. \"Passes calm test\" on the first row",
         "needs both.", "",
         f"Own fighting is read from {len(ev):,} UCDP events, {ev[0][0]} to {last}. O2's lines: Watch {pc(q[0])}, Elevated {pc(q[1])}, Critical {pc(q[2])}.",
         f"O3: intercept {w3[0]:.2f}, {w3[1]:.2f} per log own deaths in a year, {w3[2]:.2f} in 91 days, fitted on {len(tr):,} theatre-days.", "",
         "### On the fit days", "", R1.HEAD] + [x for k in rules for x in two(k, fit[k])] + [
         "", f"**Rule chosen: {ch or 'none'}**" + (f" ({SAYS[ch]})." if ch else ": no rule passed the calm test and caught half of the positive days."), ""]
    if test:
        L += ["### The test days, read once", "", R1.HEAD] + two(ch, test) + [
            "", f"- {ch} **{'passes' if test[2] else 'does not pass'}**" + (
                ". Theatres with several countries take this level, in colour." if test[2] else ". Theatres with several countries stay without a level."), ""]
    days = lambda t, v, ds: sum(1 for (x, w), y in olab.items() if x == t and y == v and w in ds)
    now = test_days and max(test_days)
    L += ["### Theatre by theatre", "",
          "| Theatre | Own deaths, last 365 days read | Own escalation weeks since 2018 | Own positive / calm test days | Chosen rule on the last test day |", "|---|---|---|---|---|"]
    for t in ths:
        lv = rules[ch](t, now) if ch else (None, None)
        L.append(f"| {t} | {owns[t].between(last - dt.timedelta(days=364), last + dt.timedelta(days=1)):,.0f} | {len(weeks[t])} | "
                 f"{days(t, 'pos', test_days)} / {days(t, 'calm', test_days)} | {'n/a' if lv[0] is None else f'{pc(lv[0])}, {word(lv[1])}'} |")
    L.append("")
    with open(a.report) as f:
        old = f.read()
    if HEADING in old:
        at = old.index("\n" + HEADING)
        end = old.find("\n## ", at + 5)
        old = old[:at].rstrip("\n") + "\n" + (old[end:] if end > 0 else "")
    with open(a.report, "w") as f:
        f.write(old.rstrip("\n") + "\n" + "\n".join(L))
    print(json.dumps({"chosen": ch, "passes": bool(test and test[2]), "lines": q}))


def word(lv):
    return "Steady" if lv == "Normal" else lv


if __name__ == "__main__":
    main()
