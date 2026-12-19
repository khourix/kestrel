"""Phase 5b: a theatre's daily series from its core members' country record (standard library only). docs/THEATRE_ROUTES_PLAN.md
sets the rules ("Evidence: the step 2 sums"). The build (theatremodel.py) adds members up through these functions; the fit
(validate_theatres.py) does the same with arrays, and a test checks the two agree.

    sum        counts, and levels that add up: the sum over the core members that have a reading among the LOOKBACK days up to
               the scoring day, on the days every one of them has a reading, so a missing member never reads as a fall
    pool       shares: each member's share times its own denominator, added up, over the sum of the denominators, from the
               build's minimum (20 aircraft, 50 internet tests)
    strongest  ratios and point readings that cannot be added: each member is scored on its own, and the theatre takes the
               strongest warning
"""
import datetime as dt

LOOKBACK = 450            # days up to the scoring day in which a member must have a reading to count in a sum (the points a score sees)
SUM = ("news_conflict", "news_preforce", "tr_conflict", "tr_preforce", "fires", "air_mil", "air_aircraft", "airspace_warn",
       "sea_incidents", "port_calls", "power_mean", "net_bgp", "net_ping", "wiki_en", "wiki_local", "news_headlines")
POOL = {"air_badgps": ("air_aircraft", 20.0), "net_blocked": ("net_tests", 50.0)}
STRONGEST = ("web_traffic", "net_flows", "lights")


def how(fam):
    return "sum" if fam in SUM else "pool" if fam in POOL else "strongest" if fam in STRONGEST else None


def _lo(cut):
    return (dt.date.fromisoformat(cut) - dt.timedelta(days=LOOKBACK - 1)).isoformat()


def counting(series, cut):
    """The members that count in a sum on a scoring day whose newest point may be `cut` (ISO date): those with a reading in the
    LOOKBACK days up to it. series: {member: {day: value}}."""
    lo = _lo(cut)
    return sorted(m for m, s in series.items() if any(lo <= d <= cut for d in s))


def summed(series, cut):
    """{day: sum} on or before cut, over the members that count, on the days every one of them has a reading."""
    act = counting(series, cut)
    if not act:
        return {}
    days = set.intersection(*({d for d in series[m] if d <= cut} for m in act))
    return {d: sum(series[m][d] for m in act) for d in sorted(days)}


def pooled(shares, dens, minimum, cut):
    """{day: pooled share in percent} on or before cut. shares and dens: {member: {day: value}}; a member counts on a day when it
    has both."""
    days = set()
    for s in shares.values():
        days |= {d for d in s if d <= cut}
    out = {}
    for d in sorted(days):
        num = den = 0.0
        for m, s in shares.items():
            if d in s and d in dens.get(m, {}):
                num += s[d] / 100.0 * dens[m][d]
                den += dens[m][d]
        if den >= minimum and den > 0:
            out[d] = 100.0 * num / den
    return out
