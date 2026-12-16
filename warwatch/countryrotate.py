#!/usr/bin/env python3
"""Feeds that answer one country at a time, read on their own job (country-rotate.yml) inside a fixed budget of calls, so the
build never waits on them (December 2026; docs/PER_COUNTRY.md, phase 4).

IODA, Georgia Tech's internet outage detection (no key). For every country, one call covers a window of up to IODA_WINDOW
days and returns all of IODA's signals for it; the daily means of two of them go to the country record
(history/country/backfill/ioda/, written by this job only):

  net_bgp    IPv4 /24 blocks that global routing (BGP) can reach: a national blackout shows as a sharp fall within minutes
  net_ping   /24 blocks that answer IODA's active probing: it also sees power cuts and access networks failing

A run takes the newest days the record lacks, from yesterday back to IODA_FIRST, a window of consecutive days at a time, and
reads every country for that window, as long as a whole window still fits in IODA_BUDGET calls and IODA_MINUTES. So the
first window of a day brings the record up to yesterday (about 250 calls), and what is left of the budget goes back, until
the record reaches IODA_FIRST (about five days at two runs a day); then a run reads yesterday only. Should IODA refuse the call for every signal,
the run asks for routing and probing one at a time (about 500 calls a window). A window where
more than IODA_FAIL_SHARE of the countries failed is not written, so IODA being down never marks days read; a country
that failed alone has no value for those days. A day's rows are written whole, then the day is marked read.

Until 16 December 2026 the build asked IODA for 15 theatre countries itself, 150 days a series in 60-day pieces, and a slow
IODA held up every build (13 December). The build's ioda_* series now read this record (catalog._ioda) and keep their own
cached history for days it does not have; this job stamps them fetched (store.ok_stamp) when the record reaches yesterday.

Cloudflare Radar by location (CLOUDFLARE_API_TOKEN), on a rotation: the countries whose rows are oldest, two calls each
(web traffic and network flows over the last RADAR_DAYS days), RADAR_BUDGET calls a run; the days newer than a country's
last row go to history/country/backfill/radar/. Radar scales each answer to its own largest value, so a day is stored as
its ratio to the answer's median day (1 is usual), which compares across answers. root()/rotation/radar.csv keeps the day
each country was last asked, so a country Radar has nothing for waits its turn instead of being asked every run.

Google News (RSS search, no key), on a rotation: one search a country and a day for headlines naming the country with
words of force or crisis, yesterday first, then the days of the last week not yet read, GNEWS_BUDGET searches a run;
history/country/backfill/gnews/. A search returns at most 100 headlines.

A rotation reads a country at a time, so its lines are readings: a day not read has no value, never a zero.

    python3 warwatch/countryrotate.py ioda|radar|gnews [--budget N] [--minutes M]
"""
import argparse
import datetime as dt
import os
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countrysignals as CS  # noqa: E402
import store  # noqa: E402

IODA_API = "https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/"
IODA_SIGNALS = {"bgp": "net_bgp", "ping-slash24": "net_ping"}   # IODA's datasource -> the record's metric
IODA_FIRST = "2024-01-01"    # how far back the record goes: two years, for the usual and for the phase 3 gate
IODA_WINDOW = 60             # days a call covers; IODA refuses much longer ranges
IODA_BUDGET = 600            # calls a run: a window for every country, even when each signal has to be asked on its own
IODA_MINUTES = 50            # a run stops before a window that would start past this
IODA_FAIL_SHARE = 0.1        # more countries than this failing in a window means IODA is down: the window is not written
IODA_PAUSE = 0.3             # seconds between calls
IODA_TIMEOUT = 90            # seconds a call may take


def ioda_parse(payload, first, last):
    """IODA's answer for one country -> {datasource: {day: mean}} for the days first..last (ISO dates, both kept). Each signal
    is a run of values from `from`, one every `step` seconds; a missing value (None) is skipped."""
    out = {}
    for group in payload.get("data") or []:
        for s in group if isinstance(group, list) else [group]:
            src, step, t0, vals = s.get("datasource"), s.get("step"), s.get("from"), s.get("values") or []
            if src not in IODA_SIGNALS or not step or t0 is None:
                continue
            by = {}
            for i, v in enumerate(vals):
                if v is None:
                    continue
                d = dt.datetime.fromtimestamp(t0 + i * step, dt.timezone.utc).date().isoformat()
                if first <= d <= last:
                    by.setdefault(d, []).append(float(v))
            out[src] = {d: sum(v) / len(v) for d, v in by.items()}
    return out


def ioda_window(get, cc, first, last, pause=IODA_PAUSE, mode=None):
    """-> ({datasource: {day: mean}}, calls) for one country over first..last. One call asks for every signal; a signal it
    did not return is asked for on its own. If the call for every signal fails but the signals asked one by one answer,
    mode["each"] is set and the run's later countries are asked one signal at a time."""
    mode = {} if mode is None else mode
    a = int(dt.datetime.fromisoformat(first).replace(tzinfo=dt.timezone.utc).timestamp())
    b = int((dt.datetime.fromisoformat(last) + dt.timedelta(days=1)).replace(tzinfo=dt.timezone.utc).timestamp())
    q = {"from": a, "until": b}
    got, calls, whole = {}, 0, None
    if not mode.get("each"):
        calls += 1
        try:
            got = ioda_parse(get(IODA_API + cc + "?" + urllib.parse.urlencode(q)), first, last)
        except Exception as e:
            whole = e
    for src in IODA_SIGNALS:
        if src not in got:
            time.sleep(pause)
            calls += 1
            got.update(ioda_parse(get(IODA_API + cc + "?" + urllib.parse.urlencode(dict(q, datasource=src))), first, last))
    if whole is not None:
        mode["each"] = True
    return got, calls


def todo_window(done, yesterday, first=None, window=None):
    """The newest days not in done, from yesterday back to first (IODA_FIRST), consecutive and at most `window` (IODA_WINDOW)
    of them, oldest first."""
    first, window = first or IODA_FIRST, window or IODA_WINDOW
    out = []
    d = dt.date.fromisoformat(yesterday)
    stop = dt.date.fromisoformat(first)
    while d >= stop and len(out) < window:
        k = d.isoformat()
        if k in done:
            if out:
                break
        else:
            out.append(k)
        d -= dt.timedelta(days=1)
    return sorted(out)


def theatre_ids():
    """The build's series that read this record: {series id: (iso2, metric)}."""
    import catalog
    return {f"ioda_{k}_{th}": (cc, m) for th, cc in catalog.IODA.items() for k, m in (("bgp", "net_bgp"), ("ping", "net_ping"))}


def ioda(rows, get=None, now=None, base=None, budget=IODA_BUDGET, minutes=IODA_MINUTES, pause=IODA_PAUSE, stamp=None):
    """Read windows of every country into the record until the budget or the time runs out. -> (days written, calls)."""
    import sources as S
    get = get or (lambda url: S.get(url, retries=2, timeout=IODA_TIMEOUT))
    now = now or dt.datetime.now(dt.timezone.utc)
    base = base or CS.root()
    yesterday = (now.date() - dt.timedelta(days=1)).isoformat()
    codes = sorted({r["iso2"] for r in rows if r.get("iso2")})
    t0, calls, written, mode = time.monotonic(), 0, [], {}
    while True:
        days = todo_window(CS.backfilled(base, "ioda"), yesterday)
        if not days:
            break
        per = len(IODA_SIGNALS) if mode.get("each") else 1
        if calls + per * len(codes) > budget or time.monotonic() - t0 > minutes * 60:
            print(f"ioda: stopped before {days[0]}..{days[-1]}, {calls} calls spent", flush=True)
            break
        vals, failed = {m: {} for m in IODA_SIGNALS.values()}, []
        for cc in codes:
            try:
                got, n = S.bounded(lambda: ioda_window(get, cc, days[0], days[-1], pause, mode), 3 * IODA_TIMEOUT)
                calls += n
            except (Exception, S.TooLong) as e:
                calls += 1
                failed.append(cc)
                print(f"ioda: {cc} failed: {str(e)[:120]}", flush=True)
                if len(failed) > IODA_FAIL_SHARE * len(codes):
                    break
                continue
            for src, by in got.items():
                for d, v in by.items():
                    vals[IODA_SIGNALS[src]].setdefault(d, {})[cc] = v
            time.sleep(pause)
        if len(failed) > IODA_FAIL_SHARE * len(codes):
            print(f"ioda: {len(failed)} countries failed for {days[0]}..{days[-1]}; IODA looks down, nothing written", flush=True)
            break
        for d in days:
            CS.append_backfill(base, "ioda", d, {m: by.get(d, {}) for m, by in vals.items()})
        written += days
        print(f"ioda: {days[0]}..{days[-1]} written, {len(codes) - len(failed)} countries ({', '.join(failed) or 'none'} failed), "
              f"{calls} calls so far", flush=True)
    if yesterday in CS.backfilled(base, "ioda"):
        for sid in (stamp if stamp is not None else theatre_ids()):
            store.ok_stamp(sid, now)
    return written, calls


# ---- Cloudflare Radar by location (CLOUDFLARE_API_TOKEN) ----------------------------------------------------------------
RADAR_API = "https://api.cloudflare.com/client/v4/radar/"
RADAR_PATHS = {"web_traffic": "http/timeseries", "net_flows": "netflows/timeseries"}
RADAR_DAYS = 28              # a call's window; Radar refuses daily buckets over much longer ranges
RADAR_BUDGET = 300           # calls a run: two a country, so 150 countries; every country about every 1.7 runs
RADAR_SCALED = ("MIN0_MAX", "MIN_MAX", "PERCENTAGE_CHANGE")   # values that only compare within one answer


def radar_parse(payload, first, last):
    """One Radar timeseries answer -> {day: value} for first..last. Radar scales traffic to the largest value in each answer
    (MIN0_MAX), so two answers do not compare: a scaled series is turned into each day's ratio to the median day of the
    whole answer, which does. A percentage is kept as it is."""
    res = payload.get("result") or {}
    s = res.get("serie_0") or {}
    by = {}
    for t, v in zip(s.get("timestamps") or [], s.get("values") or []):
        if v is not None:
            by.setdefault(t[:10], []).append(float(v))
    days = {d: sum(v) / len(v) for d, v in by.items()}
    if (res.get("meta") or {}).get("normalization", "MIN0_MAX") in RADAR_SCALED:
        mid = sorted(days.values())[len(days) // 2] if days else 0
        days = {d: v / mid for d, v in days.items()} if mid > 0 else {}
    return {d: v for d, v in days.items() if first <= d <= last}


def newest_rows(base, source):
    """{iso2: newest day with a row} in a rotation's record."""
    out = {}
    for y in CS.years(base, source):
        _, rows = CS.read_year(base, source, y, set())
        for d, by in rows.items():
            for iso in by:
                out[iso] = max(out.get(iso, ""), d)
    return out


def tried_load(base, source):
    """{iso2: last day the rotation asked for it}, from root()/rotation/<source>.csv (outside the record's folders)."""
    p = os.path.join(base, "rotation", source + ".csv")
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return dict(line.strip().split(",", 1) for line in f if "," in line)


def tried_save(base, source, tried):
    d = os.path.join(base, "rotation")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, source + ".csv"), "w") as f:
        f.write("".join(f"{k},{v}\n" for k, v in sorted(tried.items())))


def append_rows(base, source, values):
    """{day: {metric: {iso2: value}}} -> rows in the rotation's record, each day then marked read. A rotation reads a country
    at a time, so its metrics are levels: a day with no row for a country has no value, not a zero."""
    for d in sorted(values):
        CS.append_backfill(base, source, d, values[d])


def radar(rows, token, get=None, now=None, base=None, budget=RADAR_BUDGET, pause=IODA_PAUSE):
    """Read the countries whose Radar rows are oldest, two calls each, until the budget runs out; write the days newer
    than each country's last row. -> (countries read, calls)."""
    import sources as S
    hdr = {"Authorization": "Bearer " + token}
    get = get or (lambda url: S.get(url, headers=hdr, retries=2, timeout=IODA_TIMEOUT))
    now = now or dt.datetime.now(dt.timezone.utc)
    base = base or CS.root()
    yesterday = now.date() - dt.timedelta(days=1)
    first = (yesterday - dt.timedelta(days=RADAR_DAYS - 1)).isoformat()
    last = yesterday.isoformat()
    newest, tried = newest_rows(base, "radar"), tried_load(base, "radar")
    seen = lambda c: max(newest.get(c, ""), tried.get(c, ""))    # a country Radar has nothing for waits its turn like the rest
    order = sorted({r["iso2"] for r in rows if r.get("iso2")}, key=lambda c: (seen(c), c))
    q = urllib.parse.urlencode({"dateStart": first + "T00:00:00Z", "dateEnd": now.date().isoformat() + "T00:00:00Z",
                                "aggInterval": "1d", "format": "json"})
    calls, read, fails, out = 0, [], 0, {}
    for cc in order:
        if seen(cc) >= last or calls + len(RADAR_PATHS) > budget:
            continue
        tried[cc] = last
        got = {}
        for metric, path in RADAR_PATHS.items():
            calls += 1
            try:
                p = get(f"{RADAR_API}{path}?location={cc}&{q}")
                if p.get("success") is False:
                    raise RuntimeError(str(p.get("errors"))[:120])
                got[metric] = radar_parse(p, first, last)
            except Exception as e:
                print(f"radar: {cc} {metric} failed: {str(e)[:120]}", flush=True)
            time.sleep(pause)
        if not got:
            fails += 1
            if fails >= 5 and not read:
                print("radar: the first five countries all failed; Radar looks down", flush=True)
                break
            continue
        read.append(cc)
        for metric, by in got.items():
            for d, v in by.items():
                if d > newest.get(cc, ""):
                    out.setdefault(d, {}).setdefault(metric, {})[cc] = v
    append_rows(base, "radar", out)
    tried_save(base, "radar", tried)
    print(f"radar: {len(read)} countries read in {calls} calls", flush=True)
    return read, calls


# ---- Google News per country (RSS search, no key) ------------------------------------------------------------------------
GNEWS_WORDS = ('(attack OR airstrike OR shelling OR clashes OR troops OR missile OR drone OR mobilization OR evacuation OR '
               '"martial law" OR coup OR "state of emergency")')
GNEWS_BUDGET = 125           # searches a run, a country and a day each: two runs a day read yesterday for every country
GNEWS_PAUSE = 2.0            # seconds between searches, as the news job's own Google News pull
GNEWS_BACK = 7               # a day stays to be read for this long, then is left


def gnews_query(row):
    return f'"{row["name"]}" {GNEWS_WORDS}'


def gnews(rows, day_count=None, now=None, base=None, budget=GNEWS_BUDGET, pause=GNEWS_PAUSE):
    """Search the news of the last GNEWS_BACK days for the countries not yet read on each day, yesterday first, until the
    budget runs out. day_count(query, day) -> headlines (sources.gnews_day: at most 100). -> (searches made, failures)."""
    import sources as S
    day_count = day_count or S.gnews_day
    now = now or dt.datetime.now(dt.timezone.utc)
    base = base or CS.root()
    done = {}
    for y in CS.years(base, "gnews"):
        _, got = CS.read_year(base, "gnews", y, set())
        for d, by in got.items():
            done.setdefault(d, set()).update(by)
    calls, fails, out = 0, 0, {}
    for k in range(1, GNEWS_BACK + 1):
        day = now.date() - dt.timedelta(days=k)
        for r in sorted((r for r in rows if r.get("iso2") and r.get("name")), key=lambda r: r["iso2"]):
            if r["iso2"] in done.get(day.isoformat(), set()):
                continue
            if calls >= budget:
                break
            calls += 1
            try:
                n = day_count(gnews_query(r), day)
            except Exception as e:
                fails += 1
                print(f"gnews: {r['iso2']} {day} failed: {str(e)[:120]}", flush=True)
                if fails >= 5:
                    calls = budget     # five failures: Google is refusing; stop for this run
                continue
            out.setdefault(day.isoformat(), {}).setdefault("news_headlines", {})[r["iso2"]] = float(n)
            time.sleep(pause)
    append_rows(base, "gnews", out)
    print(f"gnews: {calls} searches, {fails} failed", flush=True)
    return calls, fails


def record(metric, iso2, days=150, base=None, today=None):
    """One country's values of an IODA metric from the record, for the build's ioda_* series: [(day, value)], the last
    `days` days, oldest first, only days that have a value."""
    base = base or CS.root()
    today = today or dt.date.today()
    cut = (today - dt.timedelta(days=days)).isoformat()
    i = CS.FIELDS["ioda"].index(metric)
    out = {}
    for y in CS.years(base, "ioda"):
        if y < cut[:4]:
            continue
        _, rows = CS.read_year(base, "ioda", y, set())
        for d, by in rows.items():
            v = by.get(iso2)
            if d >= cut and v and v[i] != "":
                out[d] = float(v[i])
    return sorted(out.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("feed", choices=["ioda", "radar", "gnews"])
    ap.add_argument("--budget", type=int)
    ap.add_argument("--minutes", type=int, default=IODA_MINUTES)
    a = ap.parse_args()
    import countries as K
    if a.feed == "ioda":
        written, calls = ioda(K.load(), budget=a.budget or IODA_BUDGET, minutes=a.minutes)
        print(f"ioda: {len(written)} days written in {calls} calls", flush=True)
    elif a.feed == "radar":
        token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
        if not token:
            print("radar: CLOUDFLARE_API_TOKEN is not set; skipped", flush=True)
            return
        radar(K.load(), token, budget=a.budget or RADAR_BUDGET)
    else:
        gnews(K.load(), budget=a.budget or GNEWS_BUDGET)


if __name__ == "__main__":
    main()
