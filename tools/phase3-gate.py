#!/usr/bin/env python3
"""The phase 3 gate (docs/PER_COUNTRY.md): every worldwide family has a country record, and a theatre's members added up
track the theatre series the model reads today. Standard library only; reads the repository, writes one report.

    python3 tools/phase3-gate.py [--out docs/PHASE3_GATE.md]

The test, written down before it was first run (16 December 2026), with the one change made after that run:

  * Members and weights are warwatch/data/theatres.json's (sum_weights). The member sum is the weighted sum of the members' country
    values (a share is the members' mean weighted by its denominator times their weight). The first run used the weights
    THEATRES.md gave then: core 1, party 1, spillover 0.5. That run showed a party's whole country swamping the sums, and
    Anthony decided on 16 December that a theatre adds up its core members only (core 1, party 0, spillover 0); parties
    and neighbours count through their own country's chance (chance_weights). The gate now decides on the file's weights. Because that
    choice was made after seeing the data, the sum with the earlier weights stays in the report beside it.
  * A daily family tracks a theatre when the Pearson correlation of 7-day means of the member sum and of the theatre series
    is 0.5 or more, over at least 8 weeks that both hold in the last 365 days. A monthly family (UCDP, ACLED) tracks when the
    correlation of monthly means per day is 0.5 or more over at least 12 months both hold, back to 2018.
  * A family passes when it tracks in at least three quarters of the theatres where both sides hold enough data. A family
    with too little country data yet is "waiting", not failed; one with no country record at all fails the first half.
  * The sum with the earlier weights does not decide anything. Nor does the rank correlation, added after the first run to
    show where one wild month drives Pearson's r.
"""
import argparse
import calendar
import csv
import datetime as dt
import json
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import countries as K  # noqa: E402
import countrysignals as CS  # noqa: E402

R_MIN, WEEKS_MIN, MONTHS_MIN, SHARE_PASS = 0.5, 8, 12, 0.75
# the weights THEATRES.md gave until 16 December 2026, kept in the report for the record
EARLIER = {"core": 1.0, "party": 1.0, "spillover": 0.5}

# family: (country metric, theatre series pattern, kind, the country record's source, its denominator for a share)
FAMILIES = {
    "Threats and shows of force (GDELT)": ("news_preforce", "gdelt_preforce_{}", "daily", "gdelt", None),
    "Fire detections (NASA FIRMS)": ("fires", "firms_{}", "daily", "firms_n20", None),
    "Port calls (IMF PortWatch)": ("port_calls", "ports_{}", "daily", "portwatch", None),
    "Military aircraft (adsb.lol)": ("air_mil", "adsb_{}_mil", "daily", "adsb", None),
    "Airspace warnings (FAA NOTAMs)": ("airspace_warn", "notam_{}", "daily", "notam", None),
    "Bad GPS share (GPSJam)": ("air_badgps", "gpsjam_{}", "daily", "gpsjam", "air_aircraft"),
    "Web interference share (OONI)": ("net_blocked", "ooni_{}", "daily", "ooni", "net_tests"),
    "Deaths in organised violence (UCDP)": ("deaths", "ucdp_deaths_{}", "monthly", "ucdp", None),
}
# families of the plan's class B (PER_COUNTRY.md) -> where their country record lives
RECORDS = {
    "Air": "countrysignals adsb (military aircraft), gpsjam (aircraft heard, bad GPS)",
    "Events": "countrysignals gdelt, gdelt_tr",
    "Airspace": "countrysignals notam, gpsjam",
    "Satellite": "countrysignals firms_n20, firms_n21",
    "Conflict events, Unrest": "countrysignals ucdp; lake acled (country outlook)",
    "Ports": "countrysignals portwatch",
    "Expert": "CrisisWatch lists (country outlook)",
    "Censorship": "countrysignals ooni",
}


def pearson(a, b):
    if len(a) < 3:
        return None
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va == 0 or vb == 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def spearman(a, b):
    """Rank correlation, shown beside the test's Pearson r: one wild month (UCDP dates a long event at its start) moves it
    little. It does not decide anything."""
    return pearson(ranks(a), ranks(b)) if len(a) >= 3 else None


def theatre_series(sid):
    """history/cache/<id>.csv or history/<id>.csv -> {day or month: value}; a series with stamps keeps each day's last."""
    out = {}
    for p in (os.path.join(ROOT, "warwatch", "history", "cache", sid + ".csv"), os.path.join(ROOT, "warwatch", "history", sid + ".csv")):
        if not os.path.exists(p):
            continue
        with open(p, newline="") as f:
            for r in csv.reader(f):
                if len(r) < 2:
                    continue
                try:
                    out[r[0][:10]] = float(r[1])
                except ValueError:
                    continue
        if out:
            return out
    return out


def weekly(by_day, days):
    acc = {}
    for d in days:
        if d in by_day:
            x = dt.date.fromisoformat(d)
            acc.setdefault((x - dt.timedelta(days=x.weekday())).isoformat(), []).append(by_day[d])
    return {k: statistics.fmean(v) for k, v in acc.items() if len(v) >= 4}


def weighted(m, iso2, weights):
    """[(iso2, weight)] of a theatre's members with a weight above 0."""
    return [(iso2[c], weights[role]) for role in ("core", "party", "spillover") for c in m.get(role, [])
            if c in iso2 and weights.get(role, 0) > 0]


def member_daily(vals, read, metric, denom, members):
    """{day: weighted member sum (a count) or weighted mean (a share)} over the days the record read."""
    out = {}
    per = {iso: dict(CS.series(vals, read, metric, iso)) for iso, _ in members}
    wts = {iso: dict(CS.series(vals, read, denom, iso)) for iso, _ in members} if denom else None
    days = sorted(set().union(*[set(v) for v in per.values()])) if per else []
    for d in days:
        if denom:
            num = sum(w * per[iso][d] * wts[iso].get(d, 0) for iso, w in members if d in per[iso])
            den = sum(w * wts[iso].get(d, 0) for iso, w in members if d in per[iso])
            if den:
                out[d] = num / den
        else:
            out[d] = sum(w * per[iso].get(d, 0.0) for iso, w in members)
    return out


def member_monthly(long, metric, members):
    m = (long.get(metric) or {})
    months = m.get("months") or []
    by = {iso: dict((k, v) for k, v in (m.get("by") or {}).get(iso, [])) for iso, _ in members}
    return {mo: sum(w * by[iso].get(mo, 0.0) for iso, w in members) for mo in months}


def per_day(by_month):
    out = {}
    for mo, v in by_month.items():
        y, m = int(mo[:4]), int(mo[5:7])
        out[mo] = v / calendar.monthrange(y, m)[1]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "PHASE3_GATE.md"))
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    rows = K.load()
    iso2 = {r["iso3"]: r["iso2"] for r in rows}
    spec = json.load(open(os.path.join(ROOT, "warwatch", "data", "theatres.json")))
    weights = spec["sum_weights"]
    weight_text = ", ".join(f"{role} {weights.get(role, 0):g}" for role in ("core", "party", "spillover"))
    vals, read = CS.load(None, now, days=366)
    long, _span = CS.monthly()
    cut = (now.date() - dt.timedelta(days=365)).isoformat()
    lines = [f"# Phase 3 gate, {now:%d %B %Y}", "",
             "Written by `tools/phase3-gate.py`; the test is in its docstring, written down before the first run. A theatre's "
             f"members added up with the sum weights in warwatch/data/theatres.json ({weight_text}), against the theatre series "
             f"the model reads today: Pearson r of 7-day means over the last 365 days (monthly means per day back to 2018 for "
             f"UCDP), tracking at r >= {R_MIN}; a family passes when it tracks in {SHARE_PASS:.0%} of the theatres with enough "
             "data on both sides.", "",
             "The first run, on 16 December, added members up as THEATRES.md said then: core and party 1, spillover 0.5. "
             "Only the news family passed; a party's whole country swamped the sums (the United States in Iran's, Russia in "
             "Ukraine's, China in the South China Sea's). Anthony then decided that a theatre adds up its core members only, "
             "and parties and neighbours count through their own country's chance. That choice was made after seeing the "
             "data, so the sum with the earlier weights stays beside each result. It and the rank correlation decide "
             "nothing.", "",
             "## Every family has a country record", "", "| Family | Country record |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in RECORDS.items()]
    lines += ["", "## Theatre sums against the theatre series", ""]
    summary = []
    for fam, (metric, pattern, kind, source, denom) in FAMILIES.items():
        body, tracked, judged, waiting, before_ok = [], 0, 0, 0, 0
        for th, m in spec["theatres"].items():
            members, before = weighted(m, iso2, weights), weighted(m, iso2, EARLIER)
            old = theatre_series(pattern.format(th))
            if not old:
                continue
            if kind == "daily":
                days = [d for d in (read.get(source) or []) if d >= cut]
                allm, bm = member_daily(vals, read, metric, denom, members), member_daily(vals, read, metric, denom, before)
                wo, wa, wb = weekly(old, days), weekly(allm, days), weekly(bm, days)
                keys = sorted(set(wo) & set(wa))
                need, have = WEEKS_MIN, len(keys)
                r = pearson([wa[k] for k in keys], [wo[k] for k in keys]) if have >= need else None
                rs = spearman([wa[k] for k in keys], [wo[k] for k in keys]) if have >= need else None
                kb = sorted(set(wo) & set(wb))
                rb = pearson([wb[k] for k in kb], [wo[k] for k in kb]) if len(kb) >= need else None
                ratio = statistics.median([wa[k] / wo[k] for k in keys if wo[k]]) if keys and any(wo[k] for k in keys) else None
            else:
                mo_old = per_day({k[:7]: v for k, v in old.items() if k[:7] >= "2018-01"})
                mo_all, mo_before = member_monthly(long, metric, members), member_monthly(long, metric, before)
                keys = sorted(k for k in set(mo_old) & set(mo_all) if k >= "2018-01" and k < now.strftime("%Y-%m"))
                need, have = MONTHS_MIN, len(keys)
                r = pearson([mo_all[k] for k in keys], [mo_old[k] for k in keys]) if have >= need else None
                rs = spearman([mo_all[k] for k in keys], [mo_old[k] for k in keys]) if have >= need else None
                rb = pearson([mo_before[k] for k in keys], [mo_old[k] for k in keys]) if have >= need else None
                ratio = statistics.median([mo_all[k] / mo_old[k] for k in keys if mo_old[k]]) if any(mo_old[k] for k in keys) else None
            if have < need:
                waiting += 1
                body.append(f"| {th} | waiting: {have} of {need} {'weeks' if kind == 'daily' else 'months'} | | | | |")
                continue
            if r is None:
                waiting += 1
                body.append(f"| {th} | no variation on one side ({have} {'weeks' if kind == 'daily' else 'months'}) | | | | |")
                continue
            judged += 1
            ok = r >= R_MIN
            tracked += ok
            before_ok += rb is not None and rb >= R_MIN
            body.append(f"| {th} | {'tracks' if ok else 'does not track'} | {r:.2f} | {'' if rb is None else f'{rb:.2f}'} | "
                        f"{'' if rs is None else f'{rs:.2f}'} | {'' if ratio is None else f'{ratio:.2g}'} |")
        if judged == 0:
            verdict = "waiting for data"
        else:
            verdict = "passes" if tracked >= SHARE_PASS * judged else "does not pass"
        summary.append(f"| {fam} | {verdict} | {tracked} of {judged} | {before_ok} of {judged} | {waiting} |")
        lines += [f"### {fam}: {verdict}", "", f"Country metric `{metric}`, theatre series `{pattern.format('<theatre>')}`.", "",
                  "| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |",
                  "|---|---|---:|---:|---:|---:|"]
        lines += body + [""]
    lines[lines.index("## Theatre sums against the theatre series") + 2:lines.index("## Theatre sums against the theatre series") + 2] = [
        "| Family | Verdict | Theatres that track | With the earlier weights | Waiting |", "|---|---|---:|---:|---:|"] + summary + [""]
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print("\n".join(summary))


if __name__ == "__main__":
    main()
