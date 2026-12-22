"""What changed for every place (KESTREL_SPEC.md 5.9, 6.7), from a daily snapshot. Standard library only.

The build keeps one row per place a day in history/places/<year>.csv (day,kind,id,level,now,tw,advice): append only, merged by
union like the other history files (.gitattributes). The first build after 00:00 UTC writes it, labelled with the day it closes
(yesterday), and only then reads the last 7 days, so yesterday's close is always among them and a change keeps the day it was
first seen on (review of K8c). It is history, not a forward record: not hash-chained, never edited. changes() compares today's
places with each of the last 7 days and gives one change per place and kind, newest first. contract.py exposes these as
contract.snapshot and contract.changes.

"" is a value that was not read; it is skipped, never a change, so a feed down at midnight neither ends nor delays a move. Now is
"none" when read with no word. A level is read only while it is shown, so the day the country gate passes is not 250 changes,
and a country's Now move on or before config.COUNTRY_NOW_SINCE (the day K3b switches the rule on) is left out for the same
reason, as are a theatre's around config.THEATRE_NOW_SINCE (the day its Now began to come from its members) and a country's
level move around config.LEVEL_CHANCE_SINCE (the day levels switched to the escalation chance). Official alerts are in the
feed already (countrydata.alert_feed) and are not snapshotted.
"""
import csv
import datetime as dt
import io
import os

import config as C

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.environ.get("WARWATCH_HISTORY", os.path.join(HERE, "history")), "places")
COLS = ("day", "kind", "id", "level", "now", "tw", "advice")
KIND = {"t": "theatre", "c": "country", "l": "lane", "s": "site"}
WHAT = ("level", "now", "tripwire", "advice")   # the order of one day's changes for one place
DAYS = 7
WORLD_MAX = 60
LEVEL_WORD = {"Normal": "Steady"}
WARNING_WORD = {"Normal": "Steady", "Elevated": "Warning", "Critical": "Flaring up"}     # a theatre's (warning.WORD)
RANK = {"Normal": 0, "Watch": 1, "Elevated": 2, "Critical": 3}
NOW_WORD = {"war": "War", "strikes": "Strikes", "tension": "Tension"}
NOW_START = {"war": "is now at war", "strikes": "now has strikes under way", "tension": "is now under tension"}
NOW_END = {"war": "is no longer at war", "strikes": "no longer has strikes under way", "tension": "is no longer under tension"}
NOW_RANK = {"": 0, "tension": 1, "strikes": 2, "war": 3}


def rows_of(places, index=None):
    """Today's snapshot rows (without the day) from places.json's rows; advice from countries.json's rows (index). A provisional
    theatre carries nothing and is left out."""
    adv = {c.get("id"): c.get("advice") for c in index or []}
    out = []
    for r in places:
        if r.get("p") or r.get("k") not in KIND:
            continue
        kind = KIND[r["k"]]
        a = adv.get(r["id"]) if kind == "country" else None
        # places.json leaves now out when it was not read (Now skipped) and writes null for read with no word
        now = (r.get("now") or "none") if "now" in r else ""
        out.append({"kind": kind, "id": r["id"], "level": r.get("lv") or "", "now": now,
                    "tw": "" if r.get("tw") is None else str(r["tw"]), "advice": "" if a is None else str(a)})
    return out


def _path(root, year):
    return os.path.join(root, f"{year}.csv")


def _has_day(path, day):
    """Whether the year file already holds a row for this day: its last 256 KB is read, which holds more than a day of rows."""
    if not os.path.exists(path):
        return False
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 262144))
        return ("\n" + day + ",").encode() in b"\n" + f.read()


def snapshot(places, index, day, root=ROOT):
    """Appends a row per place to history/places/<year>.csv for `day`, the day the rows close (contract.changes passes yesterday),
    once (the first build after 00:00 UTC). -> rows appended (0 when the day is there already)."""
    path = _path(root, day[:4])
    if _has_day(path, day):
        return 0
    rows = [dict(r, day=day) for r in rows_of(places, index)]
    os.makedirs(root, exist_ok=True)
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLS, lineterminator="\n")
    if new:
        w.writeheader()
    w.writerows(rows)
    with open(path, "a", encoding="utf-8", newline="") as f:
        f.write(buf.getvalue())
    return len(rows)


def load(today, days=DAYS, root=ROOT):
    """-> {day: {(kind, id): row}} for the `days` days before today, from this year's file and last year's when the window crosses
    1 January. A place written twice on one day (two runs merged by union) keeps its last row."""
    t = dt.date.fromisoformat(today)
    want = {(t - dt.timedelta(days=k)).isoformat() for k in range(1, days + 1)}
    out = {}
    for year in sorted({d[:4] for d in want}):
        path = _path(root, year)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("day") in want and r.get("kind") and r.get("id"):
                    out.setdefault(r["day"], {})[(r["kind"], r["id"])] = r
    return out


def shown_levels(today, days=30, root=ROOT):
    """{theatre: {day: level}} as each day's first run showed it: snapshot() writes a day's rows in the next day's first build, so the
    rows labelled d are what the first run of d + 1 showed."""
    out = {}
    for d, rows in load(today, days, root).items():
        first = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
        for (kind, pid), r in rows.items():
            if kind == "theatre" and r.get("level"):
                out.setdefault(pid, {})[first] = r["level"]
    return out


def demo(places, index, today):
    """The demo's last 7 days (no history is read or written by a demo run): every place as today, except a few that moved today,
    so the demo shows each kind of change once, on the day What changed opens on."""
    now = {(r["kind"], r["id"]): dict(r) for r in rows_of(places, index)}
    t = dt.date.fromisoformat(today)
    out = {}
    first = lambda pred: next((k for k, r in sorted(now.items()) if pred(k, r)), None)
    moved = {}
    twins = _twins(places)
    k = first(lambda k, r: k[0] == "country" and k not in twins and r["now"] not in ("", "none"))
    if k:
        moved.setdefault(k, {}).update({"now": "none"})
    k = first(lambda k, r: k[0] == "site" and r["tw"] not in ("", "0")) or first(lambda k, r: r["tw"] not in ("", "0"))
    if k:
        moved.setdefault(k, {}).update({"tw": str(int(now[k]["tw"]) - 1)})
    k = first(lambda k, r: k[0] == "country" and r["advice"] not in ("", "1"))
    if k:
        moved.setdefault(k, {}).update({"advice": str(int(now[k]["advice"]) - 1)})
    k = first(lambda k, r: k[0] == "country" and r["level"] in RANK and r["level"] != "Normal")
    if k:
        moved.setdefault(k, {}).update({"level": "Normal"})
    for n in range(1, DAYS + 1):
        d = (t - dt.timedelta(days=n)).isoformat()
        out[d] = {key: dict(r, day=d, **moved.get(key, {})) for key, r in now.items()}
    return out


def _words(name, what, frm, to, theatre=False):
    """-> (the sentence, place first; the same without the place, for the feed's row under its bold place name)"""
    if what == "level":
        said, of = (WARNING_WORD, "early warning") if theatre and C.THEATRE_WARNING else (LEVEL_WORD, "standing danger")
        short = f"{of} moved from {said.get(frm, frm)} to {said.get(to, to)}"
        return f"{name}'s {short}.", short[0].upper() + short[1:]
    if what == "now":
        if to == "none":
            short = NOW_END.get(frm, f"is no longer {frm}")
        elif frm == "none":
            short = NOW_START.get(to, f"is now {to}")
        else:
            short = f"moved from {NOW_WORD.get(frm, frm)} to {NOW_WORD.get(to, to)}"
        return f"{name} {short}.", short[0].upper() + short[1:]
    if what == "tripwire":
        n = int(to)
        short = f"{n} {'tripwire' if n == 1 else 'tripwires'} on, {'up' if n > int(frm) else 'down'} from {frm}"
        return f"{name}: {short}.", short[0].upper() + short[1:]
    short = f"travel advice moved from level {frm} to level {to}"
    return f"{name}'s {short}.", short[0].upper() + short[1:]


COL = {"level": "level", "now": "now", "tripwire": "tw", "advice": "advice"}


def _counts(what, frm, to):
    """Whether a move between two read values is a change (an unread value never reaches here)."""
    return frm != to


def _now_quiet(key, day):
    """A country's Now move on or before the day after the rule was switched on (config.COUNTRY_NOW_SINCE, set by K3b) is the
    switch, not a change; so is a theatre's by the day after its Now began to come from its members (config.THEATRE_NOW_SINCE).
    The day after too, since a merge near midnight is first built, and first seen, the next day."""
    since = {"country": getattr(C, "COUNTRY_NOW_SINCE", None), "theatre": getattr(C, "THEATRE_NOW_SINCE", None)}.get(key[0])
    if not since:
        return False
    return day <= (dt.date.fromisoformat(since) + dt.timedelta(days=1)).isoformat()


def _level_quiet(key, day):
    """A country's level move on the day levels switched from the reading to the escalation chance, or the day after
    (config.LEVEL_CHANCE_SINCE), is the change of method, not a change. So is any move from a level kept before it."""
    since = getattr(C, "LEVEL_CHANCE_SINCE", None)
    if key[0] != "country" or not since:
        return False
    return day <= (dt.date.fromisoformat(since) + dt.timedelta(days=1)).isoformat()


def _warning_quiet(key, day):
    """A theatre's level move by the day after its level became its early warning (config.THEATRE_WARNING_SINCE) is the change of
    method, not a change."""
    since = C.THEATRE_WARNING_SINCE if C.THEATRE_WARNING else None
    return key[0] == "theatre" and bool(since) and day <= (dt.date.fromisoformat(since) + dt.timedelta(days=1)).isoformat()


def _sums_quiet(key, day):
    """A theatre's level or tripwire move on the day its reading switched to its members' sums, or the day after
    (config.THEATRE_SUMS_SINCE, K9), is the change of method, not a change."""
    import theatrefrommembers as TFM
    return key[0] == "theatre" and TFM.quiet(day)


def _twins(places):
    """The countries whose theatre carries their name and shares their page (theatres.pairs), where the theatre's own rows are kept:
    the two say one Now (countrynow.one_page), so a move of it is listed once, as the theatre's."""
    return {("country", r["co"]) for r in places if r.get("k") == "t" and r.get("co") and not r.get("p")}


def changes(snaps, places, index, today, kept=None, quiet=True):
    """-> [Change] (section 5.9), newest first: for each place and kind, the last day in the 7 before today and today where the
    value moved, with the value before and after. A day with no row for the place (a run that did not snapshot), and a value not
    read that day, are skipped: the move is read from the last read value to the next. kept: a dict to fill with each place's
    oldest day read, for "Nothing changed here since" while fewer than 7 days are kept. quiet: leave out the Now switch's own moves
    (_now_quiet); the demo, whose moves are made up, passes False."""
    names = {(KIND[r["k"]], r["id"]): r.get("n") or r["id"] for r in places if r.get("k") in KIND}
    now = {(r["kind"], r["id"]): r for r in rows_of(places, index)}
    days, twins = sorted(d for d in snaps if d < today), _twins(places)
    out = []
    for key, cur in now.items():
        series = [(d, snaps[d][key]) for d in days if key in snaps[d]] + [(today, cur)]
        if kept is not None:
            kept[key] = series[0][0]
        for what in WHAT:
            if what == "now" and key in twins:
                continue
            col, last, prev = COL[what], None, None
            for d, r in series:
                v = r.get(col) or ""
                if not v:
                    continue
                if prev is not None and _counts(what, prev, v) and not (quiet and (
                        (what == "now" and _now_quiet(key, d)) or (what == "level" and (_level_quiet(key, d) or _warning_quiet(key, d))) or
                        (what in ("level", "tripwire") and _sums_quiet(key, d)))):
                    last = (d, prev, v)
                prev = v
            if last:
                d, frm, to = last
                text, short = _words(names.get(key, key[1]), what, frm, to, key[0] == "theatre")
                out.append({"day": d, "place": {"kind": key[0], "id": key[1], "name": names.get(key, key[1])}, "what": what,
                            "from": None if frm == "none" else frm, "to": None if to == "none" else to, "text": text, "_short": short})
    out.sort(key=lambda c: (c["day"], -WHAT.index(c["what"])), reverse=True)
    return out


def public(chs):
    """The changes as the contract writes them (without the feed's short form)."""
    return [{k: v for k, v in c.items() if k != "_short"} for c in chs]


def up(c):
    """Whether a change is a rise (key in the feed): a level or Now that rose, more tripwires on, stricter advice."""
    f, t = c["from"] or "", c["to"] or ""
    if c["what"] == "level":
        return RANK.get(t, 0) > RANK.get(f, 0)
    if c["what"] == "now":
        return NOW_RANK.get(t, 0) > NOW_RANK.get(f, 0)
    return int(t or 0) > int(f or 0)


VIEW = {"country": "country", "lane": "lane", "site": "base", "theatre": "theatre"}


def feed_items(chs, places):
    """The changes World's What changed shows, as feed items (kind "place"). A theatre's level and tripwires are in the feed already
    (contract.level_items and its tripwire items), so a theatre adds only its Now. Each names its place (where) and links to it."""
    ins = {(KIND[r["k"]], r["id"]): (r.get("in") or [""])[0] for r in places if r.get("k") in KIND}
    word = {"level": "Standing danger", "now": "Now", "tripwire": "Tripwires", "advice": "Travel advice"}
    out = []
    for c in chs:
        p = c["place"]
        if p["kind"] == "theatre" and c["what"] != "now":
            continue
        out.append({"date": c["day"], "kind": "place", "theatre": p["id"] if p["kind"] == "theatre" else ins.get((p["kind"], p["id"]), ""),
                    "where": p["name"], "title": c["_short"], "detail": f"{p['kind'].capitalize()} · {word[c['what']]}",
                    "to": {"view": VIEW[p["kind"]], "id": p["id"]}, "tier": "key" if up(c) and c["what"] != "advice" else "routine"})
    return out


def watch(places):
    """brief.places.watch (section 8.1): the countries whose shown level is Watch or above, as PlaceRefs with their level and
    theatres (`in`, for the board to group them), highest level first, then by name, so the board's cap never hides a higher
    level behind a lower one. Empty until the
    country gate passes, since a country carries no level before then."""
    th = {r["id"]: r.get("n") or r["id"] for r in places if r.get("k") == "t"}
    return [{"kind": "country", "id": r["id"], "name": r["n"], "level": r["lv"], "in": list(r.get("in") or []),
             "inNames": {t: th[t] for t in r.get("in") or [] if t in th}}   # provisional theatres too, which the board does not list
            for r in sorted(places, key=lambda r: (-RANK.get(r.get("lv") or "", 0), r.get("n") or ""))
            if r.get("k") == "c" and RANK.get(r.get("lv") or "", 0) >= 1]
