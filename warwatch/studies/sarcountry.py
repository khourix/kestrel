#!/usr/bin/env python3
"""Copernicus per country (docs/COPERNICUS_COUNTRY_PLAN.md): radar vessel presence in each country's own waters
against that country's own events, and the base watch re-scored with a publication lag.

    python3 warwatch/studies/sarcountry.py fetch     # GFW_TOKEN in the environment; writes backfill/data/country_sar/<ISO2>.csv
    python3 warwatch/studies/sarcountry.py score     # -> docs/COPERNICUS_COUNTRY.md, backtest/sarcountry.csv
    python3 warwatch/studies/sarcountry.py baselag   # base watch at lags of 0 to 4 days (printed, and kept for score)

Changes nothing the live page reads.
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
ROOT = os.path.dirname(PKG)
sys.path.insert(0, PKG)
sys.path.insert(0, os.path.join(ROOT, "backfill"))

EVENTS = os.path.join(PKG, "data", "events.csv")
WHERE = os.path.join(PKG, "data", "event_countries.csv")
COUNTRIES = os.path.join(PKG, "data", "countries.csv")
SAR_DIR = os.path.join(ROOT, "backfill", "data", "country_sar")
OUT = os.path.join(ROOT, "docs", "COPERNICUS_COUNTRY.md")
CSV_OUT = os.path.join(ROOT, "backtest", "sarcountry.csv")
BASELAG = os.path.join(ROOT, "backtest", "baselag.csv")
GFW_REPORT = "https://gateway.api.globalfishingwatch.org/v3/4wings/report"
GFW_EEZ = "https://gateway.api.globalfishingwatch.org/v3/datasets/public-eez-areas/context-layers"
DATASET = "public-global-sar-presence:latest"
FIRST = dt.date(2017, 1, 1)
DAY0 = dt.date(2018, 1, 1)
DELAY = 4                 # GFW posts about four days late
LEAD, AFTER = 30, 30
ZMIN, MIN_POS, MIN_CALM = 2.0, 20, 100
THEATRE_REF = "AUC 0.526 (0.510 to 0.592), NSR 0.58 (docs/BACKTEST_FASTFEEDS.md)"


def where():
    """[(date, set of ISO2)] for every event, from event_countries.csv."""
    with open(WHERE, newline="", encoding="utf-8") as f:
        return [(dt.date.fromisoformat(r["date"]), set(r["where"].split(";"))) for r in csv.DictReader(f)]


def iso3to2():
    with open(COUNTRIES, newline="", encoding="utf-8") as f:
        return {r["iso3"]: r["iso2"] for r in csv.DictReader(f)}


# ---------------------------------------------------------------- fetch
def fetch(token):
    import common as K
    hdr = {"Authorization": "Bearer " + token}
    want = sorted({c for _, cs in where() for c in cs})
    eez = K.get(GFW_EEZ, headers=hdr, timeout=120)
    to2 = iso3to2()
    zones = {}
    for z in eez if isinstance(eez, list) else eez.get("entries", eez.get("data", [])):
        c = to2.get(z.get("iso3") or "")
        if c in want and z.get("id") is not None:
            zones.setdefault(c, []).append(int(z["id"]))
    K.log("countries wanted", len(want), "with a zone", len(zones), "without", sorted(set(want) - set(zones)))
    os.makedirs(SAR_DIR, exist_ok=True)
    end = K.YDAY
    for c in sorted(zones):
        path = os.path.join(SAR_DIR, c + ".csv")
        have = K.read_csv(path) if os.path.exists(path) else {}
        for zid in zones[c]:
            done = os.path.join(SAR_DIR, f".{c}_{zid}.json")
            part = json.load(open(done)) if os.path.exists(done) else {}
            d = dt.date.fromisoformat(max(part)) + dt.timedelta(days=1) if part else FIRST
            while d <= end:
                e = min(d + dt.timedelta(days=89), end)
                q = urllib.parse.urlencode({"spatial-resolution": "LOW", "temporal-resolution": "DAILY", "group-by": "FLAG",
                                            "datasets[0]": DATASET, "date-range": f"{d.isoformat()},{e.isoformat()}", "format": "JSON"})
                body = {"region": {"dataset": "public-eez-areas", "id": zid}}
                for i in range(40):
                    try:
                        p = K.get(GFW_REPORT + "?" + q, data=body, headers=hdr, timeout=300, retries=2, wait=20)
                        break
                    except RuntimeError as ex:
                        if "429" not in str(ex):
                            raise
                        time.sleep(70)
                by = {}
                for ent in p.get("entries", []):
                    for rows in ent.values():
                        for x in rows:
                            by[x["date"]] = by.get(x["date"], 0.0) + float(x.get("detections") or 0)
                for x in K.days(d, e):
                    part[x.isoformat()] = by.get(x.isoformat(), 0.0)
                json.dump(part, open(done, "w"))
                K.log(c, zid, d, e, len(by), "days with detections")
                d = e + dt.timedelta(days=1)
        tot = {}
        for zid in zones[c]:
            for k, v in json.load(open(os.path.join(SAR_DIR, f".{c}_{zid}.json"))).items():
                tot[k] = tot.get(k, 0.0) + v
        have.update(tot)
        K.write_csv(path, have)


# ---------------------------------------------------------------- score
def zscores(pts):
    """{day: z} point in time, as fastfeeds._job, with DELAY days of publication delay."""
    import bisect
    import stats
    import validate as V
    avail = [(dt.date.fromisoformat(d) + dt.timedelta(days=DELAY)).toordinal() for d, _ in pts]
    z = {}
    d = max(dt.date.fromisoformat(pts[0][0]) + dt.timedelta(days=60), DAY0)
    end = dt.date.fromisoformat(pts[-1][0]) + dt.timedelta(days=DELAY)
    while d <= end:
        cut = bisect.bisect_right(avail, d.toordinal())
        w = pts[max(0, cut - V.KEEP):cut]
        if w:
            r = stats.score_series(w, "daily")
            if r is not None:
                z[d] = r["z"]
        d += dt.timedelta(days=1)
    return z


def labels(country, days, evs):
    """{day: 1 positive, 0 calm} (days in the aftermath left out), and {day: event date} for positives."""
    mine = sorted(d for d, cs in evs if country in cs)
    lab, ev_of = {}, {}
    for d in days:
        if any(0 <= (d - e).days < AFTER for e in mine):
            continue
        nxt = [e for e in mine if 1 <= (e - d).days <= LEAD]
        lab[d] = 1 if nxt else 0
        if nxt:
            ev_of[d] = nxt[0]
    return lab, ev_of


def score():
    import numpy as np
    import pandas as pd
    import validate as V
    evs = where()
    rows, per = [], {}
    hit_ev, n_ev, fa_n, fa_k = set(), set(), 0, 0
    for fn in sorted(os.listdir(SAR_DIR)):
        if not fn.endswith(".csv"):
            continue
        c = fn[:-4]
        with open(os.path.join(SAR_DIR, fn)) as f:
            pts = sorted((a, float(b)) for a, b in csv.reader(f) if a[:2] == "20")
        if len(pts) < 400:
            continue
        z = zscores(pts)
        days = sorted(z)
        lab, ev_of = labels(c, days, evs)
        ev_ = pd.Series({d: min(max(-z[d], 0.0), 5.0) for d in days})
        rmax = ev_.rolling(30, min_periods=15).max()
        dd = [d for d in days if d in lab]
        y = np.array([lab[d] for d in dd])
        s = np.array([ev_[d] for d in dd])
        rec = dict(country=c, pos_days=int(y.sum()), calm_days=int((y == 0).sum()), auc=float("nan"),
                   events=len({ev_of[d] for d in dd if y[dd.index(d)] == 1}))
        for e in {ev_of[d] for d in dd if lab[d] == 1}:
            n_ev.add((c, e))
            last = max(d for d in dd if lab[d] == 1 and ev_of[d] == e)
            if rmax.get(last, 0) >= ZMIN:
                hit_ev.add((c, e))
        calm = [d for d in dd if lab[d] == 0 and rmax.get(d) == rmax.get(d)]
        fa_n += len(calm)
        fa_k += sum(rmax[d] >= ZMIN for d in calm)
        if y.sum() >= MIN_POS and (y == 0).sum() >= MIN_CALM:
            rec["auc"] = float(V.auc(y, s))
            per[c] = (y, s, [d.year for d in dd], dd)
        rows.append(rec)
    if not per:
        raise SystemExit("no country has enough positive days: run fetch first")
    w = [per[c][0].sum() for c in per]
    auc = float(np.average([V.auc(per[c][0], per[c][1]) for c in per], weights=w))
    yy, sc, cl = [], [], []
    for c, (y, s, yrs, _) in per.items():
        yy += list(y)
        sc += list(pd.Series(s).rank(pct=True).values)
        cl += [f"{c}{Y}" for Y in yrs]
    lo, hi = V.cluster_boot_auc(np.array(yy), np.array(sc), np.array(cl), B_=300)
    hr = len(hit_ev) / len(n_ev) if n_ev else float("nan")
    fr = fa_k / fa_n if fa_n else float("nan")
    nsr = fr / hr if hr else float("inf")
    ok = bool(lo > 0.5 and nsr < 1)
    # check, not part of the rule: 2024 on
    yy2, sc2, w2, a2 = [], [], [], []
    for c, (y, s, yrs, dd) in per.items():
        m = np.array([d.year >= 2024 for d in dd])
        if y[m].sum() >= MIN_POS and (y[m] == 0).sum() >= MIN_CALM:
            a2.append(V.auc(y[m], s[m]))
            w2.append(y[m].sum())
    recent = float(np.average(a2, weights=w2)) if a2 else float("nan")
    pd.DataFrame(rows).to_csv(CSV_OUT, index=False)
    write(dict(auc=auc, lo=float(lo), hi=float(hi), hit=hr, fa=fr, nsr=nsr, ok=ok, recent=recent, n_recent=len(a2),
               n_ev=len(n_ev), n_hit=len(hit_ev), countries=len(per),
               missing=sorted({c for _, cs in evs for c in cs} - {f[:-4] for f in os.listdir(SAR_DIR) if f.endswith('.csv')})), rows)
    print(f"{'PASS' if ok else 'FAIL'}: AUC {auc:.3f} ({lo:.3f} to {hi:.3f}), hit {hr:.1%}, false alarm {fr:.1%}, NSR {nsr:.2f}")


# ---------------------------------------------------------------- base watch with a lag
def baselag(lags=(0, 1, 2, 3, 4)):
    import basestudy as S
    import basewatch as B
    rows = S.load_scenes()
    sites = B.load_bases()
    out = []
    keep = S.site_passes
    try:
        for part in (None, "ground"):
            base = keep(rows, sites, part)
            for lag in lags:
                S.site_passes = lambda r, s, p=None, _b=base, _l=lag: {k: ([d + dt.timedelta(_l) for d in v[0]], v[1])
                                                                        for k, v in _b.items()}
                r = S.study(rows=rows, sites=sites, write=False, part=part)
                out.append(dict(part=part or "aircraft and ships", lag=lag, hit=r["hit"], events=r["n_ev"], calm_fired=r["calm_fired"],
                                calm=r["n_calm"], calm_rate=round(r["calm_rate"], 3), p=round(r["p"], 4), passes=r["pass"]))
                print(out[-1])
    finally:
        S.site_passes = keep
    with open(BASELAG, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(out[0]))
        wr.writeheader()
        wr.writerows(out)
    return out


def write(r, rows):
    L = ["# Copernicus per country: result", "",
         f"Written by `warwatch/studies/sarcountry.py` on {dt.date.today()} to the plan fixed before the data was read "
         "([COPERNICUS_COUNTRY_PLAN.md](COPERNICUS_COUNTRY_PLAN.md)).", "",
         "## Radar vessel presence in each country's own waters", "",
         f"**Verdict: {'PASS' if r['ok'] else 'FAIL'}.** Within-country AUC {r['auc']:.3f} (95% interval {r['lo']:.3f} to "
         f"{r['hi']:.3f}) over {r['countries']} countries; the vessel count had dropped to z -2 or lower in the 30 days before "
         f"{r['n_hit']} of {r['n_ev']} events ({r['hit']:.0%}) against {r['fa']:.0%} of calm days, NSR {r['nsr']:.2f}. "
         f"The rule needs the interval above 0.5 and NSR below 1. At theatre level: {THEATRE_REF}.", "",
         f"Countries with events but no zone series (no coast, or no ISO3 in GFW's zone list): {', '.join(r['missing']) or 'none'}.", "",
         f"Check, not part of the rule: 2024 on, within-country AUC {r['recent']:.3f} over {r['n_recent']} countries.", "",
         "| Country | Events | Positive days | Calm days | AUC |", "|---|---:|---:|---:|---:|"]
    for x in sorted(rows, key=lambda x: -x["pos_days"]):
        a = "n/a" if x["auc"] != x["auc"] else f"{x['auc']:.3f}"
        L.append(f"| {x['country']} | {x['events']} | {x['pos_days']} | {x['calm_days']} | {a} |")
    if os.path.exists(BASELAG):
        L += ["", "## Base watch with a publication lag (recorded, read before the plan)", "",
              "Each Sentinel-1 pass counted from N days after it was taken; rule and windows as in the base watch study.", "",
              "| Part | Lag (days) | Events fired | Calm fired | Calm rate | p | Passes |", "|---|---:|---:|---:|---:|---:|---|"]
        with open(BASELAG, newline="") as f:
            for x in csv.DictReader(f):
                L.append(f"| {x['part']} | {x['lag']} | {x['hit']} / {x['events']} | {x['calm_fired']} / {x['calm']} | {x['calm_rate']} | "
                         f"{x['p']} | {'yes' if x['passes'] == 'True' else 'no'} |")
    L += ["", "Contains modified Copernicus Sentinel data (Sentinel-1, via Global Fishing Watch and Microsoft Planetary Computer)."]
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "score"
    if cmd == "fetch":
        tok = os.environ.get("GFW_TOKEN")
        if not tok:
            raise SystemExit("GFW_TOKEN is not set")
        fetch(tok)
    elif cmd == "baselag":
        baselag()
    else:
        score()
