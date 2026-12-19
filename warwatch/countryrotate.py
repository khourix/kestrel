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
the record reaches IODA_FIRST (a window takes about half an hour, so one window back a run: about eight days at
two runs a day); then a run reads yesterday only. Should IODA refuse the call for every signal,
the run asks for routing and probing one at a time (about 500 calls a window). A window where
more than IODA_FAIL_SHARE of the countries failed is not written, so IODA being down never marks days read; a country
that failed alone has no value for those days. A day's rows are written whole, then the day is marked read.

Until 16 December 2026 the build asked IODA for 15 theatre countries itself, 150 days a series in 60-day pieces, and a slow
IODA held up every build (13 December). The build's ioda_* series now read this record (catalog._ioda) and keep their own
cached history for days it does not have; this job stamps them fetched (store.ok_stamp) when the record reaches yesterday.

Cloudflare Radar by location (CLOUDFLARE_API_TOKEN), on a rotation, two sources of the record each within its own budget
(RADAR_BUDGET) and minutes: web traffic and network flows (history/country/backfill/radar/, two calls a country), and web
attacks (backfill/radar_attacks/, one call). Forward, the build's 15 countries (catalog.IODA) and then the countries whose
rows are oldest are read over the last RADAR_DAYS days, and the days newer than a country's last row are written. Back, with
what is left, the build's countries first and then the countries the record goes least far back for: the RADAR_DAYS days
before a country's oldest row, down to RADAR_FIRST. Radar scales each answer to its own largest value, so a day is stored as
its ratio to the answer's median day (1 is usual), which compares across answers. root()/rotation/<source>.csv keeps the day
each country was last asked, so a country Radar has nothing for waits its turn instead of being asked every run, and
<source>_back.csv how far back it was asked; a back window Radar has nothing for ends that country's way back.

Until 19 December 2026 the build asked Radar for the 15 countries itself, five 28-day answers for each of 45 series every
build, each answer on its own scale. The build's cfr_* series now read this record (catalog._radar), and this job stamps
them fetched when their country's rows reach yesterday.

Google News (RSS search, no key), on a rotation: one search a country and a day for headlines naming the country with
words of force or crisis, yesterday first, then the days of the last week not yet read, GNEWS_BUDGET searches a run;
history/country/backfill/gnews/. A search returns at most 100 headlines.

Wikipedia page views (Wikimedia, no key): each country's own article on English Wikipedia (wiki_en) and in the country's
main languages other than English, added up (wiki_local), views by people only, from the day after the country's last row
to yesterday (from WIKI_FIRST on its first read), the countries whose rows are oldest first, WIKI_BUDGET calls and
WIKI_MINUTES a run; history/country/backfill/wiki/. The articles are found through Wikidata's links from the English
title and kept in root()/rotation/wiki_titles.csv, looked up again after WIKI_RESOLVE_DAYS.

A rotation reads a country at a time, so its lines are readings: a day not read has no value, never a zero.

    python3 warwatch/countryrotate.py ioda|radar|gnews|wiki [--budget N] [--minutes M]
"""
import argparse
import csv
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
IODA_MINUTES = 65            # a run starts no window that would end past this, judged by the last window's time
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
    t0, calls, written, mode, took = time.monotonic(), 0, [], {}, 0.0
    while True:
        days = todo_window(CS.backfilled(base, "ioda"), yesterday)
        if not days:
            break
        per = len(IODA_SIGNALS) if mode.get("each") else 1
        # A window takes about as long as the last one (half an hour on 18 Dec 2026), so one starts only when it should
        # end within the minutes: the steps after IODA share the job's time limit, and a job cut off commits nothing.
        if calls + per * len(codes) > budget or time.monotonic() - t0 + took > minutes * 60:
            print(f"ioda: stopped before {days[0]}..{days[-1]}, {calls} calls spent", flush=True)
            break
        w0 = time.monotonic()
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
        took = time.monotonic() - w0
        print(f"ioda: {days[0]}..{days[-1]} written, {len(codes) - len(failed)} countries ({', '.join(failed) or 'none'} failed), "
              f"{calls} calls so far", flush=True)
    if yesterday in CS.backfilled(base, "ioda"):
        for sid in (stamp if stamp is not None else theatre_ids()):
            store.ok_stamp(sid, now)
    return written, calls


# ---- Cloudflare Radar by location (CLOUDFLARE_API_TOKEN) ----------------------------------------------------------------
RADAR_API = "https://api.cloudflare.com/client/v4/radar/"
# A rotation per record source: its metrics, each Radar path, read together for a country. Attacks are a source of their own,
# so adding them in December 2026 left the traffic rows as they were.
RADAR_SOURCES = {"radar": {"web_traffic": "http/timeseries", "net_flows": "netflows/timeseries"},
                 "radar_attacks": {"web_attacks": "attacks/layer7/timeseries"}}
RADAR_PATHS = RADAR_SOURCES["radar"]
RADAR_DAYS = 28              # a call's window; Radar refuses daily buckets over much longer ranges
RADAR_FIRST = "2024-01-01"   # how far back the record goes, as IODA's: two years, for the usual and for the gates
RADAR_BUDGET = {"radar": 600, "radar_attacks": 300}   # calls a run, the newest days first, then back with what is left
RADAR_MINUTES = 15           # per source: a run starts no country past this
RADAR_SCALED = ("MIN0_MAX", "MIN_MAX", "PERCENTAGE_CHANGE")   # values that only compare within one answer
RADAR_SERIES = {"http": "web_traffic", "flows": "net_flows", "l7": "web_attacks"}   # the build's cfr_<slug>_<theatre> series


def radar_parse(payload, first, last, ratio=False):
    """One Radar timeseries answer -> {day: value} for first..last. Radar scales traffic to the largest value in each answer
    (MIN0_MAX), so two answers do not compare: a scaled series is turned into each day's ratio to the median day of the
    whole answer, which does. A percentage is kept as it is, unless `ratio` asks for the ratio whatever the scale (the
    rotation does, so every Radar metric of the record is in times usual)."""
    res = payload.get("result") or {}
    s = res.get("serie_0") or {}
    by = {}
    for t, v in zip(s.get("timestamps") or [], s.get("values") or []):
        if v is not None:
            by.setdefault(t[:10], []).append(float(v))
    days = {d: sum(v) / len(v) for d, v in by.items()}
    if ratio or (res.get("meta") or {}).get("normalization", "MIN0_MAX") in RADAR_SCALED:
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


def oldest_rows(base, source):
    """{iso2: oldest day with a row} in a rotation's record."""
    out = {}
    for y in CS.years(base, source):
        _, rows = CS.read_year(base, source, y, set())
        for d, by in rows.items():
            for iso in by:
                out[iso] = min(out.get(iso, d), d)
    return out


def build_countries():
    """The countries the build's per-country network series read (catalog.IODA): read first, so they stay a day old."""
    import catalog
    return set(catalog.IODA.values())


def radar_ids(source):
    """The build's series that read a Radar source of the record: {series id: (iso2, metric)}."""
    import catalog
    return {f"cfr_{slug}_{th}": (cc, m) for th, cc in catalog.IODA.items() for slug, m in RADAR_SERIES.items()
            if m in RADAR_SOURCES[source]}


def _radar_window(get, cc, paths, first, last, q_end, pause):
    """One country's Radar answers for first..last, a call per path. -> ({metric: {day: value}}, calls, failed paths)."""
    q = urllib.parse.urlencode({"dateStart": first + "T00:00:00Z", "dateEnd": q_end + "T00:00:00Z", "aggInterval": "1d",
                                "format": "json"})
    got, calls, failed = {}, 0, 0
    for metric, path in paths.items():
        calls += 1
        try:
            p = get(f"{RADAR_API}{path}?location={cc}&{q}")
            if p.get("success") is False:
                raise RuntimeError(str(p.get("errors"))[:120])
            got[metric] = radar_parse(p, first, last, ratio=True)
        except Exception as e:
            failed += 1
            print(f"radar: {cc} {metric} {first}..{last} failed: {str(e)[:120]}", flush=True)
        time.sleep(pause)
    return got, calls, failed


def radar(rows, token, get=None, now=None, base=None, budget=None, pause=IODA_PAUSE, source="radar", first=RADAR_FIRST,
          minutes=RADAR_MINUTES, build=None, stamp=None):
    """One Radar source of the record. Forward: the build's countries, then the countries whose rows are oldest, a call per
    metric each over the last RADAR_DAYS days, writing the days newer than each country's last row. Back, with what is left of
    the budget: the build's countries first, then the countries the record goes least far back for, the RADAR_DAYS days before
    each country's oldest row, down to `first`. A back window Radar has nothing for ends that country's way back
    (root()/rotation/<source>_back.csv keeps how far back each country was asked). -> (countries read forward, calls)."""
    import sources as S
    hdr = {"Authorization": "Bearer " + token}
    get = get or (lambda url: S.get(url, headers=hdr, retries=2, timeout=IODA_TIMEOUT))
    now = now or dt.datetime.now(dt.timezone.utc)
    base = base or CS.root()
    paths = RADAR_SOURCES[source]
    budget = RADAR_BUDGET[source] if budget is None else budget
    build = build_countries() if build is None else set(build)
    t0 = time.monotonic()
    yesterday = now.date() - dt.timedelta(days=1)
    start = (yesterday - dt.timedelta(days=RADAR_DAYS - 1)).isoformat()
    last = yesterday.isoformat()
    newest, tried = newest_rows(base, source), tried_load(base, source)
    oldest, back = oldest_rows(base, source), tried_load(base, source + "_back")
    seen = lambda c: max(newest.get(c, ""), tried.get(c, ""))    # a country Radar has nothing for waits its turn like the rest
    codes = {r["iso2"] for r in rows if r.get("iso2")}
    late = lambda: time.monotonic() - t0 > minutes * 60
    calls, read, fails, out = 0, [], 0, {}
    for cc in sorted(codes, key=lambda c: (c not in build, seen(c), c)):
        if seen(cc) >= last or calls + len(paths) > budget or late():
            continue
        tried[cc] = last
        got, n, _ = _radar_window(get, cc, paths, start, last, now.date().isoformat(), pause)
        calls += n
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
                    oldest[cc] = min(oldest.get(cc, d), d)
    # back: where the record (or the last window asked) begins for each country that has a reading
    reach = {c: min(x for x in (oldest.get(c), back.get(c)) if x) for c in codes if oldest.get(c)}
    went, order = [], sorted(reach)
    order = sorted(order, key=lambda c: reach[c], reverse=True)          # the record going least far back first
    for cc in sorted(order, key=lambda c: c not in build):                # the build's countries before them
        if reach[cc] <= first or calls + len(paths) > budget or late() or (fails >= 5 and not read):
            continue
        hi = dt.date.fromisoformat(reach[cc]) - dt.timedelta(days=1)
        lo = max(dt.date.fromisoformat(first), hi - dt.timedelta(days=RADAR_DAYS - 1))
        got, n, failed = _radar_window(get, cc, paths, lo.isoformat(), hi.isoformat(), (hi + dt.timedelta(days=1)).isoformat(),
                                       pause)
        calls += n
        if failed == len(paths):
            continue                     # every call failed: asked again next run
        days = {d for by in got.values() for d in by}
        back[cc] = lo.isoformat() if days else first     # nothing before this: the way back ends here
        went.append(cc)
        for metric, by in got.items():
            for d, v in by.items():
                out.setdefault(d, {}).setdefault(metric, {})[cc] = v
    append_rows(base, source, out)
    tried_save(base, source, tried)
    tried_save(base, source + "_back", back)
    newest = newest_rows(base, source)
    for sid, (cc, _) in (stamp if stamp is not None else radar_ids(source)).items():
        if newest.get(cc, "") >= last:
            store.ok_stamp(sid, now)
    print(f"{source}: {len(read)} countries read, {len(went)} gone back, in {calls} calls", flush=True)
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


# ---- Wikipedia page views per country (Wikimedia, no key) -----------------------------------------------------------------
WIKI_API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{proj}/all-access/user/{title}/daily/{a}/{b}"
WIKIDATA_API = "https://www.wikidata.org/w/api.php?"
WIKI_FIRST = "2015-07-01"    # the pageviews API's first day
WIKI_BUDGET = 600            # article calls a run: every country's articles (about 450) once, so the first run reads them all
WIKI_MINUTES = 25            # a run starts no country past this
WIKI_PAUSE = 0.5             # seconds between calls; the API answers 429 to bursts
WIKI_RESOLVE_DAYS = 7        # the titles are looked up again after this many days, so a moved article is followed
# The English Wikipedia article for each country, where the country table's name is not its title (or leads elsewhere)
WIKI_TITLES = {
    "AX": "Åland", "BL": "Saint Barthélemy", "BQ": "Caribbean Netherlands", "BS": "The Bahamas",
    "CC": "Cocos (Keeling) Islands", "CV": "Cape Verde", "CW": "Curaçao", "CZ": "Czech Republic",
    "FM": "Federated States of Micronesia", "GE": "Georgia (country)", "GM": "The Gambia", "IE": "Republic of Ireland",
    "MF": "Collectivity of Saint Martin", "MO": "Macau", "NL": "Netherlands", "PN": "Pitcairn Islands",
    "PS": "State of Palestine", "RE": "Réunion", "SH": "Saint Helena, Ascension and Tristan da Cunha",
    "ST": "São Tomé and Príncipe", "TF": "French Southern and Antarctic Lands", "TL": "East Timor",
    "VA": "Vatican City", "VI": "United States Virgin Islands",
}
# The country's own main languages on Wikipedia (at most two), beside English; none where English is the main one
WIKI_LANGS = {
    "AD": ("ca",), "AE": ("ar",), "AF": ("fa", "ps"), "AL": ("sq",), "AM": ("hy",), "AO": ("pt",), "AR": ("es",), "AT": ("de",),
    "AW": ("nl",), "AX": ("sv",), "AZ": ("az",), "BA": ("bs", "sr"), "BD": ("bn",), "BE": ("nl", "fr"), "BF": ("fr",),
    "BG": ("bg",), "BH": ("ar",), "BI": ("fr",), "BJ": ("fr",), "BL": ("fr",), "BN": ("ms",), "BO": ("es",), "BQ": ("nl",),
    "BR": ("pt",), "BY": ("be", "ru"), "CA": ("fr",), "CD": ("fr",), "CF": ("fr",), "CG": ("fr",), "CH": ("de", "fr"),
    "CI": ("fr",), "CL": ("es",), "CM": ("fr",), "CN": ("zh",), "CO": ("es",), "CR": ("es",), "CU": ("es",), "CV": ("pt",),
    "CW": ("nl",), "CY": ("el", "tr"), "CZ": ("cs",), "DE": ("de",), "DJ": ("fr", "ar"), "DK": ("da",), "DO": ("es",),
    "DZ": ("ar", "fr"), "EC": ("es",), "EE": ("et",), "EG": ("ar",), "EH": ("ar",), "ER": ("ar",), "ES": ("es",),
    "ET": ("am",), "FI": ("fi",), "FO": ("fo",), "FR": ("fr",), "GA": ("fr",), "GE": ("ka",), "GF": ("fr",), "GL": ("da",),
    "GN": ("fr",), "GP": ("fr",), "GQ": ("es",), "GR": ("el",), "GT": ("es",), "GW": ("pt",), "HK": ("zh",), "HN": ("es",),
    "HR": ("hr",), "HT": ("ht", "fr"), "HU": ("hu",), "ID": ("id",), "IL": ("he", "ar"), "IN": ("hi",), "IQ": ("ar", "ckb"),
    "IR": ("fa",), "IS": ("is",), "IT": ("it",), "JO": ("ar",), "JP": ("ja",), "KE": ("sw",), "KG": ("ky", "ru"),
    "KH": ("km",), "KM": ("fr", "ar"), "KP": ("ko",), "KR": ("ko",), "KW": ("ar",), "KZ": ("kk", "ru"), "LA": ("lo",),
    "LB": ("ar",), "LI": ("de",), "LK": ("si", "ta"), "LT": ("lt",), "LU": ("lb", "fr"), "LV": ("lv",), "LY": ("ar",),
    "MA": ("ar", "fr"), "MC": ("fr",), "MD": ("ro", "ru"), "ME": ("sr",), "MF": ("fr",), "MG": ("mg", "fr"), "MK": ("mk",),
    "ML": ("fr",), "MM": ("my",), "MN": ("mn",), "MO": ("zh",), "MQ": ("fr",), "MR": ("ar", "fr"), "MT": ("mt",),
    "MU": ("fr",), "MV": ("dv",), "MX": ("es",), "MY": ("ms",), "MZ": ("pt",), "NC": ("fr",), "NE": ("fr",), "NI": ("es",),
    "NL": ("nl",), "NO": ("no",), "NP": ("ne",), "OM": ("ar",), "PA": ("es",), "PE": ("es",), "PF": ("fr",), "PH": ("tl",),
    "PK": ("ur",), "PL": ("pl",), "PM": ("fr",), "PR": ("es",), "PS": ("ar",), "PT": ("pt",), "PY": ("es",), "QA": ("ar",),
    "RE": ("fr",), "RO": ("ro",), "RS": ("sr",), "RU": ("ru",), "RW": ("fr",), "SA": ("ar",), "SC": ("fr",), "SD": ("ar",),
    "SE": ("sv",), "SG": ("zh", "ms"), "SI": ("sl",), "SJ": ("no",), "SK": ("sk",), "SM": ("it",), "SN": ("fr",),
    "SO": ("so",), "SR": ("nl",), "ST": ("pt",), "SV": ("es",), "SX": ("nl",), "SY": ("ar",), "TD": ("fr", "ar"),
    "TF": ("fr",), "TG": ("fr",), "TH": ("th",), "TJ": ("tg", "ru"), "TL": ("pt",), "TM": ("tk", "ru"), "TN": ("ar", "fr"),
    "TR": ("tr",), "TW": ("zh",), "TZ": ("sw",), "UA": ("uk", "ru"), "UY": ("es",), "UZ": ("uz", "ru"), "VA": ("it",),
    "VE": ("es",), "VN": ("vi",), "WF": ("fr",), "XK": ("sq", "sr"), "YE": ("ar",), "YT": ("fr",), "ZA": ("af",),
}


def wiki_title(row):
    return WIKI_TITLES.get(row["iso2"], row["name"])


def wiki_resolve(rows, get, pause=WIKI_PAUSE):
    """Each country's English article and its articles in the country's own languages, through Wikidata's links between
    them, 50 titles a call; a title that is a redirect is asked on its own, so Wikidata follows it. A title Wikidata does not
    know is left out, and logged. -> {iso2: [(project, title), ...]}, the English article first."""
    want = {wiki_title(r): r["iso2"] for r in rows if r.get("iso2") and r.get("name")}
    links, names = {}, sorted(want)

    def ask(titles):
        q = urllib.parse.urlencode({"action": "wbgetentities", "sites": "enwiki", "titles": "|".join(titles),
                                    "props": "sitelinks", "format": "json"})
        got = get(WIKIDATA_API + q)
        time.sleep(pause)
        return [e.get("sitelinks") or {} for e in (got.get("entities") or {}).values() if "missing" not in e]

    for i in range(0, len(names), 50):
        for sl in ask(names[i:i + 50]):
            t = (sl.get("enwiki") or {}).get("title")
            if t in want:
                links[want[t]] = sl
    for t in names:
        if want[t] not in links:
            got = ask([t])
            if got:
                links[want[t]] = got[0]
            else:
                print(f"wiki: no article found for {want[t]} ({t})", flush=True)
    out = {}
    for iso, sl in links.items():
        arts = [("en.wikipedia", sl["enwiki"]["title"])] if "enwiki" in sl else []
        for lang in WIKI_LANGS.get(iso, ()):
            t = (sl.get(lang + "wiki") or {}).get("title")
            if t:
                arts.append((lang + ".wikipedia", t))
        if arts:
            out[iso] = arts
    return out


def wiki_titles(rows, get, base, today, resolve=None):
    """The articles to read, from root()/rotation/wiki_titles.csv (iso2,project,title,day looked up), looked up again when a
    country is missing or the list is WIKI_RESOLVE_DAYS old. Should the lookup fail, the list kept is used. -> {iso2: [...]}"""
    p = os.path.join(base, "rotation", "wiki_titles.csv")
    kept, when = {}, ""
    if os.path.exists(p):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.reader(f):
                if len(r) == 4:
                    kept.setdefault(r[0], []).append((r[1], r[2]))
                    when = min(when or r[3], r[3])
    codes = {r["iso2"] for r in rows if r.get("iso2") and r.get("name")}
    stale = not when or when < (today - dt.timedelta(days=WIKI_RESOLVE_DAYS)).isoformat()
    if kept and not stale and codes <= set(kept) | wiki_unknown(base):
        return kept
    try:
        got = (resolve or wiki_resolve)(rows, get)
    except Exception as e:
        print(f"wiki: the article lookup failed ({str(e)[:120]}); the list kept is used", flush=True)
        return kept
    if len(got) < 0.9 * len(kept):     # a lookup that lost many countries is a broken answer, not a change
        print(f"wiki: the lookup found {len(got)} countries, the list kept has {len(kept)}; the list kept is used", flush=True)
        return kept
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for iso in sorted(got):
            for proj, t in got[iso]:
                w.writerow([iso, proj, t, today.isoformat()])
    with open(os.path.join(base, "rotation", "wiki_unknown.csv"), "w") as f:
        f.write("".join(c + "\n" for c in sorted(codes - set(got))))
    return got


def wiki_unknown(base):
    """Countries the last lookup found no article for, so they do not make every run look the list up again."""
    p = os.path.join(base, "rotation", "wiki_unknown.csv")
    if not os.path.exists(p):
        return set()
    with open(p) as f:
        return set(f.read().split())


def wiki_parse(payload):
    """The pageviews API's answer -> {day: views}."""
    out = {}
    for it in (payload or {}).get("items") or []:
        t = str(it.get("timestamp", ""))
        if len(t) >= 8:
            d = f"{t[:4]}-{t[4:6]}-{t[6:8]}"
            out[d] = out.get(d, 0) + int(it.get("views") or 0)
    return out


def wiki(rows, get=None, now=None, base=None, budget=WIKI_BUDGET, minutes=WIKI_MINUTES, pause=WIKI_PAUSE, titles=None):
    """Read each country's articles from the day after its last row to yesterday (from WIKI_FIRST for a country not read
    yet), the countries whose rows are oldest first, until the budget or the time runs out. A country is written only when
    every one of its articles answered, since a sum with an article missing would read as a fall. -> (countries read, calls)."""
    import sources as S
    get = get or (lambda url: S.get(url, retries=3, wait=20, timeout=IODA_TIMEOUT))
    now = now or dt.datetime.now(dt.timezone.utc)
    base = base or CS.root()
    yesterday = (now.date() - dt.timedelta(days=1)).isoformat()
    arts = titles if titles is not None else wiki_titles(rows, get, base, now.date())
    newest = newest_rows(base, "wiki")
    order = sorted(arts, key=lambda c: (newest.get(c, ""), c))
    t0, calls, read, fails, out = time.monotonic(), 0, [], 0, {}
    for cc in order:
        if newest.get(cc, "") >= yesterday:
            continue
        if calls + len(arts[cc]) > budget or time.monotonic() - t0 > minutes * 60:
            break
        first = max(WIKI_FIRST, (dt.date.fromisoformat(newest[cc]) + dt.timedelta(days=1)).isoformat() if cc in newest else "")
        a, b = first.replace("-", "") + "00", yesterday.replace("-", "") + "00"
        got, ok = [], True
        for proj, t in arts[cc]:
            calls += 1
            try:
                got.append(wiki_parse(get(WIKI_API.format(proj=proj, title=urllib.parse.quote(t.replace(" ", "_"), safe=""),
                                                          a=a, b=b))))
            except Exception as e:
                if "404" in str(e):      # no views in the range yet (the API posts a day some hours after it ends)
                    got.append({})
                else:
                    ok = False
                    print(f"wiki: {cc} {proj} {t} failed: {str(e)[:120]}", flush=True)
            time.sleep(pause)
        if not ok:
            fails += 1
            if fails >= 5 and not read:
                print("wiki: the first five countries all failed; Wikimedia looks down", flush=True)
                break
            continue
        read.append(cc)
        en, local = got[0], got[1:]
        for d, v in en.items():
            if first <= d <= yesterday:
                out.setdefault(d, {}).setdefault("wiki_en", {})[cc] = float(v)
        if local:
            for d in set.intersection(*(set(x) for x in local)):
                if first <= d <= yesterday:
                    out.setdefault(d, {}).setdefault("wiki_local", {})[cc] = float(sum(x[d] for x in local))
    append_rows(base, "wiki", out)
    print(f"wiki: {len(read)} countries read in {calls} calls", flush=True)
    return read, calls


def record(metric, iso2, days=150, base=None, today=None):
    """One country's values of a metric from the record, for the build's series that read it (ioda_*, cfr_*, ooni_*,
    ports_*): [(day, value)], the last `days` days before today, oldest first. A level or share has only the days with a
    value; a count reads a day read with no row for the country as 0, as the country pages do (CS.METRICS)."""
    base = base or CS.root()
    today = today or dt.date.today()
    cut, end = (today - dt.timedelta(days=days)).isoformat(), today.isoformat()
    source = next(s for s, f in CS.FIELDS.items() if metric in f)
    i = CS.FIELDS[source].index(metric)
    count = CS.METRICS.get(metric, (None, None, None, "level"))[3] == "count"
    live = CS._live_days(base).get(source, set()) if count else set()
    out = {}
    for y in CS.years(base, source):
        if y < cut[:4]:
            continue
        read, rows = CS.read_year(base, source, y, live)
        for d, by in rows.items():
            v = by.get(iso2)
            if cut <= d < end and v and v[i] != "":
                out[d] = float(v[i])
        for d in read if count else ():
            if cut <= d < end:
                out.setdefault(d, 0.0)
    return sorted(out.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("feed", choices=["ioda", "radar", "gnews", "wiki"])
    ap.add_argument("--budget", type=int)
    ap.add_argument("--minutes", type=int)
    a = ap.parse_args()
    import countries as K
    if a.feed == "ioda":
        written, calls = ioda(K.load(), budget=a.budget or IODA_BUDGET, minutes=a.minutes or IODA_MINUTES)
        print(f"ioda: {len(written)} days written in {calls} calls", flush=True)
    elif a.feed == "radar":
        for source in RADAR_SOURCES:     # the job commits these folders by name, and git refuses a missing one
            os.makedirs(os.path.join(CS.root(), "backfill", source), exist_ok=True)
        token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
        if not token:
            print("radar: CLOUDFLARE_API_TOKEN is not set; skipped", flush=True)
            return
        for source in RADAR_SOURCES:     # traffic, then attacks, each within its own budget and minutes
            radar(K.load(), token, budget=a.budget, source=source, minutes=a.minutes or RADAR_MINUTES)
    elif a.feed == "gnews":
        gnews(K.load(), budget=a.budget or GNEWS_BUDGET)
    else:
        wiki(K.load(), budget=a.budget or WIKI_BUDGET)


if __name__ == "__main__":
    main()
