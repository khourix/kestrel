"""Theatres as groups of countries and sea lanes, and events as where, who acted and which waters (standard library only).

data/theatres.json lists each theatre's members by role: core (where the fighting would happen), party (would fight mostly
from home), spillover (takes fire, refugees or closures), plus its sea lanes. data/event_scope.csv gives every event in
events.csv the countries where force was used, the countries that used it, and the lanes it touched. docs/THEATRES.md has
the rules. A theatre with "status": "provisional" opened on its "opened" date and waits for Anthony to confirm its members.
The page does not read this file yet; phase 5b (docs/THEATRE_ROUTES_PLAN.md) builds theatre chances from it in shadow.
"""
import csv
import datetime as dt
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
ROLES = ("core", "party", "spillover")
CODEBOOK_FROM = dt.date(2018, 1, 1)   # the codebook's first month (docs/EVENTS.md)
KINDS = ("inside", "cross_border", "sea_air", "wave")


def load(path=None, raw=False, record=None):
    """theatres.json with the self-running theatres' record applied (theatrelife.py): theatres confirmed, opened or closed by
    rule, and parties found in UCDP's events. raw=True gives the file as written; a path other than the default gives that
    file as written too, unless record names a record to apply."""
    with open(path or os.path.join(DATA, "theatres.json"), encoding="utf-8") as f:
        d = json.load(f)
    if raw or (path and record is None):
        return d
    import theatrelife
    return theatrelife.apply(d, theatrelife.read(record))


def countries(path=None):
    """ISO3 -> row of data/countries.csv."""
    with open(path or os.path.join(DATA, "countries.csv"), newline="", encoding="utf-8") as f:
        return {r["iso3"]: r for r in csv.DictReader(f)}


def problems(d=None, known=None):
    """What is wrong with theatres.json: unknown codes or lanes, a country in two roles of one theatre, an empty core."""
    d, known = d or load(), known or countries()
    out = []
    for lid, lane in d["lanes"].items():
        out += [f"lane {lid}: unknown country {c}" for c in lane["shores"] if c not in known]
    for t, m in d["theatres"].items():
        if not m["core"]:
            out.append(f"{t}: no core member")
        seen = {}
        for role in ROLES:
            for c in m[role]:
                if c not in known:
                    out.append(f"{t}: unknown country {c}")
                if c in seen:
                    out.append(f"{t}: {c} is both {seen[c]} and {role}")
                seen[c] = role
        out += [f"{t}: unknown lane {lane}" for lane in m["lanes"] if lane not in d["lanes"]]
    return out


def members(theatre, roles=ROLES, d=None):
    m = (d or load())["theatres"][theatre]
    return [c for r in roles for c in m[r]]


def watched(d=None):
    """The theatres the codebook has watched since it began: every theatre without a status. A provisional theatre is watched
    only from the day it opened (watched_from)."""
    return [t for t, m in (d or load())["theatres"].items() if not m.get("status")]


def provisional(m):
    """Whether a theatre still waits: provisional (from theatres.json) or emerging (opened by rule), not yet confirmed."""
    return m.get("status") in ("provisional", "emerging")


def watched_from(theatre, d=None):
    """The first day the codebook watched the theatre: January 2018 for the theatres it began with, the opening day for a
    provisional one. Its labels are unknown before this day, not zero."""
    m = (d or load())["theatres"][theatre]
    return dt.date.fromisoformat(m["opened"]) if m.get("status") else CODEBOOK_FROM


def theatres_of(iso3, d=None):
    """{theatre: role} for every theatre that holds the country."""
    d = d or load()
    return {t: r for t, m in d["theatres"].items() for r in ROLES if iso3 in m[r]}


SHORT_NAMES = {"DR Congo": "COD"}   # the one theatre whose name countries.csv does not carry


def pairs(d=None, rows=None):
    """{theatre: ISO3} for every theatre that carries its own country's name: Iran the theatre and Iran the country are one
    place, so the app gives them one page, at the theatre's address, and one Now (makeover step 4, 22 December 2026). The name
    decides, not the core: the theatre Israel has Palestine in its core as well, and Taiwan Strait is not the country Taiwan."""
    import config as C
    import countries as K
    d, rows = d or load(), rows or countries().values()
    by_iso2, index = {r["iso2"]: r["iso3"] for r in rows}, K.names_index(rows)
    out = {}
    for t, m in d["theatres"].items():
        name = (C.THEATRES.get(t) or {}).get("name") or m.get("name") or ""
        iso3 = SHORT_NAMES.get(name) or by_iso2.get(index.get(K.norm(name)))
        if iso3 in m["core"] and iso3 not in out.values():
            out[t] = iso3
    return out


def kind(where, acting, areas):
    """inside, cross_border, sea_air or wave, from the three lists. A wave hits three or more countries; an event with a lane
    and fewer is at sea or in the air; force used by or on more than one country is across a border."""
    if len(where) >= 3:
        return "wave"
    if areas:
        return "sea_air"
    if len(set(where) | set(acting)) >= 2:
        return "cross_border"
    return "inside"


def scope(path=None, events_path=None):
    """Every event: date, theatre (as filed in events.csv), description, type (from events.csv), where, acting, areas (lists)
    and kind. The two files hold the same events in the same order; a mismatch is an error, never a guess."""
    split = lambda v: [x for x in (v or "").split(";") if x]
    with open(path or os.path.join(DATA, "event_scope.csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    with open(events_path or os.path.join(DATA, "events.csv"), newline="", encoding="utf-8") as f:
        events = list(csv.DictReader(f))
    if len(rows) != len(events):
        raise ValueError(f"event_scope.csv has {len(rows)} rows, events.csv {len(events)}")
    for r, e in zip(rows, events):
        if (r["date"], r["description"]) != (e["date"], e["description"]):
            raise ValueError(f"event_scope.csv is out of step with events.csv at {e['date']} {e['description'][:40]}")
        r["type"] = e["type"]
        r["where"], r["acting"], r["areas"] = split(r["where"]), split(r["acting"]), split(r["areas"])
        r["kind"] = kind(r["where"], r["acting"], r["areas"])
    return rows


def touches(event, theatre, d=None):
    """Does the event label this theatre? Yes when force was used in a core member or by one; when a member of the theatre
    (core or party) used it in a spillover member; when it touched one of the theatre's lanes; or when a party ran a named
    exercise wholly on the theatre's members' ground (the codebook's exercise type is a show of force at the theatre: Zapad,
    held in Belarus and Russia, counts for Ukraine and the eastern flank; China's Taiwan drills do not count for the South
    China Sea). A party's force used elsewhere does not count: the United States striking the Houthis says nothing about
    Venezuela, and Japan's own events say nothing about Taiwan unless a Taiwan member caused them."""
    m = (d or load())["theatres"][theatre]
    where, acting, held = set(event["where"]), set(event["acting"]), set(m["core"] + m["party"] + m["spillover"])
    return bool(where & set(m["core"]) or acting & set(m["core"])
                or (where & set(m["spillover"]) and acting & set(m["core"] + m["party"]))
                or set(event["areas"]) & set(m["lanes"])
                or (event.get("type") == "exercise" and acting & set(m["party"]) and where and where <= held))


def labelled(event, d=None):
    """The theatres an event labels, each once."""
    d = d or load()
    return sorted(t for t in d["theatres"] if touches(event, t, d))


def country_dates(iso3, target="hit", events=None):
    """Dates of the events a country is labelled with: 'hit' (force used on it) or 'acting' (it used force)."""
    key = {"hit": "where", "acting": "acting"}[target]
    return sorted({e["date"] for e in (events or scope()) if iso3 in e[key]})


def theatre_dates(theatre, events=None, d=None):
    d = d or load()
    return sorted({e["date"] for e in (events or scope()) if touches(e, theatre, d)})
