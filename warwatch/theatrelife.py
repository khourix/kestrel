"""Theatres that run themselves (docs/ROLLUP_PLAN.md, "Theatres without sign-off", written on 21 December 2026 before any
rule was run). Standard library only.

data/theatres.json stays the base. Each day the build checks four written rules and appends what changed to
forward/theatre/life.csv, a hash-chained record that is never edited by hand:

  confirmed  a provisional or emerging theatre, 30 days after it opened, once every core member is seen at least fairly
  opened     a country outside every theatre (as core or party) at Watch or above on 7 of the last 10 days, with fighting
             (25 or more UCDP state-based deaths in 12 months, or ACLED political violence above twice its usual and 10 or
             more events) that crosses a border (country_links): an emerging theatre opens with the country, and any other
             outside country the same armed group fights in, as its core. A country whose fighting stays inside its borders
             has its own page and needs no theatre; one whose armed group also fights in a theatre's country belongs to that
             theatre. With no link data nothing opens
  closed     a theatre the rule opened, after 60 days in a row with no core member at Watch or above
  members    on the first run of each month, an emerging, provisional or confirmed theatre takes as parties the states whose
             governments fought in a core member in UCDP's events of the last 12 months (25 or more deaths); core members
             are never removed, and the 17 theatres the codebook watched since 2018 are never touched

theatres.load() applies the record on top of theatres.json. Anthony's word wins: a theatre with "hand": true in theatres.json
is never changed by a rule, and a hand entry with "status": "closed" keeps a theatre closed (or never opened).
"""
import copy
import csv
import datetime as dt
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RECORD = os.path.join(ROOT, "forward", "theatre", "life.csv")
READINGS = os.path.join(ROOT, "forward", "country", "reading.csv")
CHANCES = os.path.join(ROOT, "forward", "country", "log.csv")
WEIGHTS = os.path.join(HERE, "data", "country_weights.json")
FIELDS = ["day", "theatre", "change", "name", "core", "party", "spillover", "why", "prev_hash", "hash"]
CHANGES = ("confirmed", "opened", "closed", "members")

# The thresholds, fixed in ROLLUP_PLAN.md before the first run
CONFIRM_DAYS = 30
OPEN_WINDOW, OPEN_DAYS = 10, 7
CLOSE_DAYS = 60
FIGHT_UCDP_12M = 25
FIGHT_ACLED_TIMES, FIGHT_ACLED_MIN = 2, 10
PARTY_DEATHS = 25
UP = ("Watch", "Elevated", "Critical")
SEEN = ("good", "fair")
# The escalation chance's lines (docs/ROLLUP.md, round 2: the fit years' calm days at 90%, 95% and 99%), used only when
# country_weights.json says "level_source": "chance"
CHANCE_LINES = ((0.099, "Critical"), (0.027, "Elevated"), (0.010, "Watch"))
# Round 1's theatre roll-up (R3): the population-weighted mean of the core members' readings, with these lines
ROLLUP_LINES = ((92.0, "Critical"), (65.5, "Elevated"), (48.4, "Watch"))


def _split(v):
    return [x for x in (v or "").split(";") if x]


def read(path=None):
    try:
        with open(path or RECORD, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def apply(d, rows=None):
    """theatres.json's dict with the record's changes applied, in order. Hand theatres are never changed; a hand theatre whose
    status is closed is dropped. d itself is not changed."""
    d = copy.deepcopy(d)
    th = d["theatres"]
    hand = {t for t, m in th.items() if m.get("hand")}
    for r in read() if rows is None else rows:
        t, ch = r["theatre"], r["change"]
        if t in hand:
            continue
        if ch == "opened" and t not in th:
            th[t] = {"name": r["name"], "core": _split(r["core"]), "party": _split(r["party"]),
                     "spillover": _split(r["spillover"]), "lanes": [], "status": "emerging", "opened": r["day"], "auto": True}
        elif t not in th:
            continue
        elif ch == "confirmed":
            th[t]["status"] = "confirmed"
        elif ch == "closed":
            del th[t]
        elif ch == "members":
            for role in ("core", "party", "spillover"):
                th[t][role] = _split(r[role])
    for t in [t for t in hand if th[t].get("status") == "closed"]:
        del th[t]
    return d


def _digest(prev, row):
    body = "|".join(str(row[k]) for k in FIELDS[:-2])
    return hashlib.sha256((prev + "|" + body).encode()).hexdigest()


def append(changes, day, path=None):
    """Appends today's changes (dicts with theatre, change, name, core, party, spillover lists, why), once per UTC day.
    -> rows written."""
    path = path or RECORD
    old = read(path)
    if not changes or (old and old[-1]["day"] >= day):
        return 0
    prev = old[-1]["hash"] if old else "0" * 64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        if not old:
            w.writeheader()
        for c in changes:
            row = {"day": day, "theatre": c["theatre"], "change": c["change"], "name": c.get("name", ""),
                   **{k: ";".join(c.get(k) or []) for k in ("core", "party", "spillover")}, "why": c.get("why", "")}
            row["prev_hash"] = prev
            row["hash"] = prev = _digest(prev, row)
            w.writerow(row)
    return len(changes)


def chain_ok(path=None):
    prev = "0" * 64
    for r in read(path):
        if r["prev_hash"] != prev or _digest(prev, r) != r["hash"]:
            return False
        prev = r["hash"]
    return True


def level_source(path=None):
    try:
        with open(path or WEIGHTS, encoding="utf-8") as f:
            return json.load(f).get("level_source") or "reading"
    except (OSError, ValueError):
        return "reading"


def chance_level(p):
    for line, lv in CHANCE_LINES:
        if p >= line:
            return lv
    return "Normal"


def levels(source=None, readings=None, chances=None):
    """{iso3: {day: level}} from the country records: the reading's level (forward/country/reading.csv), or the escalation
    chance's (forward/country/log.csv, p_esc) when the level source is the chance."""
    out = {}
    if (source or level_source()) == "chance":
        for r in read(chances or CHANCES):
            if r.get("p_esc"):
                out.setdefault(r["iso3"], {})[r["date"]] = chance_level(float(r["p_esc"]))
    else:
        for r in read(readings or READINGS):
            out.setdefault(r["iso3"], {})[r["day"]] = r["level"]
    return out


def fighting(counts):
    """Fighting, from a country's Now counts (countrynow.now()'s "counts")."""
    c = counts or {}
    if (c.get("deaths_state_12m") or 0) >= FIGHT_UCDP_12M:
        return True
    ev, usual = c.get("acled_violence"), c.get("acled_usual")
    return ev is not None and usual is not None and ev >= FIGHT_ACLED_MIN and ev > FIGHT_ACLED_TIMES * usual


def _days(today, n):
    t = dt.date.fromisoformat(today)
    return [(t - dt.timedelta(days=k)).isoformat() for k in range(n)]


def slug(name, taken):
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "theatre"
    out, k = s, 2
    while out in taken:
        out, k = f"{s}_{k}", k + 1
    return out


def _list(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def step(today, d, lv, counts, sees, names, parties=None, raw=None, links=None):
    """Today's changes for the effective theatres d (apply()'s). lv: levels(); counts: {iso3: Now counts}; sees: {iso3: good,
    fair, poor or unknown}; names: {iso3: name}; parties: {iso3: [state iso3]} from party_states(), or None when it was not
    read (not the month's first run). raw: theatres.json as written, so a hand-closed id is never reopened. links:
    country_links()'s, as kept since the month's check; None when there is none, and then nothing opens."""
    th, out = d["theatres"], []
    hand_ids = {t for t, m in ((raw or {}).get("theatres") or {}).items() if m.get("hand")}
    up = lambda c, day: (lv.get(c) or {}).get(day) in UP
    for t, m in th.items():
        if m.get("hand") or not m.get("status"):
            continue
        opened = m.get("opened") or today
        age = (dt.date.fromisoformat(today) - dt.date.fromisoformat(opened)).days
        if m["status"] in ("provisional", "emerging") and age >= CONFIRM_DAYS and all(sees.get(c) in SEEN for c in m["core"]):
            out.append({"theatre": t, "change": "confirmed", "why": f"{age} days open; every core member seen at least fairly"})
        if m.get("auto") and age >= CLOSE_DAYS:
            last = _days(today, CLOSE_DAYS)
            have = all(any(day in (lv.get(c) or {}) for c in m["core"]) for day in last)
            if have and not any(up(c, day) for c in m["core"] for day in last):
                out.append({"theatre": t, "change": "closed", "why": f"no core member at Watch or above for {CLOSE_DAYS} days"})
                continue
        if parties is not None:
            new = sorted({p for c in m["core"] for p in parties.get(c, ())} - set(m["core"]) - set(m["spillover"]))
            if new and set(new) != set(m["party"]):
                keep = sorted(set(m["party"]) | set(new))
                if keep != sorted(m["party"]):
                    out.append({"theatre": t, "change": "members", "core": m["core"], "party": keep, "spillover": m["spillover"],
                                "why": "UCDP's events of the last 12 months: " + ", ".join(names.get(p, p) for p in new)})
    held = {c for m in th.values() for c in m["core"] + m["party"]}
    win = _days(today, OPEN_WINDOW)
    taken = set(th) | hand_ids
    for c in sorted(lv):
        if c in held or not fighting(counts.get(c)):
            continue
        n = sum(1 for day in win if up(c, day))
        if n >= OPEN_DAYS:
            link = (links or {}).get(c) or {}
            states, groups = link.get("states") or [], link.get("groups") or {}
            if not (states or groups) or set(groups) & held:   # inside its own borders, or part of a theatre that is open already
                continue
            core = [c] + sorted(groups)
            name = _list([names.get(x, x) for x in core])
            t = slug(name, set())
            if t in hand_ids:   # Anthony closed it, or keeps it by hand
                continue
            t = slug(name, taken)
            taken.add(t)
            held |= set(core)
            across = [f"{_list(sorted({g for gs in groups.values() for g in gs}))} fights in each"] if groups else []
            across += [f"the government of {_list([names.get(s, s) for s in states])} fights there"] if states else []
            out.append({"theatre": t, "change": "opened", "name": name, "core": core,
                        "party": sorted(set(states) - set(core)), "spillover": [],
                        "why": f"Watch or above on {n} of {OPEN_WINDOW} days, with fighting that crosses a border: " + "; ".join(across)})
    return out


def _gov(side, named):
    """UCDP's "Government of Ethiopia" -> ETH-style code via named(); a side that is not a government gives None."""
    m = re.match(r"\s*Government of (.+)", side or "")
    return named(m.group(1).strip()) if m else None


def party_states(events, named, today, months=12):
    """UCDP events -> {iso3 where fighting happened: [iso3 of each other state whose government fought there]}: state-based
    events (type 1) of the last `months` months, a pair counted once its deaths reach PARTY_DEATHS. named: UCDP country name
    -> iso3."""
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=int(months * 30.5))).isoformat()
    deaths = {}
    for e in events:
        if str(e.get("type_of_violence")) != "1" or str(e.get("date_start") or "")[:10] < cut:
            continue
        where = named(e.get("country") or "")
        if not where:
            continue
        for side in (e.get("side_a"), e.get("side_b")):
            for part in (side or "").split(","):
                g = _gov(part, named)
                if g and g != where:
                    deaths[(where, g)] = deaths.get((where, g), 0) + float(e.get("best") or 0)
    out = {}
    for (where, g), n in deaths.items():
        if n >= PARTY_DEATHS:
            out.setdefault(where, []).append(g)
    return {k: sorted(v) for k, v in out.items()}


def country_links(events, named, neighbours, today, months=12):
    """UCDP events -> {iso3: {"states": [iso3], "groups": {iso3: [armed group]}}}: how a country's fighting of the last `months`
    months crosses its borders. states: other states whose government fought there in state-based events, against the
    country's own government or an armed group; two foreign governments fighting each other off a third country's coast (as
    Iran, Israel and the US did near Sri Lanka in 2026) do not make it a side. groups: land neighbours where the same named
    armed group fights too. Each counts once its deaths reach PARTY_DEATHS, in both countries for a group. UCDP's codes for a
    side it could not name (XXX...) never link. neighbours: {iso3: set of iso3}."""
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=int(months * 30.5))).isoformat()
    states, groups = {}, {}
    for e in events:
        where = named(e.get("country") or "")
        if not where or str(e.get("date_start") or "")[:10] < cut:
            continue
        n = float(e.get("best") or 0)
        sides = [[p.strip() for p in (e.get(s) or "").split(",") if p.strip()] for s in ("side_a", "side_b")]
        govs = [[_gov(p, named) for p in side] for side in sides]
        foreign = [bool(side) and all(p.startswith("Government of ") for p in side) and where not in g for side, g in zip(sides, govs)]
        if str(e.get("type_of_violence")) == "1" and not all(foreign):
            for g in {x for side in govs for x in side if x and x != where}:
                states[(where, g)] = states.get((where, g), 0) + n
        for p in {p for side in sides for p in side}:
            if not re.match(r"Government of |XXX\d*|Civilians$|Supporters of ", p):
                by = groups.setdefault(p, {})
                by[where] = by.get(where, 0) + n
    out = {}
    at = lambda c: out.setdefault(c, {"states": [], "groups": {}})
    for (where, g), n in sorted(states.items()):
        if n >= PARTY_DEATHS:
            at(where)["states"].append(g)
    for p, by in sorted(groups.items()):
        real = sorted(c for c, n in by.items() if n >= PARTY_DEATHS)
        for c in real:
            for o in real:
                if o in neighbours.get(c, ()):
                    at(c)["groups"].setdefault(o, []).append(p)
    return out


def ucdp_events(manifests, repo, get=None, months=12, now=None):
    """Every event in the lake's UCDP candidate releases stored in the last `months` months."""
    import countrydata as D
    now = now or dt.datetime.now(dt.timezone.utc)
    cut = (now - dt.timedelta(days=int(months * 30.5))).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for p in manifests:
        with open(p, newline="", encoding="utf-8") as f:
            rows += [r for r in csv.DictReader(f) if r["source"] == "ucdp_candidate" and r["stored_at"] >= cut]
    events = []
    for r in rows:
        events += D.fetch(r, repo, get or D._get).get("events") or []
    return events


MONTHS_READ = os.path.join(HERE, "history", "theatre_members_read.txt")
LINKS = os.path.join(HERE, "history", "theatre_links.json")   # the month's country_links(), read every day by the opening rule


def links_kept(path=None):
    """country_links() as the month's check left it, or None when no check has kept any."""
    try:
        with open(path or LINKS, encoding="utf-8") as f:
            return json.load(f)["links"]
    except (OSError, ValueError, KeyError):
        return None


def first_run_of_month(today, mark=None):
    """True when this month's members check has not run: parties are read once a month (history/theatre_members_read.txt
    holds the last month read)."""
    try:
        with open(mark or MONTHS_READ, encoding="utf-8") as f:
            return f.read().strip() < today[:7]
    except OSError:
        return True


def update(today, sees, counts, rows, parties_fn=None, demo=False, path=None, base=None):
    """The day's run: checks the rules on the effective theatres and appends the changes (never in the demo). sees: {iso3: ...};
    counts: {iso3: Now counts}; rows: countries.load(); parties_fn: () -> (party_states(), country_links()), called on the
    month's first run, and once more when no links are kept. -> today's changes."""
    import theatres as T
    raw = base or T.load(raw=True)
    d = apply(raw, read(path))
    names = {r["iso3"]: r["name"] for r in rows}
    parties, mark, kept = None, None, LINKS
    if path is not None:
        mark, kept = (os.path.join(os.path.dirname(path), x) for x in ("members_read.txt", "links.json"))
    links = links_kept(kept)
    if parties_fn and (links is None or first_run_of_month(today, mark)):
        try:
            parties, links = parties_fn()
        except Exception as e:      # noqa: BLE001
            print("theatres: members check skipped:", str(e)[:160])
    changes = step(today, d, levels(), counts, sees, names, parties, raw, links)
    if not demo:
        append(changes, today, path)
        if parties is not None:
            with open(kept, "w", encoding="utf-8") as f:
                json.dump({"read": today, "links": links}, f, indent=1, sort_keys=True)
                f.write("\n")
        if parties is not None:   # the month's check ran, with or without a change: once a month
            with open(mark or MONTHS_READ, "w", encoding="utf-8") as f:
                f.write(today[:7] + "\n")
    return changes


def rollup_level(core, readings, pop):
    """Round 1's theatre roll-up (R3): (score, level) from the population-weighted mean of the core members' readings, or
    (None, None) when none is read. readings: {iso3: score or None}; pop: {iso3: population}."""
    xs = [(readings.get(c), pop.get(c, 0)) for c in core]
    xs = [(s, p) for s, p in xs if s is not None and p > 0]
    if not xs:
        return None, None
    s = sum(a * p for a, p in xs) / sum(p for _, p in xs)
    for line, lv in ROLLUP_LINES:
        if s >= line:
            return s, lv
    return s, "Normal"


def rollup_chance(core, chances):
    """A theatre's level from its core members' escalation chances: its most at-risk core country's chance, on the countries'
    own lines (CHANCE_LINES), so a theatre never reads below one of its core countries (as a region never reads below its
    worst theatre). Round 2's R6; R5, any member, differed little in the study (ROLLUP.md) but read a one-country theatre
    below its country. -> (chance, level), or (None, None) when no core member has a chance. chances: {iso3: p_esc}."""
    xs = [chances[c] for c in core if chances.get(c) is not None]
    if not xs:
        return None, None
    p = max(xs)
    return p, chance_level(p)


def one_country(m):
    """Whether a theatre is one country's (one core member), so its level is that country's."""
    return len(m["core"]) == 1


def member_levels(core, levels):
    """How many of a theatre's core countries stand at each level: {"n": countries, "Critical": 1, ...}, levels with none left
    out. levels: {iso3: level or None}."""
    out = {"n": len(core)}
    for lv in reversed(UP):
        n = sum(1 for c in core if levels.get(c) == lv)
        if n:
            out[lv] = n
    return out


def roll_theatres(res, esc, spec=None, regions=None):
    """Every theatre's level from its core members' escalation chances (Anthony, 21 December 2026): res["theatres"][t] keeps the
    level of its own reading as own_level. A one-country theatre takes its country's level (rollup, the chance; level_from
    "chance"). A theatre of several countries has no level ("", level_from "members"): the highest of its members' levels was
    at Watch or above on 75% of calm days, because one member at war for its own reasons colours the whole (ROLLUP.md,
    "Round 3"), and Anthony chose the same day to leave it uncoloured until a rule that counts only the theatre's own
    conflict passes. The regions and the world are rolled up again from the levels there are. -> (regions, global),
    engine.rollup's answer. A theatre whose members have no chance keeps its own level."""
    import config as C
    import engine
    import theatres as T
    spec = spec or T.load()
    for t, v in res["theatres"].items():
        m = spec["theatres"].get(t)
        if not m:
            continue
        p, lv = rollup_chance(m["core"], esc)
        if lv is None:
            continue
        v["own_level"] = v["level"]
        if one_country(m):
            v["level"], v["rollup"], v["level_from"] = lv, round(p, 5), "chance"
        else:
            v["level"], v["rollup"], v["level_from"] = "", None, "members"
    return engine.rollup(res["theatres"], regions if regions is not None else C.REGIONS)
