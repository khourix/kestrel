#!/usr/bin/env python3
"""The series a tripwire reads at its own place (docs/TRIPWIRES_BY_PLACE_PLAN.md, KESTREL_SPEC.md section 6.4). Standard
library only.

Ids put a dot between the source and the place (air_tanker.irq, bases_out.al_udeid), so they never collide with a theatre
series. This first part (K4) serves the series that exist today:

- From the country record (countrysignals): air_tanker.<iso3> (aerial tankers in the country's airspace, adsb backfill and
  the adsb-daily job), air_aircraft.<iso3> (aircraft heard, gpsjam), airspace_warn.<iso3> (restriction NOTAMs, the FAA pull).
  A count reads a read day with no row as 0, as the country reading does, and a series of one value all through (the
  source never saw the place) is no series: the place does not watch that tripwire.
- wave.<iso3>: the strike-wave series given to their countries (tzeva_israel on ISR, uaair_ukraine on UKR).
- bases_out.<site> and bases_in.<site>: each watched site's own state, 1 on days it reads out (or in), from the radar passes
  basewatch scores, before the theatre sums.
- state.<iso3> (the US level) and fcdo.<iso3> (1 on a day the UK updated its advice): written once a day from the advisories
  the build already reads (advice()), so they start empty and a place watches them after 90 days.

Departures, flights diverted, bizjets, EASA bulletins by country and the lane series are built in K4b and after.
"""
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

COUNTRY_FAMILIES = {"air_tanker": "air_tanker", "air_aircraft": "air_aircraft", "airspace_warn": "airspace_warn"}
WAVE = {"isr": "tzeva_israel", "ukr": "uaair_ukraine"}
ADVICE = ("state", "fcdo")


def _country_points(record, family, iso2):
    """The country record's daily points for one family and country, read days with no row as 0 (a count)."""
    vals, read = record
    import countrysignals as CS
    src = next(s for s, fs in CS.FIELDS.items() if family in fs)
    mine = vals.get(family, {}).get(iso2, {})
    return [(d, mine.get(d, 0.0)) for d in read.get(src, [])]


def _site_series(today=None):
    """{site id: (out points, in points)} replayed from the scored radar passes, one point a day from the site's first pass,
    as basewatch replays the theatre counts (alerts on, the main part)."""
    import basestudy as S
    import basewatch as B
    import contract
    sites = contract._bases()
    try:
        rows = S.load_scenes(live=B.SCENES)
    except (OSError, ValueError):
        return {}
    passes = S.site_passes(rows, sites)
    today = today or dt.datetime.now(dt.timezone.utc).date()
    out = {}
    for sid, p in passes.items():
        d, o, i = max(S.START, p[0][0]), [], []
        while d <= today:
            st = S.state_on(p, d)
            if st is not None:
                o.append((d.isoformat(), 1.0 if st == "out" else 0.0))
                i.append((d.isoformat(), 1.0 if st == "in" else 0.0))
            d += dt.timedelta(days=1)
        out[sid] = (o, i)
    return out


def lookup(record=None, store_get=None, sites=None, iso2_of=None):
    """-> get(series id) -> [(day, value)] for the place series above. record: countrysignals.load()'s (values, days read);
    store_get: a theatre-series lookup for the wave series (tells.history_lookup() or the build's series); sites:
    _site_series()'s dict; iso2_of: {iso3 lower: iso2}."""
    if iso2_of is None:
        import countries as K
        iso2_of = {r["iso3"].lower(): r["iso2"] for r in K.load()}
    cache = {}

    def get(sid):
        if sid in cache:
            return cache[sid]
        src, _, place = sid.partition(".")
        pts = []
        if src in COUNTRY_FAMILIES and record and place in iso2_of:
            pts = _country_points(record, COUNTRY_FAMILIES[src], iso2_of[place])
            if len({v for _, v in pts}) <= 1:
                pts = []     # one value all through: the source never saw the place (COUNTRY_LINES_PLAN.md, 20 December 2026)
        elif src == "wave" and place in WAVE and store_get:
            pts = store_get(WAVE[place]) or []
        elif src in ("bases_out", "bases_in") and sites and place in sites:
            pts = sites[place][0 if src == "bases_out" else 1]
        elif src in ADVICE:
            import store
            pts = [(d[:10], v) for d, v in store.daily(sid)]
        cache[sid] = pts
        return pts
    return get


def advice(pages, now=None, store_mod=None):
    """Once a UTC day, the US level (state.<iso3>) and whether the UK updated its advice that day (fcdo.<iso3>) for every
    country the advisories name. pages: countrydata.build's {id: body}. -> rows written."""
    import store
    store_mod = store_mod or store
    now = now or dt.datetime.now(dt.timezone.utc)
    day = now.date().isoformat()
    n = 0
    for cid, body in pages.items():
        for a in body.get("advice") or []:
            if a.get("gov") == "us" and a.get("level"):
                sid, v = f"state.{cid}", float(a["level"])
            elif a.get("gov") == "uk":
                sid = f"fcdo.{cid}"
                last_t, last_v = (store_mod.load(sid) or [("", 0.0)])[-1]
                last, upd = last_t[:10], (a.get("date") or "")[:10]
                # an update no build saw on its day (after that day's last row, or on a day no build ran) counts now
                v = 1.0 if upd == day or (last and (upd > last or (upd == last and last_v == 0))) else 0.0
            else:
                continue
            old = store_mod.load(sid)
            if old and old[-1][0][:10] >= day and (not sid.startswith("fcdo.") or old[-1][1] >= v):
                continue    # once a day; a UK update later in the day adds one more row, so the day reads above 0
            store_mod.append(sid, v, now.strftime("%Y-%m-%dT%H:%M"))
            n += 1
    return n
