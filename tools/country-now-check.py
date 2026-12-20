#!/usr/bin/env python3
"""The first list of country Now words (docs/COUNTRY_NOW_PLAN.md, written on 19 December 2026 before the rule was run on any
country), on committed data, and the report docs/COUNTRY_NOW.md.

    python3 tools/country-now-check.py [--out docs/COUNTRY_NOW.md]

It runs countrynow's rule on every country for the newest months (as if config.COUNTRY_NOW_RULE were on) and lists:
every country the rule gives a word, with its counts and the part of the rule that gave it; every core member of the
hand-set theatres, the rule's word beside the hand word; the five countries nearest each threshold; and any
config.COUNTRY_CONTEXT entry too old to count. The check is a reading, not a statistic: Anthony reads the list and signs it
off in the PR that turns the word on (KESTREL_SPEC.md, K3b). Standard library only.
"""
import argparse
import datetime as dt
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))

import config as C  # noqa: E402
import contract  # noqa: E402
import countries as K  # noqa: E402
import countryacled as CA  # noqa: E402
import countrynow as N  # noqa: E402
import countrysignals as CS  # noqa: E402
import theatres as TH  # noqa: E402

OUT = os.path.join(ROOT, "docs", "COUNTRY_NOW.md")
WORD = {"war": "War", "strikes": "Strikes", "tension": "Tension", None: "none"}
PART = {"war": "1. War", "strikes_ucdp": "2. Strikes (UCDP, 3 months)", "strikes_acled": "2. Strikes (ACLED, newest month)",
        "tension_ucdp": "3. Tension (UCDP, 12 months)", "tension_theatre": "3. Tension (theatre at War or Strikes)", "": ""}


def fmt(x):
    if x is None:
        return "n/a"
    return f"{x:,.1f}".rstrip("0").rstrip(".") if isinstance(x, float) else f"{x:,}"


def nearest(rows, nows, key, bar, label, k=5):
    """The k countries whose count is nearest a threshold (gap = count minus the bar), ties by name."""
    got = []
    for r in rows:
        v = key(nows[r["iso3"]]["counts"])
        if v is not None:
            got.append((abs(v[0] - v[1]), r["name"], v[0], v[1]))
    got.sort()
    out = [f"**{label}** (the bar: {bar})", "", "| Country | Count | Bar | Gap |", "|---|---|---|---|"]
    out += [f"| {n} | {fmt(v)} | {fmt(b)} | {fmt(round(v - b, 1))} |" for _, n, v, b in got[:k]]
    return out + [""]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    today = dt.date.today().isoformat()
    rows = sorted(K.load(), key=lambda r: r["name"])
    tm = TH.load()
    signals = CS.load(days=480)
    rec = CA.read()
    nows = N.all_countries(rows, signals, rec, tm, today, rule_on=True)
    (umo, _), (amo, _) = N.inputs(signals, rec, today)
    names = {r["iso3"]: r["name"] for r in rows}

    L = ["# Country Now: the first list", "",
         f"Written by `tools/country-now-check.py` on {today}, on committed data, under the rules of `COUNTRY_NOW_PLAN.md`",
         "(written on 19 December 2026, before the rule was run on any country). Nothing in this report is edited by hand; rerun",
         "the tool to rewrite it.", "",
         f"Months: UCDP's newest month read whole is **{N.month_name(umo) if umo else 'none'}**; ACLED's newest complete month is",
         f"**{N.month_name(amo) if amo else 'none'}**. Each count uses its own newest month. UCDP counts are deaths in state-based",
         "conflict, by the country record's assignment; ACLED counts are political violence events.", "",
         "Until Anthony signs this list off (KESTREL_SPEC.md, K3b), country pages show the hand word for core members of the",
         "hand-set theatres and no word anywhere else. Disagreements below do not change the thresholds.", ""]

    worded = [r for r in rows if nows[r["iso3"]]["rule"]["tier"]]
    from collections import Counter
    n_by = Counter(nows[r["iso3"]]["rule"]["tier"] for r in worded)
    L += ["## Every country the rule gives a word", "",
          f"{len(worded)} of {len(rows)} countries: {n_by.get('war', 0)} War, {n_by.get('strikes', 0)} Strikes, "
          f"{n_by.get('tension', 0)} Tension. The rest get no word, and the page never writes \"peace\" or \"calm\".", "",
          "| Country | Rule's word | Part of the rule | UCDP deaths, 12 months | UCDP deaths, 3 months | ACLED events, newest month | ACLED usual (median of 12 months before) | Shown now |",
          "|---|---|---|---|---|---|---|---|"]
    order = {"war": 0, "strikes": 1, "tension": 2}
    for r in sorted(worded, key=lambda r: (order[nows[r["iso3"]]["rule"]["tier"]], r["name"])):
        cn = nows[r["iso3"]]
        c = cn["counts"]
        shown = f"{WORD[cn['tier']]} (hand)" if cn["by"] == "hand" else "none"
        L.append(f"| {r['name']} | {WORD[cn['rule']['tier']]} | {PART[cn['rule']['basis']]} | {fmt(c['deaths_state_12m'])} | "
                 f"{fmt(c['deaths_state_3m'])} | {fmt(c['acled_violence'])} | {fmt(c['acled_usual'])} | {shown} |")

    L += ["", "## Core members of the hand-set theatres", "",
          "The hand word wins for a core member (COUNTRY_NOW_PLAN.md, \"When the hand word wins\"). A party or a neighbour takes the",
          "rule's word.", "",
          "| Theatre | Country | Hand word | Hand line | Rule's word | Part of the rule | Agree |", "|---|---|---|---|---|---|---|"]
    agree = total = 0
    for t, (line, mo, tier) in C.CONTEXT.items():
        for iso3 in tm["theatres"].get(t, {}).get("core", []):
            cn = nows.get(iso3)
            if not cn:
                continue
            same = cn["rule"]["tier"] == tier
            agree += same
            total += 1
            L.append(f"| {contract.theatre_name(t, tm)} | {names.get(iso3, iso3)} | {WORD[tier]} | {line} ({mo}) | "
                     f"{WORD[cn['rule']['tier']]} | {PART[cn['rule']['basis']]} | {'yes' if same else 'no'} |")
    L += ["", f"The rule agrees with the hand word for {agree} of {total} core members.", ""]

    L += ["## The five countries nearest each threshold", "",
          "What a small change in the counts would do. The gap is the count minus the bar.", ""]
    L += nearest(rows, nows, lambda c: (c["deaths_state_12m"], N.WAR_12M) if c["deaths_state_3m"] >= N.WAR_3M else None,
                 f"{N.WAR_12M:,}", f"War: UCDP deaths over 12 months, among countries with at least {N.WAR_3M} over 3 months")
    L += nearest(rows, nows, lambda c: (c["deaths_state_3m"], N.WAR_3M) if c["deaths_state_12m"] >= N.WAR_12M else None,
                 f"{N.WAR_3M}", f"War: UCDP deaths over 3 months, among countries with at least {N.WAR_12M:,} over 12 months")
    L += nearest(rows, nows, lambda c: (c["deaths_state_3m"], N.STRIKES_3M), f"{N.STRIKES_3M}", "Strikes: UCDP deaths over 3 months")
    L += nearest(rows, nows, lambda c: (c["acled_violence"], max(N.ACLED_MIN, N.ACLED_TIMES * c["acled_usual"]))
                 if c["acled_violence"] is not None and c["acled_usual"] is not None else None,
                 f"{N.ACLED_MIN} events and {N.ACLED_TIMES} times the usual, whichever is higher", "Strikes: ACLED events in the newest month")
    L += nearest(rows, nows, lambda c: (c["deaths_state_12m"], N.TENSION_12M), f"{N.TENSION_12M}", "Tension: UCDP deaths over 12 months")

    stale = N.stale_hand(today)
    L += ["## Hand entries for countries", "",
          (f"`config.COUNTRY_CONTEXT` has {len(getattr(C, 'COUNTRY_CONTEXT', {}))} entries; too old to count: {', '.join(stale)}." if stale else
           f"`config.COUNTRY_CONTEXT` has {len(getattr(C, 'COUNTRY_CONTEXT', {}))} entries, none too old to count."), ""]
    with open(a.out, "w") as f:
        f.write("\n".join(L))
    print(f"{len(worded)} countries with a word ({dict(n_by)}); core members agree {agree} of {total}")


if __name__ == "__main__":
    main()
