"""What betting markets say about an attack in the next 28 days, theatre by theatre (standard library only).
docs/WARNING_PLAN.md set the rules, docs/WARNING.md has the test.

A market asks "US strikes Iran by 31 January?". Questions on the same act are one group whatever their date: ("strike", "US", "IRN").
Each price is put on 28 days, the group is their average, and a theatre takes its highest group. A group that came true in the last
28 days is left out: that attack is already under way, and warning of it is late.
"""
import datetime as dt
import math
import re

AHEAD = 28
NEAREST, FARTHEST = 5, 200      # days to a question's date outside which its price says little about the next 28 days
MONTHS = "january february march april may june july august september october november december".split()
_MON = "|".join(MONTHS)

# Who and where: name in the question -> ISO3 (or a group), the longest first where one holds another.
ACTORS = [("US", r"\bu\.?s\.?(?![a-z])|united states|american?\b|trump"), ("ISR", r"\bisrael|\bidf\b"), ("IRN", r"\biran|tehran|fordow|natanz|bushehr|kharg"), ("HOUTHI", r"houthi"), ("YEM", r"yemen"),
          ("HEZBOLLAH", r"(?<!kataib )(?<!kata'ib )hezbollah"), ("LBN", r"lebanon|beirut"), ("SYR", r"syria|damascus"), ("IRQ", r"\biraq"), ("PSE", r"gaza|hamas|west bank|rafah"),
          ("RUS", r"russia|moscow"), ("UKR", r"ukrain|kyiv|odesa|kharkiv|crimea"), ("NATO", r"\bnato\b"), ("POL", r"poland"), ("EST", r"estonia"),
          ("LTU", r"lithuania"), ("LVA", r"latvia"), ("FIN", r"finland"), ("MDA", r"moldova"), ("CHN", r"\bchina|chinese"), ("TWN", r"taiwan"),
          ("PHL", r"philippin"), ("JPN", r"japan"), ("PRK", r"north korea"), ("KOR", r"south korea"), ("IND", r"\bindian?\b"), ("PAK", r"pakistan"),
          ("AFG", r"afghan|taliban"), ("VEN", r"venezuela"), ("COL", r"colombia"), ("GUY", r"guyana"), ("CUB", r"\bcuba"), ("MEX", r"mexico"), ("SAU", r"saudi"),
          ("ARE", r"\buae\b|emirates|dubai"), ("QAT", r"qatar"), ("KWT", r"kuwait"), ("BHR", r"bahrain"), ("OMN", r"\boman"), ("JOR", r"\bjordan"), ("TUR", r"turk"),
          ("EGY", r"egypt"), ("AZE", r"azerbaijan"), ("ARM", r"armenia"), ("THA", r"thai"), ("KHM", r"cambodia"), ("SDN", r"\bsudan"), ("ETH", r"ethiopia"),
          ("ERI", r"eritrea"), ("COD", r"congo|\bdrc\b"), ("RWA", r"rwanda"), ("LBY", r"libya"), ("MLI", r"\bmali\b"), ("NER", r"\bniger\b"), ("NGA", r"nigeria"),
          ("SOM", r"somalia"), ("SHIPS", r"shipping|red sea|commercial ship|vessel"), ("EUR3", r"france|\buk\b|germany")]
ACTORS = [(k, re.compile(p, re.I)) for k, p in ACTORS]
GROUP_HOME = {"HOUTHI": "YEM", "HEZBOLLAH": "LBN"}
ABROAD = {"US", "ISR", "RUS", "CHN", "TUR", "SAU", "ARE", "EUR3", "NATO", "FRA", "GBR"}     # they strike far from home: only the place hit counts
NATO_EAST = ("POL", "EST", "LVA", "LTU", "FIN", "ROU")

ACT = [("invade", re.compile(r"invade|invasion|ground (?:offensive|operation|incursion|invasion|troops)|(?:forces|troops|military|soldiers) enters?\b|boots on", re.I)),
       ("blockade", re.compile(r"blockade|quarantine|close the strait|closes? (?:the )?strait|close hormuz", re.I)),
       ("strike", re.compile(r"\bstrikes?\b|\battacks?\b|\bbombs?\b|bombing|military (?:action|engagement|clash|operation|response|strike)|\bclash|\bfires? on\b|"
                             r"offensive|shoots? down|\bsinks?\b", re.I))]
NOT = re.compile(r"cease-?fire|\bends?\b(?! of)|ending|agree|\bdeal\b|peace|\bhalt|\bstops?\b|withdraw|\baid\b|visit|\bmeet|recogni|sanction|tariff|approve|\bvote|congress|"
                 r"resolution|how many|how long|between \d|or more\b|less than|exactly|nobel|election|\bsays?\b|mention|missile (?:test|launch)|nuclear test|announce|"
                 r"\bno\b|\bnot\b|\bnext\b|\boil\b(?! facilit| infra| field)|price|cyber|continues|counter-?attack|\d+ countries|1 countr|declare|\bwho\b|\bwhich\b|"
                 r"name of|terror|assassin|\bkill|accuse|responsible|refuel|on (?:" + _MON + r") \d+(?:, 20\d\d)?(?: ?\(?et\)?)?\s*\??$|on (?:mon|tues|wednes|thurs|fri|satur|sun)day|"
                 r"during week|week of|day of|captur|recaptur|nfl|cricket", re.I)
CLASH = re.compile(r"\bclash|\bx\b|engagement", re.I)      # a question on a fight between two sides, with neither of them the one attacked
PART = re.compile(r"nuclear (?:facilit|site|plant)|fordow|natanz|power plant|bushehr|kharg|oil (?:facilit|infra|field)|gas field|embassy|consulate|airport|\bport\b|tanker|"
                  r"pipeline|bridge|facility|base\b|refiner|desalin|\bmajor\b|dam\b|capital|leader|tehran|kyiv|beirut|damascus|west bank|kremlin|moscow|crimea", re.I)
_BY = re.compile(r"\b(by|before|in|on|until|through)\b\s+(?:the\s+)?(?:end of\s+)?(?:(" + _MON + r")\s*(\d{1,2})?(?:st|nd|rd|th)?,?\s*(20\d\d)?|(20\d\d))", re.I)


def act(q):
    """("strike", ("US",), ("IRN",), part) for a question on an attack by a date, else None."""
    if not q or NOT.search(q):
        return None
    kind = next((k for k, p in ACT if p.search(q)), None)
    if not kind:
        return None
    found = sorted((m.start(), k) for k, p in ACTORS for m in [p.search(q)] if m)
    who = [k for _, k in found]
    if len(who) < 2:
        return None
    part = PART.search(q)
    return kind, tuple(who[:-1]), who[-1], (part.group(0).lower() if part else "")


def deadline(q, created, end):
    """The date a question asks about: read from its words, else the market's own end."""
    m = _BY.search(q or "")
    if m:
        how, mon, day, year, only = m.groups()
        if only:
            return dt.date(int(only) - (how.lower() == "before"), 12, 31)
        month = MONTHS.index(mon.lower()) + 1
        y = int(year) if year else created.year + (month < created.month - 1)
        try:
            if day:
                return dt.date(y, month, int(day))
            first = dt.date(y, month, 1)
            return first if how.lower() == "before" else (first + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
        except ValueError:
            pass
    return end


def in_28_days(p, left):
    """A price for "by a date `left` days off", as a chance for the next 28 days. A nearer date stands as it is."""
    p = min(max(p, 0.001), 0.995)
    return 1 - (1 - p) ** (AHEAD / left) if left > AHEAD else p


def group_chance(prices):
    """[(price, days left)] of one group -> its chance in the next 28 days, or None when no date is of use."""
    xs = [(in_28_days(p, n), math.exp(-abs(math.log(n / AHEAD)))) for p, n in prices if NEAREST <= n <= FARTHEST]
    return sum(x * w for x, w in xs) / sum(w for _, w in xs) if xs else None


def corrected(p, curve):
    p = min(max(p, 0.001), 0.999)
    return 1 / (1 + math.exp(-(curve[0] + curve[1] * math.log(p / (1 - p)))))


def landed(key, cores):
    """The theatres holding the place attacked, for an attack that has come: its attacker's own theatre is left out."""
    return places((key[0], (), key[2], key[3]), cores)


def places(key, cores):
    """The theatres a group is about, where its page lists it: those holding the place attacked, and the attacker's own unless it strikes
    far from home. counts() says for which of them it moves the warning."""
    kind, who, where, _ = key
    names = [where] + [w for w in who if w not in ABROAD]
    isos = set()
    for n in names:
        isos |= set(NATO_EAST) if n == "NATO" else {GROUP_HOME.get(n, n)}
    if where == "RUS" and "NATO" in who or where == "NATO":
        isos |= set(NATO_EAST)
    return sorted(t for t, core in cores.items() if isos & set(core))


def counts(key, cores, clash=False):
    """The theatres an open bet counts for: the place attacked alone, since that is where the attack would come (docs/WARNING.md, "After
    the test"). A clash counts for both sides, NATO against Russia for the eastern flank, and an attack on ships for the attacker's theatre."""
    _, who, where, _ = key
    return places(key, cores) if clash or where == "SHIPS" or where == "RUS" and "NATO" in who else landed(key, cores)
