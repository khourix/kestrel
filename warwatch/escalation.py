#!/usr/bin/env python3
"""Escalation weeks from UCDP's deaths in the country record (standard library only). docs/COUNTRY_MODEL_PLAN.md fixes the rule:

    a Monday-to-Sunday week is an escalation week for a country when its deaths in organised violence (UCDP's best estimate,
    all three kinds) are at least 25 and at least three times the median weekly deaths of the 52 weeks before it.

A week is judged only when its seven days and the 52 weeks before it are all inside UCDP's record (each day read), so the first
weeks that can qualify are in January 1990. The deaths are the record's `deaths` metric, in UCDP's own country as
countrysignals assigns it. They train the country model (validate_country.py) and are never published as its target.

    python3 warwatch/escalation.py        # rebuilds warwatch/data/escalation_weeks.csv from the record

The file is rebuilt whole on each run, so it is never edited by hand.
"""
import csv
import datetime as dt
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countrysignals as CS  # noqa: E402

OUT = os.path.join(HERE, "data", "escalation_weeks.csv")
MIN_DEATHS = 25
TIMES_MEDIAN = 3
WEEKS_BEFORE = 52
COLS = ["iso3", "week", "deaths", "median52"]


def deaths(base=None):
    """-> ({iso2: {day: deaths}}, set of days read) from the ucdp source of the country record, the build's rows and the
    backfill's merged as every other reader merges them (countrysignals.read_year)."""
    base = base or CS.root()
    live = CS._live_days(base).get("ucdp", set())
    k = CS.FIELDS["ucdp"].index("deaths")
    out, read = {}, set()
    for y in CS.years(base, "ucdp"):
        r, rows = CS.read_year(base, "ucdp", y, live)
        read |= r
        for d, by in rows.items():
            for iso, vs in by.items():
                if vs[k] != "":
                    out.setdefault(iso, {})[d] = float(vs[k])
    return out, read


def monday(day):
    d = dt.date.fromisoformat(day) if isinstance(day, str) else day
    return d - dt.timedelta(days=d.weekday())


def full_weeks(read):
    """The Mondays whose seven days were all read, oldest first."""
    days = {dt.date.fromisoformat(d) for d in read}
    out = []
    for m in sorted({monday(d) for d in days}):
        if all(m + dt.timedelta(days=i) in days for i in range(7)):
            out.append(m)
    return out


def weekly(by_day, weeks):
    """{Monday: deaths in that week} over the given weeks (a week with no row is 0: UCDP covers every country)."""
    tot = dict.fromkeys(weeks, 0.0)
    for d, v in by_day.items():
        m = monday(d)
        if m in tot:
            tot[m] += v
    return tot


def escalations(by_day, weeks):
    """[(Monday, deaths, median of the 52 weeks before)] for one country. weeks: full_weeks(read)."""
    tot = weekly(by_day, weeks)
    have = set(weeks)
    out = []
    for i, m in enumerate(weeks):
        if i < WEEKS_BEFORE or tot[m] < MIN_DEATHS:
            continue
        before = [m - dt.timedelta(weeks=j) for j in range(1, WEEKS_BEFORE + 1)]
        if not all(b in have for b in before):
            continue        # a gap in the record inside the 52 weeks: the week is not judged
        med = statistics.median(tot[b] for b in before)
        n = tot[m]
        if n >= MIN_DEATHS and n >= TIMES_MEDIAN * med:
            out.append((m, n, med))
    return out


def build(base=None, rows=None):
    """-> (rows for escalation_weeks.csv sorted by week then country, last day read). rows: the countries table."""
    import countries as K
    iso3 = {r["iso2"]: r["iso3"] for r in (rows or K.load())}
    by, read = deaths(base)
    weeks = full_weeks(read)
    out = []
    for iso, days in by.items():
        if iso not in iso3:
            continue
        for m, n, med in escalations(days, weeks):
            out.append({"iso3": iso3[iso], "week": m.isoformat(), "deaths": int(round(n)), "median52": round(med, 1)})
    out.sort(key=lambda r: (r["week"], r["iso3"]))
    return out, max(read) if read else None


def write(out, path=OUT, through=None):
    """The weeks, and beside them (<name>_through.txt) the day the record was read through, which the Record's count of levels
    before escalation weeks judges its days against (contract.country_before)."""
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    if through:
        with open(os.path.splitext(path)[0] + "_through.txt", "w") as f:
            f.write(str(through) + "\n")


def load(path=OUT):
    """-> [(iso3, Monday as date, deaths)] from the file."""
    with open(path, newline="") as f:
        return [(r["iso3"], dt.date.fromisoformat(r["week"]), float(r["deaths"])) for r in csv.DictReader(f)]


def main():
    out, last = build()
    write(out, through=last)
    n = len({r["iso3"] for r in out})
    print(f"escalation weeks: {len(out)} in {n} countries, record read through {last}")


if __name__ == "__main__":
    main()
