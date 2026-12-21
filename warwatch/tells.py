"""Timing tells: costly, hard-to-reverse actions that came days before strikes in the cases analysts cite
(assessment part 1). Rule based, and the page says so: each tell is yes or no for the last 7 days, with its source,
the day it fired, and its own record on our history (how often it came before an event within 7 days, and how
often it fired without one). The tells never set a level or enter the model; they gain weight only by passing the
model's gates on the forward record, which `forward_append` starts on day one.

    python3 warwatch/tells.py record     # replay every rule over the stored history -> data/tells_record.json, docs/TELLS.md
    python3 warwatch/tells.py places     # replay the rules at each country and site (TRIPWIRES_BY_PLACE_PLAN.md): the places section
"""
import bisect
import csv
import datetime as dt
import hashlib
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config as C  # noqa: E402

DATA = os.path.join(HERE, "data")
RECORD = os.path.join(DATA, "tells_record.json")
FORWARD = os.path.join(os.path.dirname(HERE), "forward", "tells.csv")
WINDOW = 7          # a tell counts when it fired in the last 7 days; an event within 7 days after a firing is a hit
QUIET = 7           # a firing that follows 7 quiet days starts a new episode


_KEYS = {}


def _keys(points):
    """Sorted day labels of a points list, cached by identity (the replay asks thousands of times per list)."""
    k = _KEYS.get(id(points))
    if k is None or k[0] is not points:
        k = _KEYS[id(points)] = (points, [d for d, _ in points])
    return k[1]


def _vals(points, day, n):
    """The last n daily values up to and including `day` (missing days skipped)."""
    i = bisect.bisect_right(_keys(points), day)
    return [v for _, v in points[max(0, i - n):i]]


def _before(points, day, lo, hi):
    """Values from day-hi to day-lo (inclusive), by calendar day."""
    d0 = (dt.date.fromisoformat(day) - dt.timedelta(days=hi)).isoformat()
    d1 = (dt.date.fromisoformat(day) - dt.timedelta(days=lo)).isoformat()
    k = _keys(points)
    return [v for _, v in points[bisect.bisect_left(k, d0):bisect.bisect_right(k, d1)]]


def rose(points, day, days=WINDOW):
    """The value on `day` is above the last value at least `days` earlier (a step up within the window)."""
    now = _vals(points, day, 1)
    old = _before(points, day, days + 1, days + 60)
    return bool(now and old and now[0] > old[-1])


def surge(points, day, mult, floor, recent=3, base=90, need=30):
    """Mean of the last `recent` days at least `mult` times the median of the `base` days before them, and at least `floor`."""
    r = _before(points, day, 0, recent - 1)
    b = _before(points, day, recent, recent + base - 1)
    if len(r) < max(1, recent - 1) or len(b) < need:
        return False
    m = statistics.fmean(r)
    return m >= floor and m >= mult * statistics.median(b)


def wave_onsets(points, gap=7):
    """Days a strike wave starts: the strike-wave tell's rule (alert waves in the last 7 days at least double the median of the 90 days
    before, and at least 5) turning on after `gap` days off. points: a 7-day alert-wave count. The labels of the 7-day strike-wave model."""
    if not points:
        return []
    out, off = [], gap
    d, last = dt.date.fromisoformat(points[0][0][:10]), dt.date.fromisoformat(points[-1][0][:10])
    while d <= last:
        on = surge(points, d.isoformat(), 2, 5, recent=1)
        if on and off >= gap:
            out.append(d)
        off = 0 if on else off + 1
        d += dt.timedelta(days=1)
    return out


def slump(points, day, frac, recent=7, base=60, need=30):
    """Mean of the last `recent` days at most `frac` of the median of the `base` days before them."""
    r = _before(points, day, 0, recent - 1)
    b = _before(points, day, recent, recent + base - 1)
    if len(r) < recent - 2 or len(b) < need:
        return False
    med = statistics.median(b)
    return med > 0 and statistics.fmean(r) <= frac * med


# One row per tell: id, name, the series it reads (theatre substituted), the rule, and a plain sentence of the rule.
# "watch": None means no source watches it yet; it is still listed so the page shows what is missing.
TELLS = [
    {"id": "departure", "place": "country", "pseries": ["state_dep.{p}"], "name": "US staff or families ordered or authorised to leave",
     "series": ["state_dep_{t}"], "rule": lambda p, d: rose(p, d),
     "says": "A US embassy in the theatre moved to an ordered or authorised departure in the last 7 days.",
     "cases": "Baghdad, Bahrain and Kuwait 11 Jun 2025, strikes on Iran 13 Jun; Lebanon 23 Feb 2026, strikes 28 Feb.",
     "note": "The history is weekly archive copies of the advisory pages, so it mostly sees a departure after the event; the live feed sees it the same day."},
    {"id": "leave", "place": "country", "pseries": ["state.{p}", "fcdo.{p}"], "name": "US raises its advisory and the UK changes its advice",
     "series": ["state_{t}", "fcdo_{t}"],
     "rule": lambda p, q, d: rose(p, d) and sum(_before(q, d, 0, WINDOW - 1)) > 0,
     "says": "The US raised a theatre country's travel advisory in the last 7 days, and the UK updated its advice in the same week.",
     "cases": "About a dozen governments told citizens to leave Ukraine in mid-February 2022.",
     "note": "The US side of the history is weekly archive copies, so a raise shows up up to a week late."},
    {"id": "airlines", "place": "country", "pseries": ["air_aircraft.{p}", "flights_dep.{p}"], "name": "Airliners thin out",
     "series": ["civil_{t}", "flights_dep_{t}"], "rule": lambda p, d: slump(p, d, 0.6),
     "says": "Airliners in the air near the theatre, or airline departures from its airports, fell to 60% or less of the usual count over the last 7 days.",
     "cases": "Lufthansa dropped Tehran 2 days before Iran's April 2024 attack; six airlines left Venezuela after 21 Nov 2025."},
    {"id": "tankers", "place": "country", "pseries": ["air_tanker.{p}"], "name": "Tankers parked forward",
     "series": ["adsb_{t}_tanker"], "rule": lambda p, d: surge(p, d, 3, 4),
     "says": "Aerial tankers over the theatre averaged at least 4 a day for 3 days, three times the usual count or more.",
     "cases": "22 KC-135 at Prince Sultan 19 Jun 2025, strikes 21-22 Jun; 14 at Ben Gurion 27 Feb 2026."},
    {"id": "airspace", "place": "country", "pseries": ["czib.{p}", "airspace_warn.{p}"], "name": "Airspace closed or restricted",
     "series": ["czib_{t}", "notam_{t}"],
     "rule": lambda p, q, d: rose(p, d) or surge(q, d, 1.5, 10, recent=1, base=30, need=14),
     "says": "EASA issued or revised a conflict-zone bulletin for the theatre, or new restriction NOTAMs jumped by half, in the last 7 days.",
     "cases": "India closed its airspace to Pakistan a week before Operation Sindoor (30 Apr 2025)."},
    {"id": "sea", "place": "lane", "pseries": ["navwarn.{p}", "msa.{p}", "jcg.{p}"], "name": "Firing or missile warnings at sea",
     "series": ["nga_{t}", "navwarn_{t}", "msa_{t}", "jcg_{t}"], "rule": lambda p, d: surge(p, d, 2, 3, recent=1),
     "says": "Navigation warnings for firing, missile or launch areas in the theatre's waters doubled against their usual count.",
     "cases": "DPRK satellite launch-window notice to Japan's Coast Guard, May 2023; China's live-fire zones before Strait Thunder 2025A."},
    {"id": "wave", "place": "country", "pseries": ["wave.{p}"], "name": "Strike waves (wars under way)",
     "series": ["tzeva_{t}", "uaair_{t}"], "rule": lambda p, d: surge(p, d, 2, 5, recent=1),
     "says": "Rocket, missile or air-raid alert waves in the last 7 days doubled against their usual count.",
     "cases": "Tzeva Adom and alerts.in.ua count the attacks themselves: a reading of tempo in wars already under way."},
    {"id": "bases", "place": "site", "pseries": ["bases_out.{p}", "bases_in.{p}"], "name": "Aircraft leave a named base, ships leave port", "series": ["bases_out_{t}", "bases_in_{t}"],
     "rule": lambda p, d: any(v >= 1 for v in _vals(p, d, 1)),
     "says": "A watched base had two Sentinel-1 radar passes within a week both reading far fewer (or far more) aircraft or ships "
             "than usual. Passed its test on 2022-2026 backfill: fired before 17% of events against 11% of calm windows "
             "(docs/BASEWATCH_STUDY.md).",
     "cases": "Al Udeid emptied 19 Jun 2025, strike 23 Jun; every US ship left Bahrain 26 Feb 2026, strikes 28 Feb."},
    # Added October 2026 and not tested yet (catalog.NOT_TESTED): their record fills in as the archive history is read.
    {"id": "diverted", "place": "country", "pseries": ["flights_div.{p}", "flights_turnback.{p}"], "name": "Flights diverted or turned back",
     "series": ["flights_div_{t}", "flights_turnback_{t}"], "rule": lambda p, d: surge(p, d, 3, 3, recent=2),
     "says": "Flights heading for the theatre's airports landed elsewhere, or turned back, at least 3 a day for 2 days and three times the usual rate.",
     "cases": "Flights to Tel Aviv and Amman turned back or diverted as Iran's missiles flew on 13 April 2024 and 1 October 2024.",
     "note": "Not tested yet: counted from the adsb.lol daily archive, one day behind (docs/FLIGHTS.md)."},
    {"id": "bizjets", "place": "country", "pseries": ["bizjet_out.{p}"], "name": "Business jets fly out",
     "series": ["bizjet_out_{t}"], "rule": lambda p, d: surge(p, d, 2, 5),
     "says": "Business jets leaving the theatre for other countries averaged at least 5 a day for 3 days, double the usual count or more.",
     "cases": "About twenty private and charter jets left Kyiv on 13 February 2022, eleven days before the invasion.",
     "note": "Not tested yet: counted from the adsb.lol daily archive, one day behind (docs/FLIGHTS.md)."},
    {"id": "dark", "place": "lane", "pseries": ["darkshare.{p}"], "name": "Ships go dark",
     "series": ["darkshare_{t}"], "rule": lambda p, d: surge(p, d, 1.5, 30, recent=1, base=90, need=10),
     "says": "On the latest satellite radar pass, at least 30% of the ships seen were sending no AIS, half as many again as usual.",
     "cases": "Tankers and warships switch AIS off before moves they want hidden; Global Fishing Watch matches radar ships to AIS.",
     "note": "Not tested yet: Sentinel-1 passes every few days, posted about five days late (docs/SHIPS.md)."},
    {"id": "civil", "place": "country", "pseries": [], "name": "Civil-defence instructions", "series": [], "rule": None,
     "says": "Not watched yet: needs home-front and civil-defence notices.",
     "cases": "India's nationwide civil-defence drill 5 May 2025, strikes 7 May."},
]
# the tripwire's name in a lamp: two or three words, so a panel of twelve reads at a glance (the page shows the full name beside it)
SHORT = {"departure": "Embassy drawdown", "leave": "Advisories raised", "airlines": "Airliners thin out", "tankers": "Tankers forward",
         "airspace": "Airspace closed", "sea": "Sea firing warnings", "wave": "Strike waves", "bases": "Bases emptying",
         "diverted": "Flights diverted", "bizjets": "Bizjets fly out", "dark": "Ships go dark", "civil": "Civil defence"}


def _arity(rule):
    return rule.__code__.co_argcount - 1


def fires(tell, pts, day):
    """-> (fired, the series id that fired) for one theatre on one day. pts: [points per series in tell['series']]."""
    if tell["rule"] is None:
        return False, None
    n = _arity(tell["rule"])
    if n == 1:     # any of the series (one source per theatre, whichever exists)
        for sid, p in pts:
            if p and tell["rule"](p, day):
                return True, sid
        return False, None
    if any(not p for _, p in pts[:n]) and not pts[0][1]:
        return False, None
    return bool(tell["rule"](*[p or [] for _, p in pts[:n]], day)), pts[0][0]


def _resolve(tell, theatre, lookup):
    """[(series id, points)] for the series this tell reads in the theatre; points [] when there is none."""
    out = []
    for pat in tell["series"]:
        sid = pat.format(t=theatre)
        out.append((sid, lookup(sid)))
    return out


def watched(tell, theatre, lookup):
    return tell["rule"] is not None and any(p for _, p in _resolve(tell, theatre, lookup))


def last_fired(tell, theatre, lookup, day, window=WINDOW):
    """The newest day within the window on which the tell fired, and the series that fired, or (None, None)."""
    pts = _resolve(tell, theatre, lookup)
    d = dt.date.fromisoformat(day)
    for i in range(window):
        dd = (d - dt.timedelta(days=i)).isoformat()
        ok, sid = fires(tell, pts, dd)
        if ok:
            return dd, sid
    return None, None


def evaluate(series, today=None, record=None):
    """{theatre: [tell rows]} for the page: id, name, on (True/False/None for not watched), date, source series, rule, cases, record."""
    today = today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    record = record if record is not None else load_record()
    pts = {s["id"]: [(d[:10], v) for d, v in s.get("points") or []] for s in series}
    out = {}
    for t in C.THEATRES:
        if t == "global":
            continue
        rows = []
        for tell in TELLS:
            on, day, sid = None, None, None
            if watched(tell, t, lambda k: pts.get(k, [])):
                day, sid = last_fired(tell, t, lambda k: pts.get(k, []), today)
                on = day is not None
            rows.append({"id": tell["id"], "n": tell["name"], "on": on, "date": day, "src": sid, "says": tell["says"],
                         "cases": tell["cases"], "note": tell.get("note", ""), "rec": (record.get("tells") or {}).get(tell["id"])})
        out[t] = rows
    return out


# ---------------------------------------------------------------- tripwires at their own place (TRIPWIRES_BY_PLACE_PLAN.md)
PLACE_DAYS = 90     # a place watches a tripwire when one of its series has at least this many days of data before the day
PLACE_KINDS = ("country", "lane", "site")


def _resolve_place(tell, place, lookup):
    return [(pat.format(p=place), lookup(pat.format(p=place))) for pat in tell.get("pseries") or []]


def watched_place(tell, place, lookup, day):
    """True when a series of the tell has at least PLACE_DAYS days of data before `day` at the place."""
    if tell["rule"] is None:
        return False
    return any(sum(1 for d, _ in p if d < day) >= PLACE_DAYS for _, p in _resolve_place(tell, place, lookup))


def _run_start(tell, pts, day, cap=90):
    """The day the current run of firings began: walk back from `day` while the gaps between firing days stay within QUIET
    days (an episode, as the record counts them), at most `cap` days."""
    d = start = dt.date.fromisoformat(day)
    quiet = 0
    for _ in range(cap):
        d -= dt.timedelta(days=1)
        if fires(tell, pts, d.isoformat())[0]:
            start, quiet = d, 0
        else:
            quiet += 1
            if quiet >= QUIET:   # QUIET quiet days end an episode, as _episodes counts them
                break
    return start.isoformat()


def evaluate_places(lookup, places, today=None, record=None):
    """{(kind, id): [tripwire rows]} for every place: the rows of evaluate() for the tripwires that belong to the place's kind,
    plus tested (the tripwire has a record on the theatre history) and the place's own record. on is None where the place does
    not watch the tripwire ("Not watched here", never "off"). places: [(kind, id)], ids as the series use them (iso3 lower
    case, site id, lane id)."""
    today = today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    record = record if record is not None else load_record()
    per = (record.get("places") or {}).get("per_place") or {}
    out = {}
    for kind, pid in places:
        rows = []
        for tell in TELLS:
            if tell.get("place") != kind:
                continue
            on, day, sid, since = None, None, None, None
            if watched_place(tell, pid, lookup, today):
                pts = _resolve_place(tell, pid, lookup)
                d = dt.date.fromisoformat(today)
                for i in range(WINDOW):
                    dd = (d - dt.timedelta(days=i)).isoformat()
                    ok, s_ = fires(tell, pts, dd)
                    if ok:
                        day, sid = dd, s_           # the newest firing, as evaluate() gives it
                        break
                on = day is not None
                if on:
                    since = _run_start(tell, pts, day)
            rows.append({"id": tell["id"], "n": tell["name"], "on": on, "date": day, "since": since, "src": sid, "says": tell["says"],
                         "cases": tell["cases"], "note": tell.get("note", ""), "rec": (record.get("tells") or {}).get(tell["id"]),
                         "tested": bool((record.get("tells") or {}).get(tell["id"])),
                         "record": (per.get(tell["id"]) or {}).get(pid)})
        out[(kind, pid)] = rows
    return out


def rollup(theatre, place_rows, members, lanes, sites, names=None):
    """The theatre's tripwire rows rolled up from its places: on when on for any core member (country tripwires), any of its
    lanes (lane tripwires) or any of its watched sites (site tripwires), with place set to the place that set it off (the
    newest firing; ties by name). Parties and neighbours never set a theatre's tripwire. Written beside today's rows until
    phase 5b. members: the core members' iso3 (lower case); lanes, sites: ids; names: {id: name} for the row's line."""
    names = names or {}
    of = {"country": list(members), "lane": list(lanes), "site": list(sites)}
    out = []
    for tell in TELLS:
        kind = tell.get("place")
        mine = [(pid, r) for pid in of.get(kind, []) for r in place_rows.get((kind, pid), []) if r["id"] == tell["id"]]
        watched_by = [pid for pid, r in mine if r["on"] is not None]
        lit = sorted(((r["date"], names.get(pid, pid), pid, r["src"], r.get("since") or r["date"]) for pid, r in mine if r["on"]),
                     key=lambda x: (x[0], x[1]))
        row = {"id": tell["id"], "n": tell["name"], "kind": kind, "on": (bool(lit) if watched_by else None), "date": None,
               "src": None, "place": None, "watched": len(watched_by)}
        if lit:
            d, nm, pid, src, since = lit[-1]
            sd = dt.date.fromisoformat(since)
            row.update(date=d, src=src, place={"kind": kind, "id": pid, "name": nm}, line=f"On in {nm} since {sd.day} {sd.strftime('%b')}")
        out.append(row)
    return out


def apply_rollup(theatres, rolled, record=None):
    """K9: each theatre's tripwire rows (dashboard theatre_json "tells") take on, date, place and line from the roll-up where the
    roll-up reads that tripwire (on is not None). Rows the roll-up does not read stay the theatre's own. `rec` stays the box
    rule's record summed over every theatre, the same in every theatre file (the Record page sums it); a rolled row also carries
    the roll-up's own record over the same years as `place_rec` (tells_record.json places.rollup[tripwire][theatre].places),
    rec_of "places", or rec_of "box" where the roll-up has none yet, so the page says the record is the box rule's. -> rows changed."""
    record = load_record() if record is None else record
    roll_rec = (record.get("places") or {}).get("rollup") or {}
    n = 0
    for t, rows in rolled.items():
        th = theatres.get(t)
        if not th:
            continue
        by = {r["id"]: r for r in rows}
        for x in th.get("tells") or []:
            r = by.get(x.get("id"))
            if r is None or r.get("on") is None:
                continue
            x.update(on=bool(r["on"]), date=r.get("date"), place=r.get("place"), line=r.get("line"), rolled=True)
            own = ((roll_rec.get(x["id"]) or {}).get(t) or {}).get("places")
            if own:
                x.update(place_rec={k: own.get(k) for k in ("episodes", "hits", "without", "first", "last")}, rec_of="places")
            else:
                x["rec_of"] = "box"
            n += 1
    return n


def load_record(path=None):
    try:
        with open(path or RECORD) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- record on the stored history
def read_events():
    ev = []
    for fn in ("events.csv",):
        try:
            with open(os.path.join(DATA, fn), newline="") as f:
                for r in csv.DictReader(f):
                    ev += [(r["theatre"], r["date"])] + [(s, r["date"]) for s in C.sites(r.get("site_theatre"))]
        except OSError:
            pass
    return sorted(set(ev))


def replay(tell, theatre, lookup, events):
    """Every day the tell's history covers, in order: -> dict(episodes, hits, events, caught, first, last).
    An episode is a run of firing days after 7 quiet ones; a hit is an episode with an event in this theatre within
    7 days of its first day. caught counts the events (inside the covered span) with an episode starting in the 7 days before."""
    pts = _resolve(tell, theatre, lookup)
    days = sorted({d for _, p in pts for d, _ in p})
    if tell["rule"] is None or len(days) < 120:
        return None
    first, last = days[59], days[-1]       # the first 60 days only build the baselines
    evd = [dt.date.fromisoformat(d) for t, d in events if t == theatre and first <= d <= last]
    starts, quiet, d = [], QUIET, dt.date.fromisoformat(first)
    end = dt.date.fromisoformat(last)
    while d <= end:
        ok, _ = fires(tell, pts, d.isoformat())
        if ok and quiet >= QUIET:
            starts.append(d)
        quiet = 0 if ok else quiet + 1
        d += dt.timedelta(days=1)
    hits = sum(any(0 < (e - s).days <= WINDOW for e in evd) for s in starts)
    caught = sum(any(0 < (e - s).days <= WINDOW for s in starts) for e in evd)
    return {"episodes": len(starts), "hits": hits, "events": len(evd), "caught": caught, "first": first, "last": last,
            "starts": [s.isoformat() for s in starts]}


def history_lookup():
    """Series id -> the longest stored daily history: the live build's cache or its own history, seeded with the archive."""
    import store

    def get(sid):
        pts = store.cache_load(sid)
        if not pts:
            live = store.daily(sid)
            if sid.startswith("state_dep_"):
                live = store.daily("state_dep_main_" + sid[len("state_dep_"):])
                arch = store.backfill(sid) or store.backfill("state_od_" + sid[len("state_dep_"):])
                first = live[0][0] if live else "9999"
                return [(d, v) for d, v in arch if d < first] + live
            if sid.startswith("state_") and sid[len("state_"):] in C.THEATRES:
                live = store.daily("state_main_" + sid[len("state_"):])
            pts = store.seed(sid, live)
        return [(d[:10], v) for d, v in pts]
    return get


def record(write=True):
    get = history_lookup()
    ev = read_events()
    per, tot = {}, {}
    for tell in TELLS:
        rows = {}
        for t in C.THEATRES:
            if t == "global":
                continue
            r = replay(tell, t, get, ev)
            if r:
                rows[t] = r
        per[tell["id"]] = rows
        if rows:
            agg = {k: sum(r[k] for r in rows.values()) for k in ("episodes", "hits", "events", "caught")}
            agg["first"] = min(r["first"] for r in rows.values())
            agg["last"] = max(r["last"] for r in rows.values())
            agg["theatres"] = len(rows)
            tot[tell["id"]] = agg
    out = {"made": dt.date.today().isoformat(), "window": WINDOW, "events": sum(1 for _ in open(os.path.join(DATA, "events.csv"))) - 1, "tells": tot, "per_theatre": per}
    old = load_record().get("places")
    if old:      # the places section is `tells.py places`' (refit.yml runs it next); a theatre replay carries it over
        out["places"] = old
    if write:
        with open(RECORD, "w") as f:
            json.dump(out, f, indent=1)
        _report(out)
    return out


def place_events():
    """-> ({iso3: [event dates]}, {lane id: [event dates]}) from event_scope.csv's where and areas lists (';' separated)."""
    by_c, by_l = {}, {}
    try:
        with open(os.path.join(DATA, "event_scope.csv"), newline="") as f:
            for r in csv.DictReader(f):
                d = dt.date.fromisoformat(r["date"])
                for c in (r.get("where") or "").split(";"):
                    if c.strip():
                        by_c.setdefault(c.strip(), []).append(d)
                for a in (r.get("areas") or "").split(";"):
                    if a.strip():
                        by_l.setdefault(a.strip(), []).append(d)
    except OSError:
        pass
    return by_c, by_l


def _fire_days(tell, pts):
    """The days the tell's rule holds at a place, from the day the place first watches it (its PLACE_DAYS-th day of
    series), as replay() walks a theatre: -> (first, last, [firing days]) or None with under 120 days."""
    days = sorted({d for _, p in pts for d, _ in p})
    if tell["rule"] is None or len(days) < 120:
        return None
    # from the day the place first watches it (PLACE_DAYS of data before it), so the record counts only the days the page
    # would show the tripwire as watched
    first, last = dt.date.fromisoformat(days[PLACE_DAYS]), dt.date.fromisoformat(days[-1])
    out, d = [], first
    while d <= last:
        if fires(tell, pts, d.isoformat())[0]:
            out.append(d)
        d += dt.timedelta(days=1)
    return first, last, out


def _episodes(fired, evd, first, last):
    """Episodes (a firing after QUIET quiet days) and hits (an event within WINDOW days after an episode's first day) from
    firing days, as replay() counts them. evd None: no events are watched at the place, so hits is None."""
    fired = sorted(set(fired))
    starts, prev = [], None
    for d in fired:
        if prev is None or (d - prev).days > QUIET:
            starts.append(d)
        prev = d
    if evd is None:
        return {"episodes": len(starts), "hits": None, "without": None, "days": len(fired), "first": first.isoformat(),
                "last": last.isoformat()}
    ev = [e for e in evd if first <= e <= last]
    hits = sum(any(0 < (e - s).days <= WINDOW for e in ev) for s in starts)
    return {"episodes": len(starts), "hits": hits, "without": len(starts) - hits, "days": len(fired), "first": first.isoformat(),
            "last": last.isoformat()}


def record_places(lookup, countries, sites, theatres, write=True, record_path=None):
    """The record's places section (TRIPWIRES_BY_PLACE_PLAN.md, "The record" and "Rolling a theatre up"), added to
    tells_record.json without touching its theatre part. countries: iso3 (lower case); sites: bases.json rows; theatres:
    theatres.load(). Lanes have no series yet (K5 draws them), so their tripwires stay unwatched here."""
    o = load_record(record_path)
    by_c, _ = place_events()
    import theatres as T
    codebook = {c for t in T.watched(theatres) for c in T.members(t, d=theatres)}   # validate_country.members(): the 48
    th_ev = {}
    for t, d in read_events():
        th_ev.setdefault(t, []).append(dt.date.fromisoformat(d))
    site_th = {s["id"]: s.get("theatres") or [] for s in sites}
    places = [("country", c) for c in countries] + [("site", s["id"]) for s in sites]
    kinds, per, fired_at = {}, {}, {}
    for tell in TELLS:
        kind = tell.get("place")
        if kind not in ("country", "site") or tell["rule"] is None:
            continue
        agg = {"places": 0, "episodes": 0, "hits": 0, "without": 0, "days": 0, "events_watched": 0}
        for k, pid in places:
            if k != kind:
                continue
            pts = _resolve_place(tell, pid, lookup)
            fd = _fire_days(tell, pts)
            if not fd:
                continue
            first, last, fired = fd
            fired_at[(tell["id"], pid)] = fd
            if kind == "country":     # the codebook's countries have their events watched, an event or not
                evd = by_c.get(pid.upper(), []) if pid.upper() in codebook else None
            else:
                evd = sorted({e for t in site_th.get(pid, []) for e in th_ev.get(t, [])})
            r = _episodes(fired, evd, first, last)
            per.setdefault(tell["id"], {})[pid] = {"episodes": r["episodes"], "hits": r["hits"], "without": r["without"], "first": r["first"]}
            agg["places"] += 1
            agg["episodes"] += r["episodes"]
            agg["days"] += r["days"]
            if r["hits"] is not None:
                agg["events_watched"] += 1
                agg["hits"] += r["hits"]
                agg["without"] += r["without"]
        if agg["places"]:
            kinds.setdefault(tell["id"], {})[kind] = agg
    # each theatre's roll-up over its core members (country tripwires) or its sites (site tripwires), beside today's box
    roll = {}
    for t, m in theatres["theatres"].items():
        for tell in TELLS:
            kind = tell.get("place")
            ids = ([c.lower() for c in m.get("core", [])] if kind == "country" else
                   [s["id"] for s in sites if t in (s.get("theatres") or [])] if kind == "site" else [])
            got = [fired_at[(tell["id"], i)] for i in ids if (tell["id"], i) in fired_at]
            box = ((o.get("per_theatre") or {}).get(tell["id"]) or {}).get(t)
            if not got and not box:
                continue
            row = {"box": None if not box else {"episodes": box["episodes"], "hits": box["hits"], "without": box["episodes"] - box["hits"],
                                                 "first": box["first"], "last": box["last"]}}
            if got:
                first, last = min(g[0] for g in got), max(g[1] for g in got)
                if box:      # over the same years as the box, so the two compare
                    first, last = max(first, dt.date.fromisoformat(box["first"])), min(last, dt.date.fromisoformat(box["last"]))
                fired = [d for g in got for d in g[2] if first <= d <= last]
                row["places"] = _episodes(fired, th_ev.get(t, []), first, last) if first <= last else None
                row["watched"] = len(got)
            else:
                row["places"], row["watched"] = None, 0
            roll.setdefault(tell["id"], {})[t] = row
    o["places"] = {"made": dt.date.today().isoformat(), "kinds": kinds, "per_place": per, "rollup": roll}
    if write:
        with open(record_path or RECORD, "w") as f:
            json.dump(o, f, indent=1)
        _report(o)
    return o


def _report(o):
    L = ["# Timing tells: their record on our history", "",
         f"Generated by `warwatch/tells.py record` on {o['made']}. Events: `warwatch/data/events.csv` ({o['events']} in all). "
         f"A tell **fires** on a day its rule holds; an **episode** is a run of firing days after {QUIET} quiet ones. "
         f"A **hit** is an episode with an event in the same theatre within {o['window']} days of its first day; **caught** counts events with an episode starting in the {o['window']} days before. "
         "The rules are fixed by hand from the cases analysts cite (assessment part 1), not fitted, so this record is their first test, not a tuning set.", "",
         "| Tell | History | Theatres | Episodes | Followed by an event | Events in span | Events caught |", "|---|---|---|---|---|---|---|"]
    for tell in TELLS:
        a = o["tells"].get(tell["id"])
        if not a:
            L.append(f"| {tell['name']} | none yet | | | | | |")
            continue
        L.append(f"| {tell['name']} | {a['first']} to {a['last']} | {a['theatres']} | {a['episodes']} | {a['hits']} | {a['events']} | {a['caught']} |")
    L += ["", "Per theatre, episode start days are in `warwatch/data/tells_record.json`. The live page carries the pooled line above for each tell."]
    L += _report_places(o.get("places"))
    with open(os.path.join(os.path.dirname(HERE), "docs", "TELLS.md"), "w") as f:
        f.write("\n".join(L) + "\n")


def _report_places(pl):
    """docs/TELLS.md's tables per place kind and the theatre roll-up beside today's box (TRIPWIRES_BY_PLACE_PLAN.md)."""
    if not pl:
        return []
    names = {t["id"]: t["name"] for t in TELLS}
    L = ["", "## Tripwires at their own place", "",
         f"Generated by `warwatch/tells.py places` on {pl['made']} (docs/TRIPWIRES_BY_PLACE_PLAN.md). Each tripwire is replayed at the place "
         "it belongs to, with the same rules, windows and episodes. A country hit is an event within the window whose `where` list "
         "(`event_scope.csv`) holds the country; countries outside the codebook's theatres have no events watched, so only their episodes count. "
         "A site hit is an event in the site's theatre. Sea lanes have no series yet, so their tripwires are not watched.", ""]
    for kind, word in (("country", "Countries"), ("site", "Sites")):
        L += [f"### {word}", "", "| Tripwire | Places watching | With events watched | Episodes | Followed by an event | Without one | Firing days |",
              "|---|---|---|---|---|---|---|"]
        for tell in TELLS:
            if tell.get("place") != kind:
                continue
            a = (pl["kinds"].get(tell["id"]) or {}).get(kind)
            if not a:
                L.append(f"| {names[tell['id']]} | none yet | | | | | |")
                continue
            L.append(f"| {names[tell['id']]} | {a['places']} | {a['events_watched']} | {a['episodes']} | {a['hits']} | {a['without']} | {a['days']} |")
        L.append("")
    L += ["### Theatres: today's box beside the roll-up from their places", "",
          "Reported, not a gate: a tripwire never sets a level. The roll-up is on when any core member (country tripwires) or watched "
          "site (site tripwires) is on, over the same years as the box. Theatre pages keep the box until phase 5b.", "",
          "| Tripwire | Theatre | Box: episodes | Box: followed | Roll-up: places | Roll-up: episodes | Roll-up: followed |", "|---|---|---|---|---|---|---|"]
    for tell in TELLS:
        for t, r in sorted((pl["rollup"].get(tell["id"]) or {}).items()):
            b, p = r.get("box"), r.get("places")
            L.append(f"| {names[tell['id']]} | {t} | {b['episodes'] if b else ''} | {b['hits'] if b else ''} | {r.get('watched', 0)} | "
                     f"{p['episodes'] if p else ''} | {p['hits'] if p else ''} |")
    return L


# ---------------------------------------------------------------- forward record
FIELDS = ["date", "theatre", "tell", "on", "fired", "src", "prev_hash", "hash"]


def _digest(prev, row):
    return hashlib.sha256((prev + "|" + "|".join(str(row[k]) for k in FIELDS[:-2])).encode()).hexdigest()


def forward_append(tells, day=None, path=None):
    """Once per UTC day (the first build of the day), every watched tell's state, hash-chained like forward/log.csv."""
    path = path or FORWARD
    day = day or dt.datetime.now(dt.timezone.utc).date().isoformat()
    old = []
    try:
        with open(path, newline="") as f:
            old = list(csv.DictReader(f))
    except OSError:
        pass
    if old and old[-1]["date"] >= day:
        return 0
    prev = old[-1]["hash"] if old else "0" * 64
    rows = [{"date": day, "theatre": t, "tell": r["id"], "on": int(bool(r["on"])), "fired": r["date"] or "", "src": r["src"] or ""}
            for t, lst in tells.items() for r in lst if r["on"] is not None]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        if not old:
            w.writeheader()
        for r in rows:
            r["prev_hash"] = prev
            r["hash"] = prev = _digest(prev, r)
            w.writerow(r)
    return len(rows)


# ---------------------------------------------------------------- forward record of tripwires at their own place
FORWARD_PLACE = os.path.join(os.path.dirname(HERE), "forward", "tells_place.csv")
PLACE_FIELDS = ["day", "kind", "place", "tell", "src", "prev_hash", "hash"]


def _pdigest(prev, row):
    return hashlib.sha256((prev + "|" + "|".join(str(row[k]) for k in PLACE_FIELDS[:-2])).encode()).hexdigest()


def forward_place_append(place_rows, day=None, path=None):
    """Once per UTC day: one row per place and tripwire that is on (day,kind,place,tell,src), then one closing row
    (day,*,*,*,) so a day with nothing on is told apart from a day not run. Hash-chained like forward/tells.csv. -> rows."""
    path = path or FORWARD_PLACE
    day = day or dt.datetime.now(dt.timezone.utc).date().isoformat()
    old = []
    try:
        with open(path, newline="") as f:
            old = list(csv.DictReader(f))
    except OSError:
        pass
    if old and old[-1]["day"] >= day:
        return 0
    prev = old[-1]["hash"] if old else "0" * 64
    rows = [{"day": day, "kind": kind, "place": pid, "tell": r["id"], "src": r["src"] or ""}
            for (kind, pid), lst in sorted(place_rows.items()) for r in lst if r["on"]]
    rows.append({"day": day, "kind": "*", "place": "*", "tell": "*", "src": ""})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, PLACE_FIELDS)
        if not old:
            w.writeheader()
        for r in rows:
            r["prev_hash"] = prev
            r["hash"] = prev = _pdigest(prev, r)
            w.writerow(r)
    return len(rows)


def forward_place_verify(path=None):
    """-> (rows, problem or None): the chain of forward/tells_place.csv holds (a missing file is an empty chain)."""
    path = path or FORWARD_PLACE
    try:
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
    except OSError:
        return 0, None
    prev = "0" * 64
    for i, r in enumerate(rows):
        if r["prev_hash"] != prev or _pdigest(prev, r) != r["hash"]:
            return len(rows), f"row {i + 2} breaks the chain"
        prev = r["hash"]
    return len(rows), None


def place_ids():
    """[(kind, id)] for every country, sea lane and watched site."""
    import countries as K
    import contract
    return ([("country", r["iso3"].lower()) for r in K.load()] + [("lane", lid) for lid in contract._theatre_map()["lanes"]] +
            [("site", b["id"]) for b in contract._bases()])


if __name__ == "__main__":
    cmd = (sys.argv[1:] or ["record"])[0]
    if cmd == "record":
        o = record()
        print(json.dumps(o["tells"], indent=1))
    elif cmd == "places":     # the places section only: the theatre part of the record and of docs/TELLS.md stays as it is
        import contract
        import countrysignals as CS
        import placeseries as PS
        import theatres as TH
        rec = CS.load(days=5000)
        get = PS.lookup(record=rec, store_get=history_lookup(), sites=PS._site_series())
        o = record_places(get, [i for k, i in place_ids() if k == "country"], contract._bases(), TH.load())
        print(json.dumps(o["places"]["kinds"], indent=1))
    else:
        sys.exit(__doc__)
