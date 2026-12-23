"""Lead sentences: one short summary per place, written once, so the page, the link preview, the share card, the feed and the
bell all say the same thing (KESTREL_SPEC.md, sections 6.6 and 12.2). Standard library only.

Every lead names the place first, compares a signal only with the place's own usual, says what the app cannot see, and never
says "peace", "safe", "calm" as a verdict, "predicts" or "will" (section 12.1). A lead is at most MAX characters: one main
sentence, then at most two short added ones while it still fits. The app's name comes from brand.NAME.

    country(...)   a country, from the first matching row of the table in section 12.2
    theatre(...)   a theatre: today's share sentence (moved here from share.theatre_headline unchanged), with the hand Now line
                   in front when there is one
    warned_why(...) why a theatre's early warning stands where it does, the sentence in the first card of its page
    lane(...)      a sea lane: incidents in 30 days and transits against their usual, leaving out a part it has no data for
    site(...)      a site: what its last radar pass read against its usual
"""
import datetime as dt
import re

import brand

MAX = 160
LEVEL_WORD = {"Normal": "Steady", "Watch": "Watch", "Elevated": "Elevated", "Critical": "Critical"}
RANK = {"Normal": 0, "Watch": 1, "Elevated": 2, "Critical": 3}
NOW_PHRASE = {"war": "at war", "strikes": "with strikes under way", "tension": "under tension"}
# what a country's live domain means in a sentence: "Kestrel watches only the news here"
HAVE = {"information": "the news", "geospatial": "physical signals", "logistics": "logistics",
        "financial": "its markets", "behavioral": "how people move"}
ABOVE = 2.0       # a series this far above its usual (z in the warning direction) is named in a lead
WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]   # as word() in web/src/data/data.ts


def short(name):
    """'South Asia (India-Pakistan)' reads 'South Asia' in sentences (share.short, web/src/data/data.ts short)."""
    return re.sub(r"\s*\(.*\)", "", name)


def human(day):
    """'2026-12-12' -> '12 Dec'"""
    try:
        d = dt.date.fromisoformat(str(day)[:10])
        return f"{d.day} {d:%b}"
    except ValueError:
        return str(day)


def label(text):
    """A signal's label inside a sentence: 'Fire detections' -> 'fire detections', but 'GPS jamming' keeps its acronym."""
    if not text:
        return text
    return text if len(text) > 1 and text[1].isupper() else text[0].lower() + text[1:]


def _cap(s):
    return s[:1].upper() + s[1:]


COMMON = {"War", "Conflict", "Strikes", "Fighting", "Clashes", "Tension", "Attacks", "Shelling"}   # hand lines that open with a common noun


def _line(text):
    """A hand Now line inside a sentence: 'War under way' -> 'war under way', but 'Israeli strikes under way' keeps its capital."""
    line = text.rstrip(". ")
    first = line.split(" ", 1)[0]
    return line[:1].lower() + line[1:] if first in COMMON else line


def _and(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _add(main, extras):
    """The main sentence, then each added sentence in order while the whole stays within MAX characters."""
    out = main
    for x in extras:
        if x and len(out) + 1 + len(x) <= MAX:
            out = f"{out} {x}"
    return out


def _fit(text):
    """A main sentence that would pass MAX is cut at a word and closed with a full stop; never seen with today's names."""
    if len(text) <= MAX:
        return text
    cut = text[:MAX - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "."


def _tops(signals, n=2, floor=ABOVE):
    """The labels of the strongest series at or above floor, strongest first. signals: [(label, z)] with z in the warning
    direction (None when not scored)."""
    live = sorted(((z, lb) for lb, z in signals if isinstance(z, (int, float)) and z >= floor), key=lambda x: -x[0])
    return [label(lb) for _, lb in live[:n]]


PREP = {"in", "with", "of", "at", "off", "to", "from", "on", "over"}


def plural(text):
    """Is a signal's label plural? 'fire detections', 'military aircraft', 'threats and shows of force' are; 'web traffic' and
    'material conflict in the news' are not. Read from the words before the first preposition."""
    head = []
    for w in text.lower().split():
        if w in PREP:
            break
        head.append(w)
    return "and" in head or any(w == "aircraft" or (w.endswith("s") and not w.endswith("ss")) for w in head)


def _above(tops, verb_many, verb_one):
    """'fire detections and bad GPS are above their usual' / 'web traffic is above its usual' / 'port calls are above their usual'"""
    return f"{_and(tops)} {verb_many}" if len(tops) > 1 or plural(tops[0]) else f"{tops[0]} {verb_one}"


def country(name, enough, have=(), shown=False, level=None, now=None, signals=(), tripwire=None, sees=None):
    """One country's lead (section 12.2, the first matching row). A lead never says "near their usual" unless a scored
    reading or a z says so.

    enough:   True when the country has two live domains, so a reading can be made (the engine's minimum)
    have:     its live domains (config.DOMAINS ids), for "watches only the news here"
    shown:    True once the reading is switched on (the country gate passed); level is then the engine's level
    now:      {"tier", "line", "by"} (CountryNow) or None
    signals:  [(label, z)] for the live series in the reading (role 'reading', never a context number), z in the warning
              direction, None when not scored; "scored" means at least one has a z
    tripwire: the newest tripwire on, {"short", "date"}, or None
    sees:     the sight word (countrydata.overall): 'poor' adds "Kestrel sees little here."
    """
    app = brand.NAME
    now = now or {}
    lv = level if shown and level in RANK else None
    hand = _line(now["line"]) if now.get("by") == "hand" and now.get("line") else None
    phrase = NOW_PHRASE.get(now.get("tier")) if not hand else None
    scored = shown or any(isinstance(z, (int, float)) for _, z in signals)
    tops = _tops(signals)
    live = [HAVE[d] for d in have if d in HAVE]
    if not enough:
        main = (f"{name}: not enough to read yet. {app} watches only {_and(live)} here." if live else
                f"{name}: not enough to read yet. {app} has no live signal here.")
    elif not scored:
        watches = f"{app} watches {_and(live)} here." if live else f"{app} has no live signal here."
        main = (_add(_fit(f"{name}: {hand}."), [watches]) if hand else
                f"{name}, {phrase}: {watches}" if phrase else
                f"{name}: {watches}")
    elif hand:
        tail = (f"Its signals read {LEVEL_WORD[lv]}." if lv else
                _cap(_above(tops, "are furthest above their usual.", "is furthest above its usual.")) if tops else
                "Its signals are near their usual.")
        main = _fit(f"{name}: {hand}.")
        main = _add(main, [tail]) if len(main) + 1 + len(tail) <= MAX else main
    elif phrase:
        if lv and RANK[lv] >= 1:
            led = _tops(signals, floor=0.0)
            main = (f"{name}, {phrase}: its signals read {LEVEL_WORD[lv]}, led by {_and(led)}." if led else
                    f"{name}, {phrase}: its signals read {LEVEL_WORD[lv]}.")
        elif lv:
            main = f"{name}, {phrase}: its signals are near their usual."
        elif tops:
            main = f"{name}, {phrase}: {_above(tops, 'are furthest above their usual.', 'is furthest above its usual.')}"
        else:
            main = f"{name}, {phrase}: its signals are near their usual."
    elif lv and RANK[lv] >= 1:
        main = (f"{name} reads {LEVEL_WORD[lv]}: {_above(tops, 'are above their usual.', 'is above its usual.')}" if tops else
                f"{name} reads {LEVEL_WORD[lv]}.")
    elif lv:
        main = f"{name} reads Steady: its signals are near their usual."
    else:
        main = (f"{name}: {_above(tops, 'are furthest above their usual.', 'is furthest above its usual.')}" if tops else
                f"{name}: its signals are near their usual.")
    main = _fit(main)
    extras = []
    if tripwire and tripwire.get("short"):
        extras.append(f"{tripwire['short']} since {human(tripwire['date'])}." if tripwire.get("date") else f"{tripwire['short']}.")
    if sees == "poor" and "no live signal" not in main:   # "no live signal" already says it
        extras.append(f"{app} sees little here.")
    return _add(main, extras)


def _members_say(name, ml):
    """'In GCC, 2 of 6 countries read critical.' for a theatre of several countries, which has no level of its own; ml: theatrelife.
    member_levels(). The highest level any of them stands at is the one named."""
    n = ml["n"]
    for lv in ("Critical", "Elevated", "Watch"):
        k = ml.get(lv, 0)
        if k:
            return f"In {name}, {f'all {n}' if k == n > 2 else 'both' if k == n else f'{k} of {n}'} countries read{'s' if k == 1 else ''} {lv.lower()}."
    return f"In {name}, {'both' if n == 2 else f'all {n}'} countries read steady."


def warned(level):
    """A theatre's level in words, once the level is its early warning (warning.py)."""
    return {"Watch": "has early signs of trouble ahead", "Elevated": "has a warning on for the next four weeks",
            "Critical": "is flaring up: attacks have jumped"}.get(level, "has no early sign of worse in the next four weeks")


def _count(n, one="attack"):
    return f"{n:,} {one}{'' if n == 1 else 's'}"


def _against(a):
    """", against a usual 221" or ", where none is usual": the usual four weeks beside the last four counted."""
    return f", against a usual {a['usual4']:,}" if a.get("usual4") else ", where none is usual"


FIGHTING = {"war": "War is under way", "strikes": "Strikes are under way", "tension": "Tension, with little fighting"}
CLOSE = 0.15     # the last four weeks within this share of the usual are close to it


def warned_why(w, now=None):
    """Why a theatre's early warning (warning.py) stands where it does: what the first card of its page says. now: its Now word.
    'Attacks jumped in the week of 7 Nov. 1,899 in the last four weeks counted, against a usual 221.'"""
    a, by, p = w.get("attacks") or {}, w.get("by"), round(100 * (w.get("p") or 0))
    last, usual = a.get("last4"), a.get("usual4")
    counted = "" if last is None else f" {_count(last)} in the last four weeks counted{_against(a)}."
    if w["state"] == "flaring":
        return f"Attacks jumped in the week of {human(a['jump'])}.{counted}"
    if by == "markets":
        return f"Betting markets give a {p}% chance that {w['markets'][0]['what']} within four weeks."
    if by == "attacks":
        low = usual and last < usual * (1 - CLOSE)
        return f"The pattern of weekly attacks gives a {p}% chance of a jump within four weeks" + \
            (f", although the count itself is below usual: {last:,} against {usual:,}." if low else f".{counted}")
    if by == "hit":
        return f"{_cap(w['hit']['what'])} around {human(w['hit']['day'])}, which keeps it on Watch for four weeks. Neither attack counts nor betting markets point to more."
    if by == "few":
        return f"Attacks jumped in the week of {human(a['jump'])}, but they are few: {_count(last)} in four weeks{_against(a)}."
    head = FIGHTING.get(now, "No fighting" if not last else "Little fighting" if last < 10 else "Some fighting")
    if last is None:
        return f"{head}. No attacks are counted here, and no betting market points to one."
    if not last:
        return f"{head}. No attacks counted in the last four weeks" + (", which is usual." if not usual else f", against a usual {usual:,}.")
    if not usual:
        return f"{head}. {_count(last)} counted in the last four weeks, where none is usual."
    near = "close to" if abs(last / usual - 1) <= CLOSE else "above" if last > usual else "below"
    return f"{head}. No sign of a jump: {_count(last)} in four weeks, {near} the usual {usual:,}."


def theatre_headline(name, level, tells, members=None, warning=False):
    """'Iran reads steady. No tripwires fired this week.' Also the share text on the theatre's page (pages.py). Moved here from
    share.theatre_headline unchanged; share keeps the name for its callers."""
    lv = level if level in ("Watch", "Elevated", "Critical") else "Normal"
    word = WORDS[tells] if tells < len(WORDS) else str(tells)
    name = short(name)
    says = f"{name} {warned(lv)}." if warning else _members_say(name, members) if members else f"{name} reads steady." if lv == "Normal" else f"{name} reads {lv.lower()}."
    return says + f" {word} tripwire{'' if tells == 1 else 's'} fired this week."


def theatre(name, level, tells, context=None):
    """A theatre's lead: the hand Now line in front when there is one, then today's share sentence.
    'Ukraine: war under way. Ukraine reads steady. No tripwires fired this week.'"""
    head = theatre_headline(name, level, tells)
    if not context:
        return _fit(head)
    return _add(_fit(f"{short(name)}: {_line(context)}."), [head])


def lane(name, incidents=None, transits=None, normal=None):
    """A sea lane's lead. incidents: UKMTO incidents in the lane in the last 30 days, or None when the lane has no incident
    data; transits: the last week's transits as a share of their usual (1.0 is usual), or None when PortWatch has no count;
    normal: the usual itself (lanes.normal: ships a day, its years or None).
    'Strait of Hormuz: 3 incidents in 30 days, ships at 4% of the usual 90 a day.'"""
    parts = []
    if incidents is not None:
        parts.append(f"{incidents} incident{'' if incidents == 1 else 's'} in 30 days")
    if transits is not None:
        parts.append(f"ships at {round(transits * 100)}% of the usual {round(normal[0])} a day" if normal else
                     f"transits at {round(transits * 100)}% of their usual")
    if not parts:
        return _fit(f"{name}: {brand.NAME} has no live signal for it yet.")
    return _fit(f"{name}: {', '.join(parts)}.")


def site(name, country_name=None, date=None, read=None, port=False):
    """A site's lead. read: 'fewer', 'more' or 'usual' for its last radar pass against its usual, 'changed' for one pass that
    differed and waits for the next to confirm, 'optical' for a site no radar covers; port counts ships.
    'Al Udeid, Qatar: the last radar pass, on 12 Dec, read fewer aircraft than usual.'"""
    where = f"{name}, {country_name}" if country_name else name
    what = "ships" if port else "aircraft"
    if read == "optical":
        return _fit(f"{where}: no radar covers it, so {brand.NAME} reads optical images only.")
    if read == "changed" and date:
        return _fit(f"{where}: the last radar pass, on {human(date)}, differed from usual; the next pass will confirm it or not.")
    if not date or read not in ("fewer", "more", "usual"):
        return _fit(f"{where}: no radar pass has been read here yet.")
    said = {"fewer": f"fewer {what} than usual", "more": f"more {what} than usual", "usual": f"about the usual number of {what}"}[read]
    return _fit(f"{where}: the last radar pass, on {human(date)}, read {said}.")
