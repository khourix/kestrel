# Plan: what is already happening, for every country

Written on 19 December 2026, before the rule below was run on any country. It fixes how a country's "Now" word (War,
Strikes, Tension, or none) is set from public monthly counts, when a hand-set word wins, and how the first run is checked.
Nothing here changes after the first run. A change is a new dated section at the end that gives its reason, and the first
run's list stays in the report (`docs/COUNTRY_NOW.md`).

This is method item 2 of the Kestrel spec (KESTREL_SPEC.md, section 6.3).

## Why a rule

Today "Now" is set by hand once a month for eight theatres (`config.CONTEXT`, `config.NOW_TIERS`). Country pages need it for
250 countries. Setting 250 words by hand each month would be slow and uneven, so the word comes from a written rule on
UCDP's and ACLED's monthly counts, and the hand word still wins where one is set. Now says what is already happening. It is
not a forecast, it is never coloured, and it never moves the reading or the level.

## What it builds

- `warwatch/countrynow.py`, standard library only. It reads the country record's UCDP columns (`deaths`, `deaths_state`,
  `conflict_events`, from `countrysignals`) and the lake's ACLED monthly sums (`countrydata.acled_outlook`'s input), and
  returns for each country `{"tier", "line", "month", "basis", "by"}`. `by` is `"rule"` or `"hand"`. `run.py` calls it after
  `countrydata`; the contract writes it to `data/v1/country/<iso3>.json` as `now` and to `data/v1/countries.json` as `now`.
- `config.COUNTRY_CONTEXT`: `{iso3: (line, "YYYY-MM", tier)}`, set by hand like `config.CONTEXT`, empty at first. An entry
  older than two months is ignored and the check below lists it.
- `tools/country-now-check.py` writes `docs/COUNTRY_NOW.md` from committed data.

## The months

The rule reads whole calendar months. The newest month is the newest complete month that UCDP's record has read every day of
(`history/country/read.csv`). ACLED's newest month is the one `acled_outlook` calls newest. If the two differ, each count
uses its own newest month, and the page says both. If UCDP's newest month is more than two months before today's month, the
word is shown with "as of <month>" and the health readout lists UCDP as late.

## The rule

Counts are UCDP's best estimates in UCDP's own country, as the country record assigns them.

1. **War.** UCDP deaths in state-based conflict (`deaths_state`) over the newest 12 months are at least 1,000, and over the
   newest 3 months at least 75. The first part is UCDP's own line for a war (1,000 battle-related deaths in a year). The
   second keeps a war that has stopped from reading as War for a year after.
2. **Strikes.** Not War, and either:
   - UCDP deaths in state-based conflict over the newest 3 months are at least 25 (UCDP's line for an armed conflict, in a
     quarter instead of a year), or
   - ACLED's political violence events in its newest month are at least 10 and at least three times the median of the 12
     months before it.
   The Guide's word for it: force was used by or against a state in the last three months, short of war.
3. **Tension.** Neither, and either:
   - UCDP recorded at least one death in state-based conflict in the country in the newest 12 months, or
   - the country is a core member or a party (`theatres.json`) of a theatre whose hand word is War or Strikes.
4. **None.** Anything else. The page shows no word, and never writes "peace" or "calm".

The thresholds (1,000 in 12 months, 75 in 3, 25 in 3, 10 events and three times the 12-month median, one death in 12 months)
were chosen from UCDP's published definitions and fixed here before the first run.

## When the hand word wins

1. A country entry in `config.COUNTRY_CONTEXT` wins.
2. Otherwise, for a **core** member of a theatre in `config.CONTEXT`, the theatre's word and line win. A party or a neighbour
   takes the rule's word, because the theatre's war may not be fought on its soil (Russia is a party to Ukraine).
3. Otherwise the rule's word stands.

The page always says which it is: "Set by hand, December 2026" or "From UCDP and ACLED counts, November 2026", with the
counts behind the word in the Context tab.

## The first run and its check

The first run computes every country's word for the newest month and writes `docs/COUNTRY_NOW.md`:

- every country with a word, its counts, and which part of the rule gave it;
- every core member of the eight hand-set theatres, the rule's word beside the hand word, and whether they agree;
- the five countries nearest each threshold, so a reader can see what a small change in counts would do.

The check is a reading, not a statistic, because Now is a label and not a forecast. Anthony reads the list and signs it
off in the PR that turns the word on. Until then country pages show the hand word for core members only and no word
elsewhere. Disagreements with the hand words do not change the thresholds: they are listed, and the hand word goes on
winning for core members. A threshold changes only through a dated section here, and the new run's list goes in the report
beside the first.

## Left out

- ACLED's own conflict index and its event rows. ACLED's licence keeps rows out of this public repo (PER_COUNTRY.md, known
  gaps); the rule reads monthly sums only.
- Escalation weeks. They train the country model and are never published (COUNTRY_MODEL_PLAN.md).
- A word for sea lanes. A lane shows its incidents and tripwires; Now belongs to countries and theatres.

## 22 December 2026: a theatre and its own country say one word

Thirteen theatres carry their own country's name (`theatres.pairs`: Iran, Iraq, Ukraine, Israel and nine more), and from the
makeover's step 4 each shares one page with that country. Two words for one place on one page would be a contradiction: on 22
December Iran the theatre said Strikes at sea, set by hand, while Iran the country said War, from the rule.

For these thirteen only, `countrynow.one_page` gives the pair one word. The country takes its theatre's word where that was set by
hand or came from another core member (Israel's comes from Palestine); a theatre with no word takes its country's. The basis says
which it was (`hand_theatre` or `theatre_member`), and the counts behind the rule stay on the Context tab. No threshold changes, no
other country changes, and the rule's own word stays in the report (`docs/COUNTRY_NOW.md`).
