"""One list of the country signal families: where each comes from, how it is scored, its warning direction, how late it runs,
the domain it would join and whether it lags (KESTREL_SPEC.md, section 6.1). Standard library only.

The rows are the table in docs/COUNTRY_LINES_PLAN.md. Before this module the same facts lived in three places: the warning
direction and kind in validate_country.FAMILIES (which needs numpy), the label in countrysignals.METRICS and the reader group
nowhere. validate_country.FAMILIES is now a view of FAMILIES (tested_view below), and a test checks the two agree, so a refit
of the signal tests reads exactly what the page reads.

A family with no domain is shown for sight only (how much the app can see, never a warning). `deaths` has a domain, but it
is a context number on every country, always: escalation weeks are made from UCDP's deaths, so it can never pass a test
against them without testing itself (COUNTRY_LINES_PLAN.md). ALWAYS_CONTEXT holds it.
"""

# id: (lake sources, kind, warning direction, delay in days, domain or None for sight only, lagging)
#   kind: "count" reads a read day with no row as 0; "share" and "level" read it as no value (countrysignals.METRICS)
#   delay: how many days behind the source usually runs; a family is late when its newest day is older than today minus
#          this delay minus 2 days (contract.health)
FAMILIES = {
    "news_conflict": (("gdelt",), "count", "up", 1, "information", False),
    "news_preforce": (("gdelt",), "count", "up", 1, "information", False),
    "tr_conflict": (("gdelt_tr",), "count", "up", 1, "information", False),
    "tr_preforce": (("gdelt_tr",), "count", "up", 1, "information", False),
    "fires": (("firms_n20", "firms_n21"), "count", "up", 1, "geospatial", False),
    "air_mil": (("adsb",), "count", "up", 1, "geospatial", False),
    "air_badgps": (("gpsjam",), "share", "up", 1, "geospatial", False),
    "net_blocked": (("ooni",), "share", "up", 1, "information", False),
    "airspace_warn": (("notam",), "count", "up", 1, "geospatial", False),
    "news_headlines": (("gnews",), "level", "up", 1, "information", False),
    "sea_incidents": (("ukmto",), "count", "up", 1, "geospatial", False),
    "wiki_en": (("wiki",), "level", "up", 1, "information", False),
    "wiki_local": (("wiki",), "level", "up", 1, "information", False),
    "air_aircraft": (("gpsjam",), "count", "down", 1, "geospatial", False),
    "net_bgp": (("ioda",), "level", "down", 1, "geospatial", False),
    "net_ping": (("ioda",), "level", "down", 1, "geospatial", False),
    "web_traffic": (("radar",), "level", "down", 1, "geospatial", False),
    "net_flows": (("radar",), "level", "down", 1, "geospatial", False),
    "port_calls": (("portwatch",), "count", "down", 8, "logistics", False),
    "lights": (("lights",), "level", "down", 1, "geospatial", False),
    "power_mean": (("entsoe",), "level", "down", 1, "logistics", False),
    # not in the signal tests (signal_tests.json does not list them), so a context number until it is tested
    "web_attacks": (("radar_attacks",), "level", "up", 1, "information", False),
    "no2": (("no2",), "level", "down", 2, "logistics", False),
    # UCDP publishes a month at a time, one to two months behind; always context (ALWAYS_CONTEXT)
    "deaths": (("ucdp",), "count", "up", 45, "geospatial", True),
    # sight only: how much the app can read, never a warning
    "news_events": (("gdelt",), "count", "up", 1, None, False),
    "tr_events": (("gdelt_tr",), "count", "up", 1, None, False),
    "net_tests": (("ooni",), "count", "up", 1, None, False),
}
SCALE = {"count": "count", "share": ("share", 1.0), "level": None}   # the scale stats.score_series reads for each kind
# A level outside a reading is shown with a floor: one SD is at least 1% of its usual, and at least one address block for the two
# network counts. Without it a tiny place that went from 7 blocks to 6, or Taiwan's 135,726 to 136,370, read the maximum
# (22 December 2026: 51 of the 233 strong country signals). A level that joins a reading keeps SCALE, the scale its test was run on.
LEVEL_PART = 0.01
LEVEL_STEP = {"net_bgp": 1.0, "net_ping": 1.0}
GROUP = {"logistics": "Logistics", "financial": "Markets", "behavioral": "People", "geospatial": "Physical", "information": "News"}
ALWAYS_CONTEXT = ("deaths",)

# The families validate_country.py tests, in the order it has always tested them (the order of its arrays and reports)
TESTED = ("news_conflict", "news_preforce", "tr_conflict", "tr_preforce", "fires", "air_mil", "air_badgps", "net_blocked",
          "airspace_warn", "news_headlines", "sea_incidents", "wiki_en", "wiki_local", "air_aircraft", "net_bgp", "net_ping",
          "web_traffic", "net_flows", "port_calls", "lights", "power_mean")


def sources(f):
    return FAMILIES[f][0]


def kind(f):
    return FAMILIES[f][1]


def shown_scale(f):
    """The scale of a family that is shown but is not in the reading: SCALE, with a floor for a level (LEVEL_PART, LEVEL_STEP)."""
    return ("level", LEVEL_PART, LEVEL_STEP.get(f, 0.0)) if kind(f) == "level" else SCALE[kind(f)]


def direction(f):
    return FAMILIES[f][2]


def delay(f):
    return FAMILIES[f][3]


def domain(f):
    return FAMILIES[f][4]


def lagging(f):
    return FAMILIES[f][5]


def group(f):
    """The reader name of the family's domain (News, Physical, Logistics...), or None for a sight-only family."""
    d = domain(f)
    return GROUP[d] if d else None


def tested_view():
    """validate_country.FAMILIES: {family: (sources, kind, direction, delay)} for the tested families, in TESTED order."""
    return {f: FAMILIES[f][:4] for f in TESTED}
