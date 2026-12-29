"""How many of the pizza places by the Pentagon are busier than usual, twice an evening.

Google shows how busy a place is now against its usual for the hour, and has no official way to read it. Until October 2026
Kestrel took an index made from it by PizzINT, whose site then closed. Since the autumn of 2026 Google Maps shows it to signed-in
people only, so SerpApi's Maps answers hold none (serpapi/public-roadmap issue 4316). Google Search still shows it to everyone, in
the panel of a place, and SerpApi reads that panel: the usual hours as numbers, the live state in words only ("Busier than
usual"). Its free plan is 250 lookups a month. So:
  - four places are looked up twice an evening, Washington time (SLOTS), by the first build that starts inside the slot. No other
    build asks anything: this series cannot be faster on the free plan;
  - a reading is the share of the places with a live word that are busier than usual, 0 to 100. It needs MIN_PLACES such
    places. With fewer there is no reading, never a zero;
  - every lookup that was answered is counted (history/cache/pizza_reads.csv), and past MONTH_CAP in 31 days nothing is asked.
The build log says Google's words for each place. Only the reading is kept, and never the key.

Untested (catalog.NOT_TESTED): on the page and in the forward record, outside the score.
"""
import datetime as dt
import os
import re
import urllib.parse

import config as C
import sources as S
import store

API = "https://serpapi.com/search.json"
KEY = "SERPAPI_KEY"
READS = "pizza_reads"
WHERE = "Arlington,Virginia,United States"
# (name, what its title must hold, street address): the independent places the public trackers read. The chains sell too little
# at one shop for Google to show a live state.
PLACES = (("Extreme Pizza", "extreme", "1419 S Fern St"),
          ("District Pizza Palace", "district", "2325 S Eads St"),
          ("We, The Pizza", "we, the pizza", "2100 Crystal Dr"),
          ("Nighthawk Brewery & Pizza", "nighthawk", "1201 S Joyce St"))
SLOTS = (("early", 19 * 60), ("late", 21 * 60))      # minutes after midnight in Washington; most of the places close at 22:00
SLOT_MIN = 85           # a slot is open this long, so two or three half-hourly builds can take it
MIN_PLACES = 2
MONTH_CAP = 248         # four places twice a day for 31 days; the free plan is 250
# Google's words for a place, from quiet to full. The live state is one of them, or says itself how it stands to the usual
WORDS = ("not busy", "not too busy", "a little busy", "as busy as it gets")


def washington(now):
    """now (UTC) on Washington's clock."""
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/New_York"))
    except Exception:       # no time-zone database: winter time, an hour off in summer
        return now.astimezone(dt.timezone(dt.timedelta(hours=-5)))


def slot_open(now):
    """-> (Washington date, slot name) when a reading is due at this time of day, else None."""
    w = washington(now)
    at = w.hour * 60 + w.minute
    return next(((w.date().isoformat(), name) for name, start in SLOTS if start <= at < start + SLOT_MIN), None)


def panel(answer, word, street):
    """The panel of the place in a search's answer, or None unless both its name and its street number and name match."""
    p = answer.get("knowledge_graph") or {}
    return p if word in str(p.get("title") or "").lower() and street.lower()[:9] in str(p.get("address") or "").lower() else None


def _words(info):
    """Google's phrase in plain small letters. SerpApi glues the waiting time to its end ("Less busy than usualUsually up to 15 min
    wait", 28 December 2026); it is cut off here."""
    says = re.sub(r"^live:?\s*", "", " ".join(str(info or "").lower().split()))
    return re.sub(r"(?<=.)(usually\b|no wait|up to \d|\d+[^a-z]*min).*$", "", says).strip()[:60]


def _rank(words):
    return next((i for i, w in enumerate(WORDS) if w in words), None)


def live(p, now):
    """What the panel says of the place now -> (Google's words, busier than usual: True, False, or None when it does not say)."""
    times = p.get("popular_times") or {}
    if not times:
        return "no busy hours listed", None
    state = times.get("live") or {}
    says = _words(state.get("info"))
    if not says or says.startswith("usually"):      # the usual for the hour, not a look at the place
        return "no live word now", None
    if "usual" in says:
        return says, "busier" in says
    w = washington(now)
    today = {" ".join(str(h.get("time")).upper().split()): _words(h.get("info"))
             for h in (times.get("graph_results") or {}).get(w.strftime("%A").lower()) or []}
    usual = today.get(" ".join(str(state.get("time")).upper().split())) or today.get(f"{w.hour % 12 or 12} {'AM' if w.hour < 12 else 'PM'}") or ""
    a, b = _rank(says), _rank(usual)
    return f"{says} ({usual or 'no usual word for this hour'})", None if a is None or b is None else a > b


def reading(got):
    """[busier than usual: True, False or None] -> the share that is, 0 to 100, or None when too few places say."""
    got = [g for g in got if g is not None]
    return 100 * sum(got) / len(got) if len(got) >= MIN_PLACES else None


def _ask(q):
    """One Google search through SerpApi -> its answer."""
    key = os.environ.get(KEY, "")
    try:
        out = S.get(API + "?" + urllib.parse.urlencode({"engine": "google", "hl": "en", "gl": "us", "location": WHERE, "q": q, "api_key": key}),
                    retries=2, wait=3, timeout=40)
    except Exception as e:
        raise RuntimeError(str(e).replace(key, "***") if key else str(e)) from None
    why = str(out.get("error") or "") if isinstance(out, dict) else "an answer that could not be read"
    if "returned any results" in why:       # Google found nothing: an answer, not a failure
        return {}
    if why:
        raise RuntimeError(f"SerpApi: {why[:120]}".replace(key or "\0", "***"))
    return out


def used(rows, now, days=31):
    """Lookups answered in the last `days` days. rows: [UTC time, Washington date, slot, lookups, places with a live word,
    reading, "read" | "none" (every place answered, too few of them live) | "failed" (asked again while the slot is open)]."""
    cut = (now - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")
    return sum(int(r[3]) for r in rows if r[0] >= cut)


def refresh(now=None):
    """Look the places up if a slot is open and not taken yet. Raises when there is no reading because something failed; the next
    build in the slot asks again. What was answered is written down first, so the count of lookups stays right."""
    now = now or dt.datetime.now(dt.timezone.utc)
    slot, rows = slot_open(now), store.cache_rows(READS)
    if not slot or any(tuple(r[1:3]) == slot and r[6] != "failed" for r in rows):
        return
    left = MONTH_CAP - used(rows, now)
    if left <= 0:
        raise RuntimeError(f"not asked: {MONTH_CAP} lookups used in 31 days, the free plan's limit")
    got, asked, wrong, said = [], 0, [], []
    for name, word, street in PLACES[:left]:
        if len(wrong) > 1:      # the service is down: no point in waiting for it twice more
            break
        try:
            answer = _ask(f"{name} {street} Arlington VA")
            asked += 1
            p = panel(answer, word, street)
            other = answer.get("knowledge_graph") or {}
            words, busier = live(p, now) if p else (f"another place came up ({other.get('title')}, {other.get('address')})"[:120] if other
                                                    else "no panel of its own", None)
            got.append(busier)
            said.append(f"{name}: {words}")
        except Exception as e:
            wrong.append(str(e))
            said.append(f"{name}: no answer")
    print(f"pizza, {slot[1]} reading: {'; '.join(said)}", flush=True)
    v = reading(got)
    if asked:
        store.cache_rows_save(READS, rows + [[now.strftime("%Y-%m-%dT%H:%M"), *slot, asked, sum(1 for g in got if g is not None),
                                              "" if v is None else f"{v:.1f}", "read" if v is not None else "failed" if wrong else "none"]])
    if v is None and wrong:
        raise RuntimeError(wrong[0][:200])


def daily(rows=None):
    """One value per Washington evening: the mean of its readings. -> [(date, value)]"""
    by = {}
    for r in store.cache_rows(READS) if rows is None else rows:
        if r[5]:
            by.setdefault(r[1], []).append(float(r[5]))
    return sorted((d, sum(v) / len(v)) for d, v in by.items())


_LAST = {}      # what went wrong this run, for the page's list of sources in trouble


def series():
    """The daily series. A failed evening does not hide the evenings before it: they are shown until they are too old
    (run.data_age), and the failure is listed by newest()."""
    _LAST.clear()
    try:
        refresh()
    except Exception as e:
        _LAST["why"] = str(e)
        print("pizza:", str(e)[:160], flush=True)
    pts = daily()
    if not pts:
        raise C.Pending(f"first reading pending (read in the evening, Washington time). {_LAST.get('why', '')}".strip())
    return pts


def newest():
    """The newest evening for the panel, or the reason when this run could not read one that was due."""
    if _LAST:
        raise RuntimeError(_LAST["why"])
    pts = daily()
    return {"d": pts[-1][0], "v": round(pts[-1][1], 1)} if pts else None
