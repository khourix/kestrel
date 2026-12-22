#!/usr/bin/env python3
"""What is already happening, for every country: the "Now" word (docs/COUNTRY_NOW_PLAN.md, written on 19 December 2026
before the rule was run on any country; KESTREL_SPEC.md section 6.3). Standard library only.

The word comes from a written rule on UCDP's and ACLED's monthly counts, and a hand-set word wins where one is set: an entry
in config.COUNTRY_CONTEXT first, then, for a core member of a theatre in config.CONTEXT, the theatre's word and line. Now says
what is already happening. It is not a forecast, it is never coloured, and it never moves the reading or the level.

Until Anthony signs off the first list (config.COUNTRY_NOW_RULE, K3b), now() gives the hand word for core members and no
word elsewhere, and the rule's word goes only to docs/COUNTRY_NOW.md (tools/country-now-check.py).
"""
import calendar
import datetime as dt
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config as C  # noqa: E402

# The thresholds, fixed in COUNTRY_NOW_PLAN.md before the first run
WAR_12M, WAR_3M = 1000, 75          # UCDP's line for a war (1,000 battle-related deaths in a year), and still fighting
STRIKES_3M = 25                     # UCDP's line for an armed conflict, in a quarter
ACLED_MIN, ACLED_TIMES, ACLED_BEFORE = 10, 3, 12
TENSION_12M = 1
HAND_MONTHS = 2                     # a COUNTRY_CONTEXT entry older than this is ignored
LATE_MONTHS = 2                     # UCDP's newest month further back than this from today's: "as of <month>"
ACLED_VIOLENCE = "political_violence"
HAND_TIERS = ("war", "strikes")     # a theatre with one of these hand words makes its core members and parties Tension


def month_of(day):
    return day[:7]


def add_months(mo, k):
    y, m = int(mo[:4]), int(mo[5:7]) + k
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return f"{y}-{m:02d}"


def months_between(a, b):
    """Whole months from a to b (YYYY-MM)."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def month_name(mo):
    return f"{calendar.month_name[int(mo[5:7])]} {mo[:4]}"


def ucdp_month(read_days):
    """The newest calendar month whose every day UCDP's record has read (history/country/read.csv), or None."""
    have = set(read_days or ())
    for mo in sorted({month_of(d) for d in have}, reverse=True):
        y, m = int(mo[:4]), int(mo[5:7])
        if all(f"{mo}-{d:02d}" in have for d in range(1, calendar.monthrange(y, m)[1] + 1)):
            return mo
    return None


def ucdp_sums(by_day, newest):
    """{iso2: {day: deaths in state-based conflict}} -> {iso2: (12 months, 3 months)} up to and including `newest`."""
    a12, a3 = add_months(newest, -11), add_months(newest, -2)
    out = {}
    for iso, days in (by_day or {}).items():
        s12 = s3 = 0.0
        for d, v in days.items():
            mo = month_of(d)
            if a12 <= mo <= newest:
                s12 += v
                if mo >= a3:
                    s3 += v
        out[iso] = (round(s12), round(s3))
    return out


def acled_months(rec, today):
    """countryacled.read()'s record -> (newest complete month, {iso3: {month: political violence events}}). The newest
    complete month is the newest month read before today's month, as countrydata.acled_outlook takes the month before the one
    the file was asked in."""
    cur = month_of(today)
    done = sorted(m for m in (rec or {}) if m < cur)
    out = {}
    for mo in done:
        for (iso3, kind), (events, _) in rec[mo].items():
            if kind == ACLED_VIOLENCE:
                out.setdefault(iso3, {})[mo] = events
    return (done[-1] if done else None), out


def acled_now(months, newest):
    """One country's {month: events} -> (events in the newest month, median of the 12 months before it), or (None, None)
    when ACLED does not cover the country in its newest month. A covered month with no events has a row of zeros, so a
    month with no row is before ACLED covered the country and is left out of the median."""
    if not newest or newest not in (months or {}):
        return None, None
    before = [months[m] for m in (add_months(newest, -k) for k in range(1, ACLED_BEFORE + 1)) if m in months]
    return months[newest], (statistics.median(before) if before else None)


def hand_tiers(theatres, context=None):
    """{iso3: [(theatre, role, (line, month, tier))]} for every country in a theatre with a hand word."""
    context = C.CONTEXT if context is None else context
    out = {}
    for t, m in theatres["theatres"].items():
        if t not in context:
            continue
        for role in ("core", "party"):
            for iso3 in m.get(role, []):
                out.setdefault(iso3, []).append((t, role, context[t]))
    return out


def rule(d12, d3, ev, usual, hand=()):
    """-> (tier or None, basis). basis names the part of COUNTRY_NOW_PLAN.md's rule that gave the word."""
    if d12 >= WAR_12M and d3 >= WAR_3M:
        return "war", "war"
    if d3 >= STRIKES_3M:
        return "strikes", "strikes_ucdp"
    if ev is not None and ev >= ACLED_MIN and usual is not None and ev >= ACLED_TIMES * usual:
        return "strikes", "strikes_acled"
    if d12 >= TENSION_12M:
        return "tension", "tension_ucdp"
    if any(tier in HAND_TIERS and role in ("core", "party") for _, role, (_, _, tier) in hand):
        return "tension", "tension_theatre"
    return None, ""


def _n(x):
    return f"{int(x):,}"


def rule_line(basis, d12, d3, ev, usual, umo, amo, hand=(), names=None):
    """The reader's line for the rule's word: what the counts say, never a judgement."""
    names = names or {}
    if basis == "war":
        return f"UCDP counted {_n(d12)} deaths in state-based fighting in the 12 months to {month_name(umo)}"
    if basis == "strikes_ucdp":
        return f"UCDP counted {_n(d3)} deaths in state-based fighting in the 3 months to {month_name(umo)}"
    if basis == "strikes_acled":
        return f"ACLED recorded {_n(ev)} political violence events in {month_name(amo)}, against a usual {usual:g} a month"
    if basis == "tension_ucdp":
        word = "death" if d12 == 1 else "deaths"
        return f"UCDP counted {_n(d12)} {word} in state-based fighting in the 12 months to {month_name(umo)}"
    if basis == "tension_theatre":
        t, role, (_, _, tier) = next(h for h in hand if h[2][2] in HAND_TIERS)
        return f"A {'party to' if role == 'party' else 'core member of'} {names.get(t, t)}, where {'a war' if tier == 'war' else 'strikes'} {'is' if tier == 'war' else 'are'} under way"
    return None


def fresh_hand(entry, today, months=HAND_MONTHS):
    """A COUNTRY_CONTEXT entry (line, YYYY-MM, tier) counts while it is at most `months` months old."""
    return entry is not None and months_between(entry[1], month_of(today)) <= months


def now(ucdp, acled, iso3, iso2, theatres, today, context=None, country_context=None, rule_on=None, names=None):
    """-> CountryNow (KESTREL_SPEC.md section 5.4) for one country, plus "rule" (the rule's own word, for the report).
    ucdp: (newest month, ucdp_sums()); acled: (newest month, acled_months()'s dict); theatres: theatres.load()."""
    context = C.CONTEXT if context is None else context
    country_context = getattr(C, "COUNTRY_CONTEXT", {}) if country_context is None else country_context
    rule_on = getattr(C, "COUNTRY_NOW_RULE", False) if rule_on is None else rule_on
    umo, sums = ucdp
    amo, ac = acled
    d12, d3 = sums.get(iso2, (0, 0)) if umo else (0, 0)
    ev, usual = acled_now(ac.get(iso3), amo)
    hand = hand_tiers(theatres, context).get(iso3, [])
    tier, basis = rule(d12, d3, ev, usual, hand) if umo else (None, "")
    counts = {"deaths_state_12m": d12, "deaths_state_3m": d3, "acled_violence": ev,
              "acled_usual": round(usual, 1) if usual is not None else None, "ucdp_month": umo, "acled_month": amo if ev is not None else None}
    out = {"tier": tier, "line": rule_line(basis, d12, d3, ev, usual, umo, amo, hand, names), "by": "rule", "month": umo,
           "basis": basis, "counts": counts}
    if umo and months_between(umo, month_of(today)) > LATE_MONTHS:
        out["as_of"] = umo
    out["rule"] = {"tier": tier, "basis": basis}
    own = country_context.get(iso3)
    if fresh_hand(own, today):
        out.update(tier=own[2], line=own[0], by="hand", month=own[1], basis="hand")
    # a country never takes its theatre's sentence (docs/ROLLUP_PLAN.md, 21 December 2026): Oman read "Houthi strikes on Saudi
    # Arabia" while it held the GCC's hand word. With no word of its own it shows none, or Tension as a member of a theatre at war.
    elif not rule_on:
        out.update(tier=None, line=None, basis="")   # the withheld word leaves no trace but the counts
    return out


def stale_hand(today, country_context=None):
    """COUNTRY_CONTEXT entries older than HAND_MONTHS: ignored, and listed by the check."""
    country_context = getattr(C, "COUNTRY_CONTEXT", {}) if country_context is None else country_context
    return sorted(k for k, v in country_context.items() if not fresh_hand(v, today))


def inputs(signals, acled_rec, today):
    """run.py's and the check's inputs: (countrysignals.load()'s (values, days read), countryacled.read()) -> (ucdp, acled)."""
    vals, read = signals[0], signals[1]
    umo = ucdp_month(read.get("ucdp"))
    return (umo, ucdp_sums(vals.get("deaths_state"), umo) if umo else {}), acled_months(acled_rec, today)


SEVERITY = {"war": 3, "strikes": 2, "tension": 1}


def _short(cn, name):
    """A member's Now as a theatre's line: the word, the place, and what the counts say, briefly."""
    k, mo = cn.get("counts") or {}, cn.get("month")
    b = cn.get("basis")
    if b == "war":
        return f"War in {name}: {_n(k['deaths_state_12m'])} deaths in the 12 months to {month_name(mo)} (UCDP)"
    if b == "strikes_ucdp":
        return f"Strikes in {name}: {_n(k['deaths_state_3m'])} deaths in the 3 months to {month_name(mo)} (UCDP)"
    if b == "strikes_acled":
        return f"Strikes in {name}: {_n(k['acled_violence'])} violent events in {month_name(k.get('acled_month') or mo)} (ACLED)"
    if b == "tension_ucdp":
        return f"Tension in {name}: {_n(k['deaths_state_12m'])} {'death' if k['deaths_state_12m'] == 1 else 'deaths'} in the 12 months to {month_name(mo)} (UCDP)"
    return f"{name}: {cn.get('line')}" if cn.get("line") else None


def theatre_now(nows, theatres, today, names, context=None):
    """{theatre: (line, month, tier, member iso3 or None, by)}: a theatre's Now from its core members (docs/ROLLUP_PLAN.md,
    "Theatres without sign-off"): the most severe Now among them, with that member's line. A config.CONTEXT entry is an
    override while it is at most HAND_MONTHS old, then the members' word takes over with nobody's help. A member's own word
    counts only when it came from the rule or its own COUNTRY_CONTEXT entry, never from a theatre."""
    context = C.CONTEXT if context is None else context
    out = {}
    for t, m in theatres["theatres"].items():
        hand = context.get(t)
        if hand and fresh_hand(hand, today):
            out[t] = (hand[0], hand[1], hand[2] if len(hand) > 2 else None, None, "hand")
            continue
        best = None
        for iso3 in m.get("core", []):
            cn = nows.get(iso3) or {}
            if cn.get("basis") in ("", "tension_theatre", None) or cn.get("tier") not in SEVERITY:
                continue
            key = (SEVERITY[cn["tier"]], (cn.get("counts") or {}).get("deaths_state_12m") or 0)
            if best is None or key > best[0]:
                best = (key, iso3, cn)
        if best:
            _, iso3, cn = best
            out[t] = (_short(cn, names.get(iso3, iso3)), cn.get("month"), cn["tier"], iso3, "members")
    return out


def all_countries(rows, signals, acled_rec, theatres, today, theatre_out=None, **kw):
    """{iso3: CountryNow} for every row of countries.csv. Two passes: each country's own word first (the rule, or its own hand
    entry), then each theatre's Now from its core members (theatre_now), then Tension for members of a theatre at war or under
    strikes that have no word of their own. theatre_out: a dict that gets theatre_now's result, for the contract."""
    ucdp, acled = inputs(signals, acled_rec, today)
    import contract
    names = {t: contract.theatre_name(t, theatres) for t in theatres["theatres"]}
    cnames = {r["iso3"]: r.get("name", r["iso3"]) for r in rows}
    first = {r["iso3"]: now(ucdp, acled, r["iso3"], r["iso2"], theatres, today, names=names, context={}, **kw) for r in rows}
    tn = theatre_now(first, theatres, today, cnames, context=kw.get("context"))
    if theatre_out is not None:
        theatre_out.update(tn)
    eff = {t: (v[0], v[1], v[2]) for t, v in tn.items() if v[2]}
    out = {r["iso3"]: now(ucdp, acled, r["iso3"], r["iso2"], theatres, today, names=names, **dict(kw, context=eff)) for r in rows}
    import theatres as TH
    for t, iso3 in TH.pairs(theatres, rows).items():
        one_page(out, tn if theatre_out is None else theatre_out, t, iso3)
    return out


def one_page(nows, tn, t, iso3):
    """A theatre and the country of its name share a page (theatres.pairs), so they say one Now. The country takes the theatre's
    where it was set by hand or came from another core member (Israel's from Palestine); a theatre with none takes its country's.
    Until 22 December 2026 Iran the theatre said Strikes while Iran the country said War."""
    v, cn = tn.get(t), nows.get(iso3)
    if cn is None:
        return
    if v and v[2]:
        if v[3] != iso3:
            hand = v[4] == "hand"
            cn.update(line=v[0], month=v[1], tier=v[2], by="hand" if hand else "rule", basis="hand_theatre" if hand else "theatre_member", theatre=t)
            cn.pop("as_of", None)
    elif cn.get("tier"):
        tn[t] = (cn["line"], cn.get("month"), cn["tier"], iso3, "members")


def public(cn):
    """The CountryNow a country file carries, without the rule's own word (kept for the report)."""
    return {k: v for k, v in cn.items() if k != "rule"}
