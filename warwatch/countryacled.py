#!/usr/bin/env python3
"""ACLED's monthly sums by country, back to 1997, in the country record (December 2026; docs/PER_COUNTRY.md, phase 4).

Why: the build's 29 ACLED theatre series ask HDX HAPI for one country's whole history at a time and stop at 200,000 rows.
HAPI gives a row for every admin area, kind and month, events or not, so Colombia has about 364,000 (1,122 municipalities,
three kinds, every month since 2018): on 19 December Venezuela's series (Venezuela and Colombia) held about half of
Colombia's events in every month, and Sudan's (from 1997) lost 1 to 13% a month. The daily fetch also ran past the 8 minutes
the build gives a host. The lake reads HAPI a month of every country at a time (lake.fetch_acled: the 14 newest months,
every day), which has no such limit. This job keeps the lake's sums and reads the older months the same way, once, so a
theatre's series can be the sum of its countries'.

What: history/country/acled/<year>.csv, written by this job only. Each month read is a block: one row per country and kind
HAPI gives for it (month,iso3,event_type,events,fatalities), then month,* (read whole). HAPI gives a row for every month a
country is covered, events or not, so a row of zeros is kept: it tells a covered month with no events from a month before
ACLED covered the country (Latin America from 2018, for one), which has no row. When a month is read again, since ACLED revises, its year's file is written anew with one block a month, so
the month under way, which changes every day, does not grow the file; should two blocks of a month ever meet (a merge), the
last wins. Only these sums are stored, never ACLED's rows or admin areas: ACLED's licence forbids republishing its data and
this repository is public.

A run first copies the months of the lake's newest acled file whose sums differ from the record's (the month under way
too, which is partial), then reads HAPI for the months before the record's oldest, newest first, back to FIRST, until
MINUTES have passed. A month takes two or three pages (about 5 s), so the 346 months before the lake's take about three
runs.

    python3 warwatch/countryacled.py [--minutes M]       # country-rotate.yml
"""
import argparse
import csv
import datetime as dt
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countrysignals as CS  # noqa: E402
import lake as L  # noqa: E402

FIRST = "1997-01"       # ACLED's first month (Africa); other regions start later, and their earlier months are read empty
MINUTES = 10            # a run starts no month past this


def folder(base=None):
    return os.path.join(base or CS.root(), "acled")


def months_before(mo, first=FIRST):
    """The months before `mo` back to `first`, newest first."""
    y, m = int(mo[:4]), int(mo[5:7])
    out = []
    while True:
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        k = f"{y}-{m:02d}"
        if k < first:
            return out
        out.append(k)


def read(base=None):
    """-> {month: {(iso3, kind): (events, fatalities)}} for the months read whole; a month's last block wins."""
    d = folder(base)
    done, pending = {}, {}
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not fn.endswith(".csv"):
            continue
        with open(os.path.join(d, fn), newline="") as f:
            for r in csv.reader(f):
                if len(r) == 2 and r[1] == "*":
                    done[r[0]] = pending.pop(r[0], {})
                elif len(r) == 5:
                    pending.setdefault(r[0], {})[(r[1], r[2])] = (int(r[3]), int(r[4]))
    return done


def save(base, rec, year):
    """Write a year's file whole from the record: one block a month, in month order (its rows, then its mark)."""
    d = folder(base)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, year + ".csv.tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        for mo in sorted(m for m in rec if m[:4] == year):
            for (iso, kind), (ev, fat) in sorted(rec[mo].items()):
                w.writerow([mo, iso, kind, ev, fat])
            w.writerow([mo, "*"])
    os.replace(tmp, os.path.join(d, year + ".csv"))


def clean(sums):
    """{(iso3, kind): [events, fatalities]} -> whole numbers (rows of zeros kept: the country was covered that month)."""
    return {k: (int(round(ev)), int(round(fat))) for k, (ev, fat) in sums.items()}


def theatre(rec, isos, kinds):
    """[(month, events)] summed over `isos` and `kinds`, for the months any of them has a row: the build's acled_* series."""
    out = {}
    for mo, sums in rec.items():
        for (iso, kind), (ev, _) in sums.items():
            if iso in isos and kind in kinds:
                out[mo] = out.get(mo, 0.0) + ev
    return sorted(out.items())


VIOLENCE = "political_violence"      # what Kestrel calls attacks: the early warning counts the same events


def monthly(rec, today, counted=None):
    """What the pages' charts of attacks a month are drawn from: {"to", "months", "by": {iso3: [attacks in each month, or None]}}, or None for
    an empty record. ACLED posts about a week late and HAPI later still, so a month's own end says nothing about how far it has been
    counted: `counted` is the day the weekly counts run to (warning's reading of the same source), and the newest month is the one that
    holds it. Without it, only the months before today's are used."""
    if not rec:
        return None
    months = sorted(m for m in rec if m <= counted[:7]) if counted else sorted(m for m in rec if m < today[:7])
    if not months:
        return None
    y, m = int(months[-1][:4]), int(months[-1][5:7])
    end = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
    isos = {iso for mo in months for iso, kind in rec[mo] if kind == VIOLENCE}
    return {"to": min(end, counted) if counted else end, "months": months,
            "by": {iso: [rec[mo][(iso, VIOLENCE)][0] if (iso, VIOLENCE) in rec[mo] else None for mo in months] for iso in isos}}


def demo_months(today):
    """Made-up attacks a month in monthly()'s shape, for every country of a theatre: four years, with a jump in the last three months of
    every fifth country, counted to nine days ago."""
    import theatres as TH
    to = dt.date.fromisoformat(today) - dt.timedelta(days=9)
    isos = sorted({c for m in TH.load()["theatres"].values() for c in m["core"]})
    first = to.year * 12 + to.month - 48
    months = [f"{(first + i) // 12}-{(first + i) % 12 + 1:02d}" for i in range(48)]
    part = to.day / 31
    by = {c: [round((5 + k % 7 * 11 + (i * (k + 3)) % 9) * (3 if k % 5 == 0 and i > 44 else 1) * (part if i == 47 else 1)) for i in range(48)] for k, c in enumerate(isos)}
    return {"to": to.isoformat(), "months": months, "by": by}


def last_months(got, isos, n):
    """{"months": attacks in each of the last n months over `isos`, oldest first, "monthsTo": the day the last one is counted to}, or {}
    where the record holds none of them. A month before ACLED covered any of them is None."""
    rows = [got["by"][i][-n:] for i in isos if i in got["by"]] if got else []
    if not rows:
        return {}
    return {"months": [None if all(v is None for v in vs) else sum(v or 0 for v in vs) for vs in zip(*rows)], "monthsTo": got["to"]}


def complete(rec, first=None):
    """True when the record runs without a gap from FIRST (or `first`) to its newest month."""
    first = first or FIRST
    if not rec or min(rec) > first:
        return False
    want = months_before(max(rec), min(rec))
    return all(m in rec for m in want)


def from_lake(payload):
    """The lake's acled file -> {month: sums} for the months it holds rows for. A month with no row at all is left out:
    HAPI had not posted it, and an empty answer must not replace sums the record has."""
    f = payload.get("fields") or []
    ix = {k: f.index(k) for k in ("month", "iso3", "event_type", "events", "fatalities")}
    by = {}
    for r in payload.get("rows") or []:
        c = by.setdefault(r[ix["month"]], {}).setdefault((r[ix["iso3"]], r[ix["event_type"]]), [0, 0])
        c[0] += float(r[ix["events"]] or 0)
        c[1] += float(r[ix["fatalities"]] or 0)
    return {mo: clean(v) for mo, v in by.items() if mo in set(payload.get("months") or by)}


def run(payload=None, get=None, base=None, minutes=MINUTES, first=FIRST, pause=0.2, clock=time.monotonic, log=print):
    """Copy the lake's months that differ, then read older months from HAPI. -> (months copied, months read from HAPI)."""
    base = base or CS.root()
    rec = read(base)
    copied = 0
    for mo, sums in sorted((from_lake(payload) if payload else {}).items()):
        if sums and rec.get(mo) != sums:
            rec[mo] = sums
            save(base, rec, mo[:4])
            copied += 1
    if not rec:
        log("acled: the record is empty and no lake file was read; nothing to go back from")
        return copied, 0
    todo = months_before(min(rec), first)
    if not todo:
        log(f"acled: {copied} months copied from the lake; the record reaches {first}")
        return copied, 0
    get = get or __import__("sources").get
    t0, n = clock(), 0
    try:
        ident = L.acled_ident(get)
        for mo in todo:
            if clock() - t0 > minutes * 60:
                break
            rec[mo] = clean(L.acled_month(get, ident, mo, pause=pause))
            save(base, rec, mo[:4])
            n += 1
    except Exception as e:      # HAPI down or answering badly: what was read is kept, the rest waits for the next run
        log(f"acled: stopped at {todo[n] if n < len(todo) else todo[-1]}: {str(e)[:160]}")
    left = len(todo) - n
    log(f"acled: {copied} months copied from the lake, {n} read from HAPI in {clock() - t0:.0f} s"
        + (f", {left} left back to {first}" if left else f"; the record reaches {first}"))
    return copied, n


def lake_payload(repo=None):
    """The lake's newest acled file, or None when there is none."""
    import countrydata as D
    row = D.latest(L._manifests()).get("acled")
    if not row:
        return None
    return D.fetch(row, repo or os.environ.get("GITHUB_REPOSITORY", "khourix/warwatch"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=MINUTES)
    a = ap.parse_args()
    os.makedirs(folder(), exist_ok=True)      # the job commits this folder by name, and git refuses a missing one
    try:
        payload = lake_payload()
    except Exception as e:
        print("acled: the lake's file could not be read:", str(e)[:160], flush=True)
        payload = None
    run(payload, minutes=a.minutes)


if __name__ == "__main__":
    main()
