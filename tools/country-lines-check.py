#!/usr/bin/env python3
"""The country reading's checks (docs/COUNTRY_LINES_PLAN.md, written on 19 December 2026 before any country reading was
computed), on committed data only, and the report docs/COUNTRY_LINES.md.

    python3 tools/country-lines-check.py [--out docs/COUNTRY_LINES.md] [--workers 4]

Every Wednesday from 1 April 2024 to 30 November 2026, every country is scored as the build would have scored it that day
(countryreading.rows with asof: each family from its points on or before the day minus its usual delay, so no look-ahead).

Calm days: a country-day is calm when no escalation week (data/escalation_weeks.csv) starts in the 28 days before it or the
56 days after it, and the country's UCDP deaths in the 28 days up to it are fewer than 25. A day whose 56 days after run past
the last month UCDP has published is left out of calm and of positive, because its label is not known yet.

  Check 1 (the gate): on calm country-days with a reading, the share at Watch or above is between 5% and 15%, the share at
  Critical is 3% or less, and no continent with at least 2,000 calm country-days has more than 25% at Watch or above.
  Check 2 (reported): the AUC of the reading on country-days 1 to 30 days before an escalation week against calm country-days,
  with a 95% interval by country blocks, and the shifted control (the same readings moved by 365 days).
  Check 3 (reported): for the seven theatres that are one country, the share of days on which the country's level equals the
  theatre's live level (forward/log.csv, composite_level), and the ten largest gaps.

It may use numpy (the plan allows it); the build never runs it.
"""
import argparse
import bisect
import csv
import datetime as dt
import json
import os
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))

import countries as K  # noqa: E402
import countryreading as CR  # noqa: E402
import engine as E  # noqa: E402
import countrysignals as CS  # noqa: E402

FROM, TO = dt.date(2024, 4, 1), dt.date(2026, 11, 30)
BEFORE, AFTER, DEATHS_28 = 28, 56, 25
POS_FROM, POS_TO = 1, 30
SHIFT = 365
FIT_FROM, FIT_TO, EVAL_FROM = dt.date(2024, 4, 1), dt.date(2025, 3, 31), dt.date(2025, 4, 1)
CONT_MIN = 2000
BOOT, SEED = 1000, 20261219
ONE_COUNTRY = {"iran": "IRN", "iraq": "IRQ", "lebanon": "LBN", "syria": "SYR", "libya": "LBY", "taiwan": "TWN", "drc": "COD"}
RANK = {"Normal": 0, "Watch": 1, "Elevated": 2, "Critical": 3}
ESC = os.path.join(ROOT, "warwatch", "data", "escalation_weeks.csv")
WEIGHTS = os.path.join(ROOT, "warwatch", "data", "country_weights.json")
OUT = os.path.join(ROOT, "docs", "COUNTRY_LINES.md")

_REC = _TESTS = None


def wednesdays(a, b):
    d = a + dt.timedelta(days=(2 - a.weekday()) % 7)
    while d <= b:
        yield d
        d += dt.timedelta(days=7)


def days_needed():
    """Wednesdays, plus the same days a year before for the shifted control."""
    w = list(wednesdays(FROM, TO))
    return sorted(set(w) | {d - dt.timedelta(days=SHIFT) for d in w})


def _init():
    global _REC, _TESTS
    first = min(days_needed()) - dt.timedelta(days=CR.KEEP + 30)
    _REC = CS.load(now=dt.datetime.combine(TO, dt.time(), dt.timezone.utc), days=(TO - first).days)
    _TESTS = CR.load_tests()


def score_country(row):
    """-> [(day, score, level, live domains, zc, shape)] for one country on every day needed. zc and shape (the engine's
    calm-world key) let the fallback recompute the levels under a pooled calibration without rescoring."""
    out = []
    for d in days_needed():
        rs, _ = CR.rows(_REC, row["iso3"], row["continent"], _TESTS, row["iso2"], asof=d.isoformat())
        rd = CR.from_rows(rs, row["iso3"], shown=False, cal=(0.0, 1.0), with_shape=True)
        out.append((d.isoformat(), rd["score"], rd["level"], len(rd["domains"]), rd["zc"], rd.get("_shape")))
    return row["iso3"], out


FIRST_HEAD = "## First run, 20 December 2026 (the original live rule)"


def first_run(path):
    """The first run's report, kept as it was under its own heading (COUNTRY_LINES_PLAN.md, 20 December 2026). Read from the
    report being replaced: its own first-run section, or, the first time, the whole report with its headings one level down."""
    try:
        with open(path) as f:
            old = f.read()
    except OSError:
        return ""
    if FIRST_HEAD in old:
        return old[old.index(FIRST_HEAD):].rstrip("\n")
    if "original live rule" in old or not old.startswith("# Country readings: the checks"):
        return ""
    body = old.split("\n", 1)[1].lstrip("\n")
    body = "\n".join("#" + ln if ln.startswith("## ") else ln for ln in body.split("\n"))
    return FIRST_HEAD + "\n\n" + body.rstrip("\n")


def thaw(shape):
    """The shape as JSON gave it back -> the tuple engine.thresholds keys on."""
    return tuple((dm, tuple((bool(b), k) for b, k in fl)) for dm, fl in shape)


def levels_under(keys, by, calib):
    """{key: (level, score)} for country-days under a calibration (mu, kappa), from each day's zc and shape."""
    out = {}
    for k in keys:
        zc, shape = by[k][3], by[k][4]
        _, th = E.thresholds(thaw(shape), CR.EQUAL, k[0], calib)
        out[k] = (E.LEVELS[sum(zc >= t for t in th)], round(E.logistic_score(zc, th), 1))
    return out


def fit_calib(keys, by):
    """One pooled (mu, kappa) on the fit days: the pair whose calm-day shares above the Watch, Elevated and Critical lines come
    closest to the shares the lines are drawn at (10%, 5% and 1%), in squared relative error. A grid in steps of 0.1, then
    0.01 around the best pair (engine.thresholds rounds a calibration to two decimals)."""
    nominal = [1 - p for p in E.PCTS]

    def loss(c):
        lv = levels_under(keys, by, c)
        n = len(keys)
        got = [sum(RANK[lv[k][0]] >= i for k in keys) / n for i in (1, 2, 3)]
        return sum(((g - m) / m) ** 2 for g, m in zip(got, nominal)), got

    best = None
    for mu in [x / 10 for x in range(-10, 11)]:
        for kap in [x / 10 for x in range(5, 21)]:
            l, got = loss((mu, kap))
            if best is None or l < best[0]:
                best = (l, (mu, kap), got)
    m0, k0 = best[1]
    for mu in [round(m0 + x / 100, 2) for x in range(-9, 10)]:
        for kap in [round(k0 + x / 100, 2) for x in range(-9, 10)]:
            if kap <= 0:
                continue
            l, got = loss((mu, kap))
            if l < best[0]:
                best = (l, (mu, kap), got)
    return best


def deaths_by_day():
    """{iso2: {day: UCDP deaths}} from the committed country record."""
    vals, _ = CS.load(now=dt.datetime.combine(TO, dt.time(), dt.timezone.utc), days=(TO - FROM).days + BEFORE + 10)
    return vals.get("deaths", {})


def labels(rows, through):
    """-> {(iso3, day): 'calm' | 'pos' | None} for every Wednesday. through: the last day whose 56 days after are known."""
    esc = {}
    with open(ESC, newline="") as f:
        for r in csv.DictReader(f):
            esc.setdefault(r["iso3"], []).append(dt.date.fromisoformat(r["week"]))
    for v in esc.values():
        v.sort()
    deaths = deaths_by_day()
    out = {}
    for r in rows:
        weeks, dd = esc.get(r["iso3"], []), deaths.get(r["iso2"], {})
        for d in wednesdays(FROM, TO):
            if d > through:
                out[(r["iso3"], d.isoformat())] = None
                continue
            def starts(a, b):
                i = bisect.bisect_left(weeks, a)
                return i < len(weeks) and weeks[i] <= b
            dead = sum(dd.get((d - dt.timedelta(days=k)).isoformat(), 0.0) for k in range(BEFORE))
            calm = not starts(d - dt.timedelta(days=BEFORE), d + dt.timedelta(days=AFTER)) and dead < DEATHS_28
            pos = starts(d + dt.timedelta(days=POS_FROM), d + dt.timedelta(days=POS_TO))
            out[(r["iso3"], d.isoformat())] = "pos" if pos else "calm" if calm else None
    return out


def auc(pos, neg):
    import numpy as np
    if not len(pos) or not len(neg):
        return None
    allv = np.concatenate([pos, neg])
    from scipy.stats import rankdata
    rk = rankdata(allv)
    return float((rk[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def auc_ci(by_country):
    """by_country: {iso3: (pos scores, calm scores)}. -> (auc, lo, hi) with a 95% interval from resampling countries."""
    import numpy as np
    keys = sorted(by_country)
    P = np.concatenate([by_country[k][0] for k in keys]) if keys else np.array([])
    N = np.concatenate([by_country[k][1] for k in keys]) if keys else np.array([])
    a = auc(P, N)
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(BOOT):
        pick = rng.choice(len(keys), len(keys), replace=True)
        p = np.concatenate([by_country[keys[i]][0] for i in pick])
        n = np.concatenate([by_country[keys[i]][1] for i in pick])
        b = auc(p, n)
        if b is not None:
            boots.append(b)
    lo, hi = (float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))) if boots else (None, None)
    return a, lo, hi, len(P), len(N)


def theatre_levels():
    """{(theatre, day): composite level} from forward/log.csv."""
    out = {}
    with open(os.path.join(ROOT, "forward", "log.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if r["composite_level"]:
                out[(r["theatre"], r["date"])] = r["composite_level"]
    return out


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="score only the first N countries (a code check, never the report)")
    ap.add_argument("--cache", default="", help="a JSON file to keep the scores in, so the report can be rewritten without rescoring")
    a = ap.parse_args(argv)
    if a.limit and a.out == OUT:
        ap.error("--limit is a code check: give --out, so the report and its first run are not overwritten")
    rows = K.load()[:a.limit] if a.limit else K.load()
    with open(WEIGHTS) as f:
        ucdp_through = dt.date.fromisoformat(json.load(f)["ucdp_through"])
    through = ucdp_through - dt.timedelta(days=AFTER)
    if a.cache and os.path.exists(a.cache):
        with open(a.cache) as f:
            scores = {k: [tuple(x) for x in v] for k, v in json.load(f).items()}
        if any(len(x) < 6 for v in scores.values() for x in v):
            sys.exit("the cache predates zc and shape: score again without it")
    else:
        with Pool(a.workers, initializer=_init) as pool:
            scores = dict(pool.map(score_country, rows, chunksize=4))
        if a.cache:
            with open(a.cache, "w") as f:
                json.dump(scores, f)
    by = {(iso, d): (s, lv, n, zc, sh) for iso, xs in scores.items() for d, s, lv, n, zc, sh in xs}
    lab = labels(rows, through)
    cont = {r["iso3"]: r["continent"] for r in rows}

    # check 1
    calm = [(iso, d) for (iso, d), v in lab.items() if v == "calm" and by[(iso, d)][0] is not None]
    n = len(calm)
    watch = sum(RANK[by[k][1]] >= 1 for k in calm)
    crit = sum(by[k][1] == "Critical" for k in calm)
    per_c = {}
    for k in calm:
        c = per_c.setdefault(cont[k[0]], [0, 0])
        c[0] += 1
        c[1] += RANK[by[k][1]] >= 1
    s_watch, s_crit = (watch / n if n else None), (crit / n if n else None)
    big = {c: v for c, v in per_c.items() if v[0] >= CONT_MIN}
    worst_c = max(big.items(), key=lambda kv: kv[1][1] / kv[1][0]) if big else None
    p1 = s_watch is not None and 0.05 <= s_watch <= 0.15
    p2 = s_crit is not None and s_crit <= 0.03
    p3 = all(v[1] / v[0] <= 0.25 for v in big.values())
    passed = p1 and p2 and p3
    no_read = sum(1 for (iso, d), v in lab.items() if v == "calm" and by[(iso, d)][0] is None)

    # check 2
    import numpy as np
    def pairs(shift):
        out = {}
        for (iso, d), v in lab.items():
            if v not in ("pos", "calm"):
                continue
            dd = (dt.date.fromisoformat(d) - dt.timedelta(days=shift)).isoformat() if shift else d
            s = by.get((iso, dd), (None,))[0]
            if s is None:
                continue
            o = out.setdefault(iso, ([], []))
            (o[0] if v == "pos" else o[1]).append(s)
        return {k: (np.array(p), np.array(c)) for k, (p, c) in out.items()}
    a_own = auc_ci(pairs(0))
    a_shift = auc_ci(pairs(SHIFT))

    # check 3
    tl = theatre_levels()
    agree = []
    gaps = []
    for t, iso in ONE_COUNTRY.items():
        same = tot = 0
        for d in wednesdays(FROM, TO):
            tlv = tl.get((t, d.isoformat()))
            cs = by.get((iso, d.isoformat()))
            if not tlv or not cs or cs[1] is None:
                continue
            tot += 1
            same += tlv == cs[1]
            gaps.append((abs(RANK[tlv] - RANK[cs[1]]), d.isoformat(), t, iso, tlv, cs[1], cs[0]))
        agree.append((t, iso, same, tot))
    gaps.sort(key=lambda g: (-g[0], g[1]))

    # the fallback (the plan's one allowed second try, only when check 1 fails)
    fb = None
    if not passed:
        fit_keys = [k for k in calm if FIT_FROM.isoformat() <= k[1] <= FIT_TO.isoformat()]
        loss, cal, got = fit_calib(fit_keys, by)
        ev_keys = [k for k in calm if EVAL_FROM.isoformat() <= k[1] <= TO.isoformat()]
        lv = levels_under(ev_keys, by, cal)
        ev_plain = {k: by[k][1] for k in ev_keys}
        n2 = len(ev_keys)
        w2 = sum(RANK[lv[k][0]] >= 1 for k in ev_keys)
        c2 = sum(lv[k][0] == "Critical" for k in ev_keys)
        pc2 = {}
        for k in ev_keys:
            c = pc2.setdefault(cont[k[0]], [0, 0])
            c[0] += 1
            c[1] += RANK[lv[k][0]] >= 1
        big2 = {c: v for c, v in pc2.items() if v[0] >= CONT_MIN}
        worst2 = max(big2.items(), key=lambda kv: kv[1][1] / kv[1][0]) if big2 else None
        sw2, sc2 = (w2 / n2 if n2 else None), (c2 / n2 if n2 else None)
        q1 = sw2 is not None and 0.05 <= sw2 <= 0.15
        q2 = sc2 is not None and sc2 <= 0.03
        q3 = all(v[1] / v[0] <= 0.25 for v in big2.values())
        plain_w = sum(RANK[v] >= 1 for v in ev_plain.values()) / n2 if n2 else None
        # check 2 under the calibration: the same labels, each day's score recomputed from its zc and shape
        need = {(iso, d) for (iso, d), v in lab.items() if v in ("pos", "calm")}
        need |= {(iso, (dt.date.fromisoformat(d) - dt.timedelta(days=SHIFT)).isoformat()) for iso, d in need}
        need = {k for k in need if k in by and by[k][3] is not None}
        cs = levels_under(sorted(need), by, cal)

        def pairs_cal(shift):
            out = {}
            for (iso, d), v in lab.items():
                if v not in ("pos", "calm"):
                    continue
                dd = (dt.date.fromisoformat(d) - dt.timedelta(days=shift)).isoformat() if shift else d
                if (iso, dd) not in cs:
                    continue
                o = out.setdefault(iso, ([], []))
                (o[0] if v == "pos" else o[1]).append(cs[(iso, dd)][1])
            return {k: (np.array(p), np.array(c)) for k, (p, c) in out.items()}
        agree_cal = []
        for t, iso in ONE_COUNTRY.items():
            ks = [(iso, d.isoformat()) for d in wednesdays(FROM, TO)
                  if tl.get((t, d.isoformat())) and (iso, d.isoformat()) in by and by[(iso, d.isoformat())][3] is not None]
            lv3 = levels_under(ks, by, cal)
            agree_cal.append((t, iso, sum(tl[(t, k[1])] == lv3[k][0] for k in ks), len(ks)))
        fb = dict(agree=agree_cal, cal=cal, loss=loss, got=got, n_fit=len(fit_keys), n=n2, sw=sw2, sc=sc2, worst=worst2, per=pc2,
                  passed=q1 and q2 and q3, tests=(q1, q2, q3), plain_w=plain_w, a=auc_ci(pairs_cal(0)), a_shift=auc_ci(pairs_cal(SHIFT)))

    today = dt.date.today().isoformat()
    L = [f"# Country readings: the checks",
         "",
         f"Written by `tools/country-lines-check.py` on {today}, on committed data, under the rules of `COUNTRY_LINES_PLAN.md`",
         "(written on 19 December 2026, before any country reading was computed) with its section of 20 December 2026: a family",
         "whose window holds one value all through (for a count, all zeros) is not live. Nothing in this report is edited by hand;",
         "rerun the tool to rewrite it. The first run, under the original live rule, is kept unchanged at the end.",
         "",
         f"Days: every Wednesday from {FROM} to {TO}, every country in `countries.csv` ({len(rows)}), each scored as the build would",
         "have scored it that day (each family from its points up to the day minus its usual delay). Equal weights, the engine's",
         "calm-world lines on each country's own shape, the join rule on `signal_tests.json` as committed.",
         "",
         f"UCDP is published through {ucdp_through}, so a day's 56 days after are known only up to {through}. Later days are neither",
         "calm nor positive here; they count again when UCDP's next months are in.",
         "",
         "## Check 1: the level means what it says (the gate)",
         "",
         f"Calm country-days with a reading: **{n:,}** ({no_read:,} calm country-days had no reading: fewer than two live domains).",
         "",
         "| Test | Result | Rule | Pass |",
         "|---|---|---|---|",
         f"| Share at Watch or above | {pct(s_watch)} ({watch:,}) | 5% to 15% | {'yes' if p1 else 'no'} |",
         f"| Share at Critical | {pct(s_crit)} ({crit:,}) | 3% or less | {'yes' if p2 else 'no'} |",
         f"| Worst continent with at least {CONT_MIN:,} calm country-days, at Watch or above | "
         + (f"{worst_c[0]}: {pct(worst_c[1][1] / worst_c[1][0])} of {worst_c[1][0]:,}" if worst_c else "none that large")
         + f" | 25% or less | {'yes' if p3 else 'no'} |",
         "",
         "By continent (calm country-days with a reading, and the share at Watch or above):",
         "",
         "| Continent | Calm country-days | At Watch or above |",
         "|---|---|---|"]
    for c in sorted(per_c):
        L.append(f"| {c} | {per_c[c][0]:,} | {pct(per_c[c][1] / per_c[c][0])} |")
    L += ["",
          f"**Check 1 {'passes' if passed else 'fails'}.** " + (
              "By the plan, the gate PR (K2b) may set `reading_active` to 1, after Anthony says so." if passed else
              "By the plan, country pages show no reading and no level. The one fallback written before the run (a pooled "
              "calibration fitted on 1 April 2024 to 31 March 2025, checked on the days after) is the next step."),
          "",
          "## Check 2: the reading before escalation weeks (reported, not a gate)",
          "",
          "AUC of the reading on country-days 1 to 30 days before an escalation week starts, against calm country-days, with a",
          f"95% interval from {BOOT} resamples of countries. The shifted control pairs each day's label with the same country's",
          "reading 365 days earlier; a reading with skill should beat it.",
          "",
          "| | AUC | 95% interval | Positive country-days | Calm country-days |",
          "|---|---|---|---|---|"]
    for name, (au, lo, hi, np_, nn) in (("Reading", a_own), ("Shifted control (365 days)", a_shift)):
        L.append(f"| {name} | {'n/a' if au is None else f'{au:.3f}'} | " + ("n/a" if lo is None else f"{lo:.3f} to {hi:.3f}")
                 + f" | {np_:,} | {nn:,} |")
    L += ["",
          "This is evidence for step 3 of the rollout (KESTREL_SPEC.md, section 16). It gives the reading no colour.",
          "",
          "A caveat for that step: `signal_tests.json`, which decides the join rule, was fitted on years that overlap these days,",
          "so this AUC is if anything optimistic.",
          "",
          "## Check 3: agreement with today's theatres (reported)",
          "",
          "The seven theatres that are one country, on the Wednesdays on which both the country reading and the theatre's live",
          "level (`forward/log.csv`, which begins on 7 October 2026) exist. They read different series, so disagreement is expected.",
          "",
          "| Theatre | Country | Same level | Days |",
          "|---|---|---|---|"]
    for t, iso, same, tot in agree:
        L.append(f"| {t} | {iso} | {pct(same / tot) if tot else 'n/a'} | {tot} |")
    differ = [g for g in gaps if g[0] > 0]
    if differ:
        L += ["", f"The {'ten ' if len(differ) >= 10 else ''}largest gaps (steps between the two levels), of {len(differ)} days on which they differ:", "",
              "| Day | Theatre | Theatre level | Country level | Country reading |", "|---|---|---|---|---|"]
        for g in differ[:10]:
            L.append(f"| {g[1]} | {g[2]} | {g[4]} | {g[5]} | {g[6]} |")
    else:
        L += ["", "The two levels are the same on every day."]
    if fb:
        mu, kap = fb["cal"]
        L += ["", "## The fallback: one pooled calibration", "",
              f"Check 1 failed, so the plan's one fallback runs. One calibration `(mu, kappa)` for `engine.thresholds`, pooled over",
              f"every country, is fitted on the calm country-days from {FIT_FROM.isoformat()} to {FIT_TO.isoformat()} ({fb['n_fit']:,} with a reading). The fit",
              "picks the pair whose shares above the Watch, Elevated and Critical lines come closest to the 10%, 5% and 1% the lines",
              "are drawn at (squared relative error; a grid in steps of 0.1, then 0.01 around the best). Check 1 then runs again on",
              f"the calm days from {EVAL_FROM.isoformat()} to {TO.isoformat()} only, which the fit never saw.", "",
              f"Fitted: **mu = {mu:+.2f}, kappa = {kap:.2f}**. On the fit days it puts {pct(fb['got'][0])} at Watch or above, {pct(fb['got'][1])} at",
              f"Elevated or above and {pct(fb['got'][2])} at Critical.", "",
              f"Check 1 again, on {fb['n']:,} calm country-days with a reading from {EVAL_FROM.isoformat()} (without the calibration, {pct(fb['plain_w'])} of these are at Watch or above):", "",
              "| Test | Result | Rule | Pass |", "|---|---|---|---|",
              f"| Share at Watch or above | {pct(fb['sw'])} | 5% to 15% | {'yes' if fb['tests'][0] else 'no'} |",
              f"| Share at Critical | {pct(fb['sc'])} | 3% or less | {'yes' if fb['tests'][1] else 'no'} |",
              (f"| Worst continent with at least 2,000 calm country-days, at Watch or above | {fb['worst'][0]}: {pct(fb['worst'][1][1] / fb['worst'][1][0])} of {fb['worst'][1][0]:,} | 25% or less | {'yes' if fb['tests'][2] else 'no'} |"
               if fb["worst"] else "| Worst continent with at least 2,000 calm country-days | none that large | 25% or less | yes |"),
              "", "| Continent | Calm country-days | At Watch or above |", "|---|---|---|"]
        for c in sorted(fb["per"]):
            v = fb["per"][c]
            L.append(f"| {c} | {v[0]:,} | {pct(v[1] / v[0])} |")
        ac, sh = fb["a"], fb["a_shift"]
        L += ["", "Check 2 with the calibration (all labelled days, as above; the calibration moves each day's score through its lines):", "",
              "| | AUC | 95% interval | Positive country-days | Calm country-days |", "|---|---|---|---|---|",
              f"| Reading, calibrated | {ac[0]:.3f} | {ac[1]:.3f} to {ac[2]:.3f} | {ac[3]:,} | {ac[4]:,} |",
              f"| Shifted control (365 days) | {sh[0]:.3f} | {sh[1]:.3f} to {sh[2]:.3f} | {sh[3]:,} | {sh[4]:,} |", ""]
        L += ["Check 3 with the calibration (the level K2b would show):", "", "| Theatre | Country | Same level | Days |", "|---|---|---|---|"]
        L += [f"| {t} | {iso} | {pct(same / tot) if tot else 'n/a'} | {tot} |" for t, iso, same, tot in fb["agree"]]
        L.append("")
        if fb["passed"]:
            L += [f"**The fallback passes check 1.** By the plan, the build uses the pooled calibration: `reading_calib` in",
                  "`country_weights.json` holds it. The reading's level still shows only when `reading_active` is 1 (K2b, Anthony's sign-off)."]
        else:
            L += ["**The fallback fails check 1 too.** By the plan, the level stays in shadow, and a dated section in",
                  "`COUNTRY_LINES_PLAN.md` says what comes next. No other threshold is tried."]
    L.append("")
    first = first_run(a.out)
    if first:
        L += [first, ""]
    with open(a.out, "w") as f:
        f.write("\n".join(L))
    if fb:
        print(f"fallback mu {fb['cal'][0]:+.2f} kappa {fb['cal'][1]:.2f}: check 1 {'PASS' if fb['passed'] else 'FAIL'}, watch+ {pct(fb['sw'])}, critical {pct(fb['sc'])}")
    print(f"check 1 {'PASS' if passed else 'FAIL'}: watch+ {pct(s_watch)}, critical {pct(s_crit)}, worst continent "
          f"{worst_c[0] + ' ' + pct(worst_c[1][1] / worst_c[1][0]) if worst_c else 'none'}; check 2 AUC {a_own[0]} vs shifted {a_shift[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
