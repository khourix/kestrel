"""Each theatre's early warning: could it get worse in the next four weeks? (standard library only)
docs/WARNING_PLAN.md set the rules, docs/WARNING.md has the test, tools/warning-study.py --fit writes data/flareup.json.

Two signs that came before past trouble, each a chance for the next 28 days:

    attacks   that fighting jumps, from counts of recorded attacks, never deaths (flareup.py). UCDP's events, 3 to 7 weeks late.
              ACLED's weekly counts replace them on the day the private collector sends a newer reading (history/attacks/acled.json)
    markets   that a named attack happens, from betting markets that ask about it by a date (marketwarn.py)

The stronger of the two sets the theatre's state, and the state its level, so the board, the map and "What changed" follow it:

    steady    under 5%          Normal
    watch     5% or more, or an attack the markets asked about landed here in the last 28 days     Watch
    warning   15% or more       Elevated
    flaring   attacks jumped in the last four weeks on record: the trouble is here, and warning of it is late     Critical
              a jump to fewer than ten attacks in those weeks reads Watch

append() keeps one row per theatre and day in forward/theatre/warning.csv, hash-chained like forward/log.csv.
"""
import csv
import datetime as dt
import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

import flareup as F
import marketwarn as M

HERE = os.path.dirname(os.path.abspath(__file__))
FORWARD = os.path.join(os.path.dirname(HERE), "forward", "theatre", "warning.csv")
ACLED = os.path.join(HERE, "history", "attacks", "acled.json")
KEPT = os.path.join(HERE, "history", "theatre_markets.json")     # the day's first reading of the markets, for a run that cannot reach them
KEEP_DAYS = 3
FIRST_CURVE = [-0.76, 0.90]     # the correction before 2025: model.MKT_CAL, fitted on 602 markets
WATCH, LINE, HIGH = 0.05, 0.15, 0.30      # HIGH was tested and says no more than LINE, so no state uses it
STATES = ("steady", "watch", "warning", "flaring")
LEVEL = {"steady": "Normal", "watch": "Watch", "warning": "Elevated", "flaring": "Critical"}
WORD = {"Normal": "Steady", "Watch": "Watch", "Elevated": "Warning", "Critical": "Flaring up"}
FRESH_JUMP = 4                  # weeks: a jump this recent, on the record's last weeks, is trouble already here
FEW = 10                        # attacks in four weeks under which a jump is no flare-up to show: countrynow.ACLED_MIN, the line for Strikes
OLDEST = 8                      # whole weeks missing beyond which the attack counts say nothing about the weeks ahead
MIN_VOLUME = 1000               # dollars traded: under it a price is a quote nobody took
TOP = 5                         # markets shown on a theatre's page
BETS = 2                        # who a bet counts for: 1 also moved the attacker's own theatre, 2 only the place attacked (marketwarn.counts)
FIELDS = ["date", "theatre", "state", "chance", "attacks", "attacks_to", "attacks_from", "markets", "market", "model", "prev_hash", "hash"]


def state(p, flaring=False, hit=False):
    if flaring:
        return "flaring"
    return "warning" if (p or 0) >= LINE else "watch" if (p or 0) >= WATCH or hit else "steady"


# ------------------------------------------------------------------ attacks
def fresh(c, k):
    """(flaring, few): did attacks jump in the last four of k known weeks, and to at least FEW attacks or to fewer?"""
    hot = c.jumped(k) and k - c.jump_at[k] <= FRESH_JUMP
    few = hot and c.total(k, 4) < FEW
    return hot and not few, few


def attacks(cores, today, model=None, record=None, i3=None):
    """{theatre: what the attack counts say} from UCDP's events in the country record; {} with no weights or a record too old."""
    model = model or F.load()
    if not model:
        return {}
    by, read = record or F.recorded()
    n = F.known_weeks(read)
    late = (today - F.START).days // 7 - n
    if n <= F.BEFORE or late > OLDEST:
        return {}
    m = model["late"][str(max(1, late))]
    if i3 is None:
        import countries as K
        i3 = {r["iso2"]: r["iso3"] for r in K.load()}
    w = {i3[i]: F.weekly(d, n) for i, d in by.items() if i in i3}
    to = (F.START + dt.timedelta(weeks=n) - dt.timedelta(days=1)).isoformat()
    out = {}
    for t, core in cores.items():
        c = F.Counts([sum(x) for x in zip(*(w.get(k) or [0.0] * n for k in core))])
        out[t] = reading(c, n, F.chance(c, n, m), to, "UCDP")
    return out


def reading(c, k, p, to, source):
    """One theatre's attack sign after k known weeks: the chance, the last four weeks against the usual four, and the last jump."""
    year = [c.total(j, 4) for j in range(max(4, k - 48), k - 3, 4)]
    last = c.jump_at[k]
    out = {"p": None if p is None else round(p, 4), "to": to, "source": source, "last4": round(c.total(k, 4)),
           "usual4": round(sorted(year)[len(year) // 2]) if year else None}
    if c.jumped(k):
        out["jump"] = (F.START + dt.timedelta(weeks=last)).isoformat()
        out["flaring"] = k - last <= FRESH_JUMP
    return out


def counted_to(path=None):
    """The day ACLED's weekly counts run to, as last sent, or None."""
    try:
        with open(path or ACLED, encoding="utf-8") as f:
            return dt.date.fromisoformat(json.load(f)["to"]).isoformat()
    except (OSError, ValueError, KeyError, TypeError):
        return None


def sent(cores, today, path=None):
    """The private collector's reading of ACLED's weekly counts: chances and four-week totals by theatre, never ACLED's rows."""
    try:
        with open(path or ACLED, encoding="utf-8") as f:
            d = json.load(f)
        to = dt.date.fromisoformat(d["to"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    if not 0 <= (today - to).days <= 7 * OLDEST:
        return {}
    keep = ("p", "last4", "usual4", "jump", "flaring")
    return {t: {**{k: v[k] for k in keep if k in v}, "to": d["to"], "source": "ACLED"} for t, v in (d.get("theatres") or {}).items() if t in cores}


# ------------------------------------------------------------------ markets
TAGS = ("geopolitics", "world", "middle-east", "ukraine", "israel", "iran", "china", "military-action", "war")
EVENTS = "https://gamma-api.polymarket.com/events?tag_slug={tag}&closed={closed}&limit=100&offset={off}{more}"


def _list(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return []
    return v if isinstance(v, list) else []


def _day(v):
    try:
        return dt.date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def parse(events):
    """Polymarket events -> {market id: {q, p, by, url, volume, shut, won}} for the questions about an attack by a date."""
    out = {}
    for e in events:
        for m in (e or {}).get("markets") or []:
            q = m.get("question") or ""
            if not M.act(q):
                continue
            prices, outs = _list(m.get("outcomePrices")), _list(m.get("outcomes"))
            try:
                p = float(prices[outs.index("Yes") if "Yes" in outs else 0])
                vol = float(m.get("volume") or 0)
            except (IndexError, TypeError, ValueError):
                continue
            made = _day(m.get("createdAt")) or _day(m.get("startDate"))
            by = M.deadline(q, made, _day(m.get("endDate"))) if made else None
            if by:
                out[str(m.get("id"))] = {"q": q.strip(), "p": p, "by": by, "volume": vol, "url": "https://polymarket.com/event/" + (e.get("slug") or ""),
                                         "shut": _day(m.get("closedTime")) if m.get("closed") else None, "won": bool(m.get("closed")) and p > 0.99}
    return out


def fetch_questions(today, get=None, pages=8):
    """Every open question about an attack, and those shut lately, from Polymarket's public list by topic."""
    if get is None:
        import sources as S
        get = lambda url: S.get(url, retries=2, wait=3, headers={"Accept-Encoding": "gzip"})     # its long pages are refused without this
    since = "&end_date_min=" + (today - dt.timedelta(days=M.AHEAD + 7)).isoformat()

    def read(job):
        """One topic's pages, until a short one: ({id: question}, how many pages failed)."""
        (closed, more, n), tag = job
        found = {}
        for i in range(n):
            try:
                page = get(EVENTS.format(tag=tag, closed=closed, off=100 * i, more=more))
            except Exception:
                return found, 1
            page = page if isinstance(page, list) else (page or {}).get("data") or (page or {}).get("events") or []
            found.update(parse(page))
            if len(page) < 100:
                break
        return found, 0

    jobs = [(k, tag) for k in (("false", "", pages), ("true", since, 3)) for tag in TAGS]
    with ThreadPoolExecutor(max_workers=6) as ex:
        got = list(ex.map(read, jobs))
    out = {i: q for found, _ in got for i, q in found.items()}
    if not any(not q["shut"] for q in out.values()):   # there is always some open question about an attack: none means the list was not read
        raise RuntimeError(f"no open question about an attack in Polymarket's event list, {sum(f for _, f in got)} of {len(jobs)} topics failed")
    print(f"war markets: {len(out)} questions, {sum(f for _, f in got)} of {len(jobs)} topics failed")
    return out


NAMES = {"US": "the US", "ISR": "Israel", "IRN": "Iran", "HOUTHI": "the Houthis", "YEM": "Yemen", "HEZBOLLAH": "Hezbollah", "LBN": "Lebanon", "SYR": "Syria",
         "IRQ": "Iraq", "PSE": "Gaza or the West Bank", "RUS": "Russia", "UKR": "Ukraine", "NATO": "NATO", "POL": "Poland", "EST": "Estonia", "LTU": "Lithuania",
         "LVA": "Latvia", "FIN": "Finland", "MDA": "Moldova", "CHN": "China", "TWN": "Taiwan", "PHL": "the Philippines", "JPN": "Japan", "PRK": "North Korea",
         "KOR": "South Korea", "IND": "India", "PAK": "Pakistan", "AFG": "Afghanistan", "VEN": "Venezuela", "COL": "Colombia", "GUY": "Guyana", "CUB": "Cuba",
         "MEX": "Mexico", "SAU": "Saudi Arabia", "ARE": "the UAE", "QAT": "Qatar", "KWT": "Kuwait", "BHR": "Bahrain", "OMN": "Oman", "JOR": "Jordan", "TUR": "Turkey",
         "EGY": "Egypt", "AZE": "Azerbaijan", "ARM": "Armenia", "THA": "Thailand", "KHM": "Cambodia", "SDN": "Sudan", "ETH": "Ethiopia", "ERI": "Eritrea",
         "COD": "DR Congo", "RWA": "Rwanda", "LBY": "Libya", "MLI": "Mali", "NER": "Niger", "NGA": "Nigeria", "SOM": "Somalia", "SHIPS": "ships in the Red Sea",
         "EUR3": "Britain, France or Germany"}
VERB = {"strike": "attacks", "invade": "sends troops into", "blockade": "blockades"}
PAST = {"strike": "attacked", "invade": "sent troops into", "blockade": "blockaded"}
MANY = {"HOUTHI", "EUR3"}
PART_WORD = (("nuclear", "nuclear sites"), ("natanz", "nuclear sites"), ("fordow", "nuclear sites"), ("power", "power plants"), ("oil", "oil sites"), ("gas", "gas fields"),
             ("facilit", "a base or facility"), ("base", "a base"), ("major", "a major attack"), ("tanker", "a tanker"), ("port", "a port"), ("leader", "its leaders"))


def words(key, q="", past=False):
    """A group in words: "the US attacks Iran", "NATO and Russia clash"; in the past for an attack that came."""
    kind, who, where, part = key
    if M.CLASH.search(q) and kind == "strike":
        return f"{NAMES[who[0]]} and {NAMES[where]} clash{'ed' if past else ''}"
    verb = PAST[kind] if past else VERB[kind]
    part = next((w for k, w in PART_WORD if part.startswith(k)), part[:1].upper() + part[1:])
    if not past and (who[-1] in MANY or len(who) == 1 and who[0] in MANY):
        verb = {"attacks": "attack", "sends troops into": "send troops into", "blockades": "blockade"}[verb]
    return f"{' or '.join(NAMES[w] for w in who)} {verb} {NAMES[where]}" + (f" ({part})" if part else "")


def markets(questions, cores, today, curve):
    """{theatre: [group, ...]}: what it asks in words, the chance in 28 days, and its most telling question. The ones that count for the
    theatre come first, the likeliest ahead; after them, marked "counts": False, those on an attack its own countries would make elsewhere."""
    groups, came = {}, set()
    for x in questions.values():
        key = M.act(x["q"])
        if x["won"] and x["shut"] and 0 <= (today - x["shut"]).days <= M.AHEAD:
            came.add(key)
        elif not x["shut"] and x["volume"] >= MIN_VOLUME and 0 < x["p"] < 1:
            groups.setdefault(key, []).append(x)
    out = {}
    for key, xs in groups.items():
        p = None if key in came else M.group_chance([(x["p"], (x["by"] - today).days) for x in xs])
        if p is None:
            continue
        best = min((x for x in xs if M.NEAREST <= (x["by"] - today).days <= M.FARTHEST), key=lambda x: abs((x["by"] - today).days - M.AHEAD))
        row = {"what": words(key, best["q"]), "p": round(M.corrected(p, curve), 4), "q": best["q"], "price": round(best["p"], 3), "by": best["by"].isoformat(),
               "url": best["url"], "n": len(xs)}
        count = M.counts(key, cores, any(M.CLASH.search(x["q"]) for x in xs))
        for t in M.places(key, cores):
            out.setdefault(t, []).append(row if t in count else {**row, "counts": False})
    return {t: sorted(v, key=lambda r: (not counts(r), -r["p"])) for t, v in out.items()}


def counts(row):
    """Does this bet move the theatre's warning, or is it only listed there?"""
    return row.get("counts", True)


def top(ms):
    """The likeliest bet that counts for the theatre, or None."""
    return next((r for r in ms or [] if counts(r)), None)


def hits(questions, cores, today):
    """{theatre: {"what", "day", "url"}}, the newest attack a market asked about that landed there in the last 28 days; day is when it paid
    out. markets() leaves such an attack out, as it is no longer ahead, so without this a theatre just attacked could read Steady."""
    out = {}
    for x in sorted((x for x in questions.values() if x["won"] and x["shut"] and 0 <= (today - x["shut"]).days <= M.AHEAD), key=lambda x: x["shut"]):
        key = M.act(x["q"])
        for t in M.landed(key, cores):
            out[t] = {"what": words(key, x["q"], past=True), "day": x["shut"].isoformat(), "url": x["url"]}
    return out


# ------------------------------------------------------------------ the two together
def join(cores, att, mkt, hit=None):
    """{theatre: {"state", "p", "by", "attacks", "markets", "hit"}}; p is the stronger sign's chance and by its name, or "hit" where only an
    attack that just landed keeps the theatre on Watch, "few" where only a jump to a few attacks does. A theatre nothing can be read for is
    left out."""
    out = {}
    for t in cores:
        a, ms, h = att.get(t), mkt.get(t) or [], (hit or {}).get(t)
        pa, pm = (a or {}).get("p"), (top(ms) or {}).get("p")
        jumped = bool((a or {}).get("flaring"))
        few = jumped and a.get("last4", FEW) < FEW
        flaring = jumped and not few
        if pa is None and pm is None and not flaring and not h and not (a and a.get("last4") is not None):
            continue
        p = max((x for x in (pa, pm) if x is not None), default=0.0)
        out[t] = {"state": state(p, flaring, bool(h) or few), "p": round(p, 4), "by": (None if flaring else "hit" if h else "few" if few else None) if p < WATCH else "markets" if pm == p else "attacks",
                  "attacks": a or None, "markets": ms[:TOP], **({"hit": h} if h else {})}
    return out


def _keep(mkt, hit, today, path=None):
    """Writes the day's first reading of the markets."""
    old = _kept(today, path)
    if old and old[0] == today:
        return
    with open(path or KEPT, "w", encoding="utf-8") as f:
        json.dump({"day": today.isoformat(), "theatres": mkt, "hits": hit}, f, indent=1, sort_keys=True)
        f.write("\n")


def _kept(today, path=None):
    """(day, {theatre: groups}, {theatre: hit}) of the last reading kept, when it is at most KEEP_DAYS old, else None."""
    try:
        with open(path or KEPT, encoding="utf-8") as f:
            d = json.load(f)
        day = dt.date.fromisoformat(d["day"])
        return (day, d["theatres"], d["hits"]) if 0 <= (today - day).days <= KEEP_DAYS else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def read_all(cores, today, questions=None, errors=None):
    """Today's warnings. A sign that cannot be read is said in errors: the markets then stand as last kept, at most three days, and
    the other sign counts alone after that."""
    errors = errors if errors is not None else []
    model = F.load() or {}
    att, mkt, hit = {}, {}, {}
    try:
        att = attacks(cores, today, model or None)
    except Exception as e:
        errors.append(f"attack counts: {str(e)[:120]}")
    fresh = sent(cores, today)
    if fresh and (not att or next(iter(fresh.values()))["to"] > next(iter(att.values()))["to"]):
        att = {**att, **fresh}
    try:
        qs = fetch_questions(today) if questions is None else questions
        mkt, hit = markets(qs, cores, today, model.get("curve") or FIRST_CURVE), hits(qs, cores, today)
        if questions is None:
            _keep(mkt, hit, today)
    except Exception as e:
        errors.append(f"war markets: {str(e)[:120]}")
        _, mkt, hit = _kept(today) or (None, {}, {})
    return join(cores, att, mkt, hit)


def apply(res, ws, regions=None):
    """Every theatre on the page takes its level from its warning; the level it had stays as own_level where none was kept.
    -> (regions, global), engine.rollup's answer."""
    import config as C
    import engine
    for t, v in res["theatres"].items():
        w = ws.get(t)
        if w:
            v.setdefault("own_level", v["level"])
            v["level"], v["rollup"], v["level_from"] = LEVEL[w["state"]], None, "warning"
    return engine.rollup(res["theatres"], regions if regions is not None else C.REGIONS)


# ------------------------------------------------------------------ the forward record
def _digest(prev, row):
    return hashlib.sha256((prev + "|" + "|".join(str(row[k]) for k in FIELDS[:-2])).encode()).hexdigest()


def version():
    """What the record's rows name as their model: the weights' version, and the rule that puts a bet on a theatre."""
    return f"{F.version()}-bets{BETS}"


def rows(path=None):
    try:
        with open(path or FORWARD, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def append(ws, day, model="", path=None):
    """One row per theatre, once per UTC day. -> rows written."""
    path = path or FORWARD
    old = rows(path)
    if not ws or old and old[-1]["date"] >= day:
        return 0
    prev = old[-1]["hash"] if old else "0" * 64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, FIELDS, lineterminator="\n")
        if not old:
            out.writeheader()
        for t, w in ws.items():
            a, m = w.get("attacks") or {}, top(w.get("markets")) or {}
            row = {"date": day, "theatre": t, "state": w["state"], "chance": w["p"], "attacks": "" if a.get("p") is None else a["p"], "attacks_to": a.get("to", ""),
                   "attacks_from": a.get("source", ""), "markets": m.get("p", ""), "market": m.get("what", ""), "model": model}
            row["prev_hash"] = prev
            row["hash"] = prev = _digest(prev, row)
            out.writerow(row)
    return len(ws)


def chain_ok(path=None):
    prev = "0" * 64
    for r in rows(path):
        if r["prev_hash"] != prev or _digest(prev, r) != r["hash"]:
            return False
        prev = r["hash"]
    return True


def since(ws, day, path=None):
    """Writes each theatre's "since": the first day of the unbroken run of its state in the record, up to today."""
    by = {}
    for r in rows(path):
        by.setdefault(r["theatre"], {})[r["date"]] = r["state"]
    for t, w in ws.items():
        d = dt.date.fromisoformat(day)
        while by.get(t, {}).get((d - dt.timedelta(days=1)).isoformat()) == w["state"]:
            d -= dt.timedelta(days=1)
        w["since"] = d.isoformat()
    return ws
