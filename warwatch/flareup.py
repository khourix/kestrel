"""The chance that fighting jumps in the next four weeks, from counts of attacks alone (standard library only).
docs/WARNING_PLAN.md set the rules, docs/WARNING.md has the test, tools/warning-study.py --fit writes data/flareup.json.

A jump is a week with 5 attacks or more and at least 3 times the median week of the year before, after 13 weeks without one.
Deaths play no part. The counts may come from any record of attacks by week: ACLED's weekly table or UCDP's events.
"""
import datetime as dt
import json
import math
import os
import statistics

import countrysignals as CS

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, "data", "flareup.json")
START = dt.date(1989, 1, 2)      # the first Monday of UCDP's record
LEAST, TIMES, BEFORE, QUIET = 5, 3, 52, 13
AHEAD = 4           # weeks ahead
CAP = 520           # weeks since the last jump or attack, at most
ALIVE = 10          # attacks in the last ten years below which a place gets no forecast of its own
NAMES = ("n1", "n2", "n4", "n13", "n52", "n156", "z1", "z2", "z4", "z8", "top_bar", "bar", "m4_bar", "m13_bar", "near", "near4",
         "spread", "bar_spreads", "since_jump", "since_attack", "jumps_3y")


def recorded(base=None):
    """({iso2: {day: attacks}}, set of days read): UCDP's events in the country record, each on the day it began."""
    base = base or CS.root()
    live = CS._live_days(base).get("ucdp", set())
    k = CS.FIELDS["ucdp"].index("conflict_events")
    out, read = {}, set()
    for y in CS.years(base, "ucdp"):
        r, rows = CS.read_year(base, "ucdp", y, live)
        read |= r
        for d, by in rows.items():
            for iso, vs in by.items():
                if vs[k] != "":
                    out.setdefault(iso, {})[d] = float(vs[k])
    return out, read


def known_weeks(read):
    """How many whole weeks since START are in the record without a gap."""
    d = START
    while d.isoformat() in read:
        d += dt.timedelta(days=1)
    return (d - START).days // 7


def weekly(by_day, n):
    """[attacks] for the first n weeks since START."""
    out = [0.0] * n
    for day, v in by_day.items():
        k = (dt.date.fromisoformat(day) - START).days // 7
        if 0 <= k < n:
            out[k] += v
    return out


def jumps(w):
    """One flag a week: is the count a jump on the year before?"""
    return [k >= BEFORE and v >= LEAST and v >= TIMES * statistics.median(w[k - BEFORE:k]) for k, v in enumerate(w)]


def starts(js):
    """The first week of each new jump: no other in the 13 weeks before."""
    return [bool(j) and not any(js[max(0, k - QUIET):k]) for k, j in enumerate(js)]


class Counts:
    """A place's attacks by week, read once and then asked about any week. first: the week the record of this place begins. The year
    after it only sets the usual, and a place gets no forecast until two years are in."""
    def __init__(self, w, first=0):
        self.w, self.js = [float(v) for v in w], [j and k >= first + BEFORE for k, j in enumerate(jumps(w))]
        self.since = first + 2 * BEFORE if first else 0
        self.c, self.c2, self.cj = [0.0], [0.0], [0]
        self.jump_at, self.attack_at, lj, la = [None], [None], None, None
        for k, v in enumerate(self.w):
            self.c.append(self.c[-1] + v)
            self.c2.append(self.c2[-1] + v * v)
            self.cj.append(self.cj[-1] + self.js[k])
            lj, la = (k if self.js[k] else lj), (k if v > 0 else la)
            self.jump_at.append(lj)
            self.attack_at.append(la)

    def total(self, k, n):
        return self.c[k] - self.c[max(0, k - n)]

    def alive(self, k):
        return k >= self.since and self.total(k, CAP) >= ALIVE

    def jumped(self, k):
        """Is a jump already known in the 13 weeks before week k?"""
        return self.cj[k] - self.cj[max(0, k - QUIET)] > 0

    def features(self, k):
        """What the first k weeks say; week k and later are not known yet."""
        t, L = self.total, math.log1p
        out = [L(t(k, n)) for n in (1, 2, 4, 13, 52, 156)]
        for a, b in ((1, 8), (2, 13), (4, 26), (8, 52)):
            now, was = t(k, a) / a, t(k - a, b) / b if k > a else 0.0
            out.append(min(8.0, max(-4.0, (now - was) / math.sqrt(was + 0.3))))
        year = self.w[max(0, k - BEFORE):k]
        bar = max(float(LEAST), TIMES * statistics.median(year)) if year else float(LEAST)
        top = L(max(self.w[max(0, k - 8):k], default=0.0)) - L(bar)
        m4, m13 = L(t(k, 4) / 4) - L(bar), L(t(k, 13) / 13) - L(bar)
        mean = t(k, 26) / 26
        sd = math.sqrt(max(0.0, (self.c2[k] - self.c2[max(0, k - 26)]) / 26 - mean * mean))
        since = lambda at: L(CAP if at is None else min(CAP, k - at))
        return out + [top, math.log(bar), m4, m13, max(0.0, top + 1), max(0.0, m4 + 1.5), L(sd), min(12.0, max(0.0, (bar - mean) / (sd + 0.5))),
                      since(self.jump_at[k]), since(self.attack_at[k]), L(self.cj[k] - self.cj[max(0, k - 156)])]


def load(path=None):
    try:
        with open(path or WEIGHTS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def version():
    return (load() or {}).get("version", "")


def chance(c, k, m):
    """P(a new jump starts in one of the four weeks ahead), knowing the first k weeks. None for a place with next to no attacks."""
    if not c.alive(k):
        return None
    if c.jumped(k):
        return 0.0
    z = m["w"][0] + sum(w * (x - mu) / sd for w, x, mu, sd in zip(m["w"][1:], c.features(k), m["mu"], m["sd"]))
    return 1 / (1 + math.exp(-min(30.0, max(-30.0, z))))
