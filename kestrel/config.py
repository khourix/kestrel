"""Groups, theatres and thresholds. Series themselves live in catalog.py.

Every PSC, HS and CPV code is a hypothesis to verify against the official
code manuals; each series in the catalogue carries a `why` line.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import countries as _countries  # noqa: E402


class Pending(RuntimeError):
    """A feed that is working but has no history yet (its job has only just started, or the archive is still filling).
    run.py shows it as 'collecting', not as a failure."""


# Five independent evidence groups. A theatre's level counts how many fire at once.
DOMAINS = {
    "logistics": "Logistics & procurement",
    "financial": "Financial & markets",
    "behavioral": "Human & behavioral",
    "geospatial": "Geospatial & physical",
    "information": "Information space",
}
GROUP_HELP = {
    "logistics": "Armies must buy, ship and stock before they fight: contracts, tenders and trade flows.",
    "financial": "Money moves before armies: defence stocks, currencies, fuel and prediction markets.",
    "behavioral": "What governments, airlines and citizens do when they expect trouble: advisories, evacuations, alerts.",
    "geospatial": "Observable physical activity: aircraft, ships, jamming, closed airspace, internet blackouts.",
    "information": "How the news and event record shifts: warning language, military-posture events.",
}
# theatre -> name, map focus (lon_min, lon_max, lat_min, lat_max), countries to outline on the map
THEATRES = {
    "ukraine": {"name": "Ukraine", "view": (20, 46, 42, 56),
                "countries": ["Ukraine", "Russia", "Belarus", "Moldova"]},
    "europe_east": {"name": "Eastern flank", "view": (8, 36, 48, 62),
                    "countries": ["Poland", "Lithuania", "Latvia", "Estonia", "Finland", "Romania"]},
    "iran": {"name": "Iran", "view": (42, 70, 11, 40), "countries": ["Iran"]},
    "iraq": {"name": "Iraq", "view": (36, 52, 27, 39), "countries": ["Iraq"]},
    "gulf": {"name": "GCC", "view": (34, 62, 14, 32),
             "countries": ["Saudi Arabia", "United Arab Emirates", "Qatar", "Bahrain", "Kuwait", "Oman"]},
    "lebanon": {"name": "Lebanon", "view": (32, 40, 31, 36), "countries": ["Lebanon"]},
    "syria": {"name": "Syria", "view": (33, 45, 30.5, 38.5), "countries": ["Syria"]},
    "yemen": {"name": "Yemen", "view": (34, 60, 8, 22),
              "countries": ["Yemen", "Saudi Arabia", "Oman", "Djibouti", "Eritrea", "Somalia"]},
    "israel": {"name": "Israel", "view": (28, 42, 26, 36),
               "countries": ["Israel", "Lebanon", "Palestine", "Syria", "Jordan", "Egypt"]},
    "taiwan": {"name": "Taiwan Strait", "view": (112, 132, 16, 32), "countries": ["Taiwan"]},
    "scs": {"name": "South China Sea", "view": (105, 125, 2, 22), "countries": ["Philippines", "Vietnam"]},
    "korea": {"name": "Korea", "view": (121, 136, 32, 44), "countries": ["South Korea", "North Korea"]},
    "southasia": {"name": "South Asia (India-Pakistan)", "view": (60, 92, 20, 40), "countries": ["India", "Pakistan"]},
    "libya": {"name": "Libya", "view": (8, 28, 18, 38), "countries": ["Libya"]},
    "sudan": {"name": "Sudan", "view": (20, 40, 3, 23), "countries": ["Sudan", "S. Sudan"]},
    "drc": {"name": "DR Congo", "view": (10, 36, -14, 6), "countries": ["Dem. Rep. Congo"]},
    "venezuela": {"name": "Americas (Venezuela and Caribbean)", "view": (-85, -55, 0, 16), "countries": ["Venezuela", "Guyana"]},
    "global": {"name": "Global", "view": (-100, 150, -20, 64), "countries": []},
}
# Main tabs: the market-moving theatres. A region with several sub-theatres shows them as a secondary tab row;
# a region with one sub-theatre is that theatre. Region level = the highest sub-theatre level.
# theatre -> (context line, month it was set, "now" tier): overrides only. Since 21 December 2026 a theatre's Now comes from its
# core members (countrynow.theatre_now, docs/ROLLUP_PLAN.md): the most severe Now among them, with that member's line. An entry
# here wins while it is at most two months old (countrynow.HAND_MONTHS) and then lapses, so the members' word takes over with
# nobody's help; renew one only when the members' word is wrong. It never changes a level, and no country takes its line.
# The tier is the app's "Now" answer beside the build-up level: "war" (fighting under way), "strikes" (strikes or attacks, not a
# war) or "tension" (a stand-off with no fighting).
CONTEXT = {
    "ukraine": ("War under way", "2026-12", "war"),
    "iran": ("Strikes at sea", "2027-01", "strikes"),
    "gulf": ("Houthi strikes on Saudi Arabia", "2026-12", "strikes"),
    "lebanon": ("Israeli strikes under way", "2026-12", "strikes"),
    "yemen": ("Conflict under way", "2026-12", "war"),
    "israel": ("Conflict under way", "2026-12", "war"),
    "sudan": ("War under way", "2026-12", "war"),
    "drc": ("Conflict under way", "2026-12", "war"),
    "southasia": ("Ceasefire holding", "2027-01", "tension"),
    "scs": ("Stand-off at sea", "2027-01", "tension"),
}
NOW_TIERS = ("war", "strikes", "tension")
# Country Now (countrynow.py, docs/COUNTRY_NOW_PLAN.md): iso3 -> (line, month it was set, tier), set by hand like CONTEXT and
# empty at first. It wins over the rule and over a theatre's word; an entry more than two months old is ignored.
COUNTRY_CONTEXT = {}
# The rule's word shows on country pages only once Anthony has read its first list (docs/COUNTRY_NOW.md) and signed it off
# (KESTREL_SPEC.md, K3b). Until then every country without its own entry shows none.
COUNTRY_NOW_RULE = True   # switched on by K3b, 20 December 2026: Anthony signed off the first list
# The day K3b switches the rule on ("YYYY-MM-DD"), set in the same PR: What changed leaves out country Now moves on or before it,
# which are the switch and not news (placechanges._now_quiet, review of K8c). None until then.
COUNTRY_NOW_SINCE = "2026-12-21"   # K3b; with the day after it, covers a merge late on the 20th or on the 21st
# The day a theatre's Now began to come from its core members' (#160) instead of a hand entry: theatre Now moves on it and the day
# after are that change of method, not news (placechanges._now_quiet).
THEATRE_NOW_SINCE = "2026-12-21"
# K9 (phase 5b): the 17 theatres read their core members' summed signals in the composite (theatrefrommembers.py); Anthony chose
# on 20 December 2026 to switch it on without the four-week side-by-side. The chance model is not touched (THEATRE_ROUTES.md).
THEATRE_FROM_MEMBERS = True
# The switch day: theatre level moves on it and the day after are the change of method, not news (contract.level_items,
# placechanges), and the feed carries one routine item saying so.
THEATRE_SUMS_SINCE = "2026-12-21"
# The day a country's level moved from its reading to its escalation chance (data/country_weights.json level_source): country level
# moves on it and the day after are that change of method, not news (placechanges._level_quiet).
LEVEL_CHANCE_SINCE = "2026-12-21"
# A theatre's level is its early warning (warning.py, docs/WARNING.md) in place of its countries' chances. False puts it back.
THEATRE_WARNING = True
# The day that began: theatre level moves on it and the day after are the change of method, not news (placechanges._warning_quiet).
THEATRE_WARNING_SINCE = "2026-12-22"
# theatre -> (the question the theatre page opens with, the series that answer it, in order of preference, and how to word the
# answer). Set by hand like CONTEXT. contract.question answers from the first series that has data, and only says what the series
# says: "flow" compares the last 7 days with the strait's normal traffic (SEA_NORMAL) by the same source's count, names what any other
# source counts, and adds the official attacks on ships in the listed lanes; "count" says how many there were in the last 7 days.
QUESTIONS = {
    "iran": ("Is the Strait of Hormuz open?", ("portwatch_hormuz", "hormuz_cross_iran"), "flow",
             "hormuz", ("hormuz", "persian_gulf", "gulf_of_oman")),
    "gulf": ("Is the Strait of Hormuz open?", ("portwatch_hormuz", "hormuz_cross_iran"), "flow",
             "hormuz", ("hormuz", "persian_gulf", "gulf_of_oman")),
    "yemen": ("Are ships using the Red Sea?", ("portwatch_bab",), "flow", "bab", ("bab_el_mandeb", "red_sea", "gulf_of_aden")),
    "israel": ("Are sirens sounding?", ("tzeva_israel",), "count"),
    "ukraine": ("Are air-raid alerts sounding across Ukraine?", ("uaair_ukraine",), "count"),
}
# A strait's normal traffic: ships a day (IMF PortWatch annual averages) and the years it is the average of, before the trouble
# that thinned it. A usual learned from the last year or the last 90 days follows a closure down: by December 2026 Hormuz's own
# last year said 5 a day and its last 90 days 3, so an all but closed strait read "as usual". Straits not listed here use the best
# year in their own record (lanes.normal). Checked 21 December 2026: Hormuz 89.7 a day in 2023 to 2025 (globaloilshock.com, from
# PortWatch; our own record's best year says 91), Bab el-Mandeb 73.7 and Suez 73.7 in 2023 (portolan.cc and others, from
# PortWatch), before the Red Sea attacks that began in November 2023, which our record (from July 2024) does not reach back to.
SEA_NORMAL = {"hormuz": (90, "2023 to 2025"), "bab": (74, "2023"), "suez": (74, "2023")}
REGIONS = [
    ("mideast", "Middle East", ["iran", "israel", "yemen", "iraq", "gulf", "lebanon", "syria"]),
    ("europe_r", "Europe", ["ukraine", "europe_east"]),
    ("eastasia_r", "East Asia", ["taiwan", "scs", "korea"]),
    ("southasia_r", "South Asia", ["southasia"]),
    ("africa_r", "Africa", ["libya", "sudan", "drc"]),
    ("americas_r", "Americas", ["venezuela"]),
]
# The region the board files a provisional theatre under (theatres.json); one opened by rule goes by its first core country's continent.
NEW_REGION = {"horn": "africa_r", "lake_chad": "africa_r", "sahel": "africa_r", "car": "africa_r", "mozambique": "africa_r", "myanmar": "eastasia_r",
              "afpak": "southasia_r", "thai_cambodia": "eastasia_r"}
# Sub-theatres: countries drawn into a parent theatre's war rather than fronts of their own. Each answers "will this country
# be struck, or used to strike, within 30 days?". Labels are filed by where an event happens (events.csv `site_theatre`) and
# still count for the parent, so the parents' histories do not change. The model reads a sub-theatre's own evidence and its
# parents' (the stronger of the two per family), shares the family weights, and pools its base rate toward the region's
# own theatres (validate.py). Region level stays the worst child.
SUBTHEATRES = {"iraq": {"parents": ["iran"], "pool": ["iran", "israel", "yemen"]},
               "gulf": {"parents": ["iran", "yemen"], "pool": ["iran", "israel", "yemen"]},
               "lebanon": {"parents": ["israel"], "pool": ["iran", "israel", "yemen"]},
               "syria": {"parents": ["israel", "iran"], "pool": ["iran", "israel", "yemen"]}}
# Spillover theatres: no war of their own, at risk because a neighbour's war reaches them. A description for the page,
# the same rule in every region; it does not change the fit (Eastern flank has enough events of its own to keep its own).
SPILLOVER = {"iraq": ["iran", "israel", "yemen"], "gulf": ["iran", "israel", "yemen"], "lebanon": ["israel"], "syria": ["israel", "iran"],
             "europe_east": ["ukraine"]}


def sites(v):
    """The sub-theatres an event happened in: events.csv `site_theatre`, several joined by ';' when it struck more than one."""
    return [t for t in (v or "").split(";") if t]


THRESH_SIGNAL = 3.0   # a group fires at or above this robust z (calibrated: ~5% Watch on pure noise)
THRESH_WATCH = 2.0
USER_AGENT = "kestrel/0.3 (public-data research; github.com/khourix/kestrel)"

# destination sets for trade series (ISO2 as Eurostat uses; names as Census prints)
PARTNERS = {
    "ukraine": {"iso": ["UA"], "names": ["UKRAINE"]},
    "europe_east": {"iso": ["PL", "LT", "LV", "EE", "FI", "RO"],
                    "names": ["POLAND", "LITHUANIA", "LATVIA", "ESTONIA", "FINLAND", "ROMANIA"]},
    "iran": {"iso": ["IR", "IQ"], "names": ["IRAN", "IRAQ"]},
    "yemen": {"iso": ["YE", "DJ", "OM"], "names": ["YEMEN", "DJIBOUTI", "OMAN"]},
    "israel": {"iso": ["IL", "JO", "LB"], "names": ["ISRAEL", "JORDAN", "LEBANON"]},
    "taiwan": {"iso": ["TW"], "names": ["TAIWAN"]},
    "korea": {"iso": ["KR"], "names": ["KOREA, SOUTH"]},
    "southasia": {"iso": ["IN", "PK"], "names": ["INDIA", "PAKISTAN"]},
}
BOXES = {   # lat_min, lat_max, lon_min, lon_max for military ADS-B counts and hazard warnings
    "ukraine": (44, 53, 22, 41),
    "europe_east": (49, 66, 14, 30),
    "iran": (24, 40, 44, 64),
    "yemen": (8, 21, 38, 56),
    "israel": (27, 37, 28, 40),
    "taiwan": (20, 28, 117, 126),
    "scs": (5, 20, 108, 122),
    "korea": (33, 43, 124, 132),
    "southasia": (23, 37, 66, 78),
    "libya": (24, 34, 10, 25),
    "sudan": (8, 22, 22, 38),
    "drc": (-12, 2, 12, 32),
    "venezuela": (0, 13, -76, -60),
    # Last, so a point already in a theatre's box keeps that theatre (osint.theatre_at takes the first box that holds it):
    "iraq": (29, 37.5, 38.5, 48.7),      # all of Iraq, Ain al-Asad (42.4E) included; the Iran box cuts Iraq at 44E
    "gulf": (16, 30.5, 34.5, 60),        # Saudi Arabia, Kuwait, Bahrain, Qatar, the UAE and Oman
    # The Levant boxes sit inside Israel's (and Syria's east inside Iraq's), so a point there stays with Israel or Iraq
    "lebanon": (33.0, 34.7, 35.0, 36.7),
    "syria": (32.3, 37.4, 35.6, 42.5),
}
THEATRE_BOX = BOXES
FIRS = {   # flight information regions queried in the FAA NOTAM service for each theatre
    "ukraine": ["UKBV", "UKLV", "UKOV", "UKDV", "UKXX"], "europe_east": ["EPWW", "EVRR", "EYVL", "EETT", "UMMV"],
    "iran": ["OIIX", "ORBB"], "iraq": ["ORBB"], "gulf": ["OKAC", "OBBB", "OTDF", "OMAE", "OEJD", "OOMM"],   # Iran keeps Baghdad, as it keeps Iraq's advisories
    "yemen": ["OYSC"], "israel": ["LLLL", "OLBB", "OSTT"], "taiwan": ["RCAA"],
    "lebanon": ["OLBB"], "syria": ["OSTT"],   # Israel keeps Beirut and Damascus
    "scs": ["RPHI", "VHHK"], "korea": ["RKRR", "ZKKP"], "southasia": ["OPKR", "OPLR", "VIDF", "VABF"],
    "libya": ["HLLL"], "sudan": ["HSSS"], "drc": ["FZZA"], "venezuela": ["SVZM"],
}
NGA_COVERED_FROM = "2026-08-01"   # first day NGA's current warnings feed lists cancelled as well as in-force warnings (bulk of cancelled ones start in August 2026)
NOTAM_PREFIX = {"ukraine": "UK", "yemen": "OY", "libya": "HL"}   # also match 4-letter ICAO locations with this prefix (US airports use 3 letters)
FIRMS_BOX = {   # satellite thermal boxes: wider than the aircraft boxes so they cover the Levant, Iraq and the Gulf states
    "ukraine": (44, 53, 22, 41), "europe_east": (49, 66, 14, 30),
    "iran": (22, 40, 38, 64),      # Iran, Iraq, Kuwait, Bahrain, Qatar, UAE, northern Oman, eastern Saudi Arabia
    "yemen": (8, 22, 34, 60),      # Yemen, Red Sea coasts, southern Oman, Horn of Africa coast
    "israel": (28, 38, 32, 44),    # Israel, Gaza, Lebanon, Syria, Jordan, Sinai
    "korea": (33, 43, 124, 132), "libya": (24, 34, 10, 25),   # skipped where crop burning swamps the signal: Sudan, DRC, India, Venezuela
}
FIRE_COUNTRIES = {   # NASA FIRMS yearly country files covering each FIRMS_BOX (names as FIRMS spells them, checked 15 Oct 2026); detections are clipped to the box
    "ukraine": ["Ukraine", "Russian_Federation", "Belarus", "Moldova", "Romania", "Poland", "Slovakia", "Hungary"],
    "europe_east": ["Poland", "Lithuania", "Latvia", "Estonia", "Finland", "Sweden", "Belarus", "Russian_Federation", "Germany", "Czech_Republic", "Slovakia", "Ukraine"],
    "iran": ["Iran", "Iraq", "Kuwait", "Bahrain", "Qatar", "United_Arab_Emirates", "Oman", "Saudi_Arabia", "Syria", "Turkey", "Jordan",
             "Armenia", "Azerbaijan", "Turkmenistan", "Afghanistan", "Pakistan", "Georgia"],
    "yemen": ["Yemen", "Saudi_Arabia", "Oman", "Eritrea", "Ethiopia", "Djibouti", "Somalia", "Sudan", "Egypt"],
    "israel": ["Israel", "Palestine", "Lebanon", "Syria", "Jordan", "Egypt", "Turkey", "Iraq", "Saudi_Arabia", "Cyprus"],
    "korea": ["Republic_of_Korea", "Dem_Rep_Korea", "China", "Japan"],
    "libya": ["Libya", "Tunisia", "Algeria", "Egypt", "Niger", "Chad", "Sudan"],
}
# Years that set the SEASONAL (farm-burning) baseline. Wars are left out so a burning front line is not learned as normal;
# other boxes use 2012 to the year before. Static sources (flares) use every year.
FIRE_CLIM_YEARS = {"ukraine": (2012, 2021), "europe_east": (2012, 2021), "israel": (2012, 2022)}
HUBS = {   # civil-traffic samples for GNSS-jamming and airspace-closure signals: (lat, lon, radius nm)
    "ukraine": [(46.8, 26.5, 250)],
    "europe_east": [(55.0, 22.5, 250)],
    "iran": [(26.0, 52.0, 250), (36.0, 44.0, 250)],
    "iraq": [(30.5, 47.8, 250), (36.2, 44.0, 250)],   # Basra and Erbil: public ADS-B receivers see no aircraft within 250 nm of Baghdad (checked 11 Oct, adsb.lol and adsb.fi), so the hubs sit on its southern and northern edges
    "gulf": [(25.2, 55.4, 200), (24.7, 46.7, 200)],
    "lebanon": [(33.8, 35.5, 120)],
    "syria": [(33.5, 36.3, 150), (36.2, 37.2, 150)],   # Damascus and Aleppo
    "yemen": [(18.0, 41.0, 250), (13.0, 48.0, 250)],
    "israel": [(32.0, 35.5, 250)],
    "taiwan": [(25.0, 121.2, 250)],
    "scs": [(14.6, 121.0, 250)],
    "korea": [(37.5, 127.0, 250)],
    "southasia": [(31.5, 74.3, 250), (28.6, 77.1, 250)],
    "libya": [(32.9, 13.2, 250)],
    "venezuela": [(10.6, -66.9, 250)],
}
# Each theatre's countries, in ISO codes. The code each source files a country under comes from the country table
# (data/countries.csv, docs/COUNTRIES.md), so a new theatre needs only its list here and a typo cannot name the wrong country.
ADVISE = {   # countries whose travel advice counts toward the theatre (US, UK and Canada)
    "ukraine": ["UA", "BY", "MD"], "europe_east": ["PL", "LT", "LV", "EE", "FI"], "iran": ["IR", "IQ"], "iraq": ["IQ"],
    "gulf": ["SA", "AE", "QA", "BH", "KW", "OM"], "lebanon": ["LB"], "syria": ["SY"], "yemen": ["YE", "SA", "OM", "DJ"],
    "israel": ["IL", "LB", "JO", "EG"], "taiwan": ["TW"], "scs": ["PH", "VN"], "korea": ["KR", "KP"], "southasia": ["IN", "PK"],
    "libya": ["LY"], "sudan": ["SD", "SS"], "drc": ["CD"], "venezuela": ["VE", "CO", "CU"],
}
EVENTS_IN = {   # countries whose GDELT events count toward the theatre
    "ukraine": ["UA", "BY", "MD"], "europe_east": ["PL", "LT", "LV", "EE", "FI", "RO"], "iran": ["IR"], "iraq": ["IQ"],
    "gulf": ["SA", "AE", "QA", "BH", "KW", "OM"], "lebanon": ["LB"], "syria": ["SY"], "yemen": ["YE"],
    "israel": ["IL", "LB"], "taiwan": ["TW"], "scs": ["PH", "VN"], "korea": ["KR", "KP"], "southasia": ["IN", "PK"],
    "libya": ["LY"], "sudan": ["SD", "SS"], "drc": ["CD"], "venezuela": ["VE"],
}
_ROWS = _countries.load()
FCDO = {t: _countries.lookups(_ROWS, cs)["fcdo"] for t, cs in ADVISE.items()}        # UK travel-advice slugs
STATE_ISO = {t: _countries.lookups(_ROWS, cs)["state"] for t, cs in ADVISE.items()}  # US advisory codes: mostly FIPS, as the feed uses
# The country each US code's main advisory is titled with. The feed files more than one item under some codes
# (Israel, the West Bank and Gaza all under IS), while the archived pages the history is rebuilt from carry one level per country.
STATE_NAME = {c: _countries.state_rows(_ROWS, c)[0]["name"] for cs in STATE_ISO.values() for c in cs}
GDELT_CC = {t: _countries.lookups(_ROWS, cs)["gdelt"] for t, cs in EVENTS_IN.items()}  # FIPS codes, as GDELT files events
GNEWS = {   # theatre -> headline search for warning-class language (Google News RSS)
    "ukraine": '(Ukraine OR Belarus) (mobilization OR "troops massing" OR reservists OR "airspace closed" OR "martial law")',
    "europe_east": '(Baltic OR Kaliningrad OR Suwalki OR Poland OR Lithuania) (troops OR exercise OR "airspace violation" OR "GPS jamming")',
    "iran": '(Iran OR IRGC OR Hormuz) (strike OR mobilization OR evacuate OR "airspace closed" OR "internet shutdown" OR "carrier strike group")',
    "iraq": '(Iraq OR Baghdad OR Erbil OR "Ain al-Asad" OR "Islamic Resistance in Iraq" OR "Kataib Hezbollah") (attack OR rocket OR drone OR strike OR "US forces" OR embassy)',
    "gulf": '("Saudi Arabia" OR UAE OR Qatar OR Bahrain OR Kuwait OR Oman OR "Al Udeid" OR Aramco) (attack OR missile OR drone OR strike OR intercepted OR "air defense")',
    "lebanon": '(Lebanon OR Beirut OR Hezbollah OR "southern Lebanon" OR "Bekaa") (strike OR airstrike OR rocket OR drone OR evacuate OR "airspace closed" OR embassy)',
    "syria": '(Syria OR Damascus OR Aleppo OR "Deir ez-Zor" OR Latakia) (strike OR airstrike OR rocket OR drone OR "US forces" OR offensive OR clashes)',
    "yemen": '(Houthi OR Yemen OR "Red Sea") (attack OR missile OR ship OR drone OR strike)',
    "israel": '(Israel OR Hezbollah OR Lebanon OR Gaza) (mobilization OR reservists OR evacuate OR "airspace closed" OR embassy)',
    "taiwan": '(Taiwan OR "Taiwan Strait" OR PLA) (drills OR blockade OR "air defense identification zone" OR "live-fire" OR invasion OR "coast guard")',
    "scs": '("South China Sea" OR Philippines OR "Second Thomas" OR Scarborough) (collision OR "water cannon" OR coast guard OR blockade OR "live-fire")',
    "korea": '("North Korea" OR Pyongyang OR "Korean Peninsula") (missile OR launch OR "nuclear test" OR artillery OR DMZ OR "troops")',
    "southasia": '(India OR Pakistan OR Kashmir OR "Line of Control") (strike OR shelling OR mobilization OR "airspace closed" OR ceasefire OR missile)',
    "libya": '(Libya OR Tripoli OR "Es Sider" OR "oil terminal") (clashes OR shutdown OR "force majeure" OR blockade OR militia)',
    "sudan": '(Sudan OR Khartoum OR RSF OR "South Sudan") (attack OR offensive OR "oil pipeline" OR shelling OR drone)',
    "drc": '(Congo OR DRC OR M23 OR Goma OR Katanga) (offensive OR clashes OR cobalt OR copper OR "mine" OR attack)',
    "venezuela": '(Venezuela OR Maduro OR Caribbean OR Guyana OR Essequibo) (strike OR "naval" OR troops OR blockade OR sanctions OR "military buildup")',
}
CHOKEPOINTS = {  # PortWatch portname fragment -> theatre
    "Hormuz": "iran", "Bab": "yemen", "Suez": "israel", "Bosporus": "ukraine",
    "Taiwan Strait": "taiwan", "Malacca": "scs", "Panama": "venezuela",
}
CHOKE_XY = {"Hormuz": (26.6, 56.3, "Strait of Hormuz"), "Bab": (12.6, 43.3, "Bab el-Mandeb"),
            "Suez": (30.0, 32.5, "Suez Canal"), "Bosporus": (41.1, 29.0, "Bosporus"),
            "Taiwan Strait": (24.5, 119.5, "Taiwan Strait"), "Malacca": (2.5, 101.5, "Strait of Malacca"), "Panama": (9.1, -79.7, "Panama Canal")}
# Tight boxes over each strait's shipping lanes (lat_min, lat_max, lon_min, lon_max), for Global Fishing Watch cargo and tanker
# vessel-hours: the replacement for PortWatch's chokepoint transits, whose public layer broke in November 2026.
CHOKE_BOX = {"Hormuz": (26.0, 27.0, 55.8, 57.0), "Bab": (12.3, 13.0, 43.1, 43.6), "Suez": (29.9, 31.3, 32.25, 32.6),
             "Bosporus": (40.95, 41.25, 28.95, 29.15), "Taiwan Strait": (24.0, 25.0, 119.3, 120.3),
             "Malacca": (2.0, 3.0, 100.8, 101.6), "Panama": (8.85, 9.4, -79.95, -79.5)}
CITIES = {   # theatre -> [(name, lat, lon)] reference points drawn on the map
    "ukraine": [("Kyiv", 50.45, 30.52), ("Kharkiv", 49.99, 36.23), ("Odesa", 46.48, 30.72), ("Moscow", 55.75, 37.62),
                ("Minsk", 53.9, 27.57), ("Sevastopol", 44.6, 33.5), ("Donetsk", 48.0, 37.8)],
    "europe_east": [("Warsaw", 52.23, 21.01), ("Vilnius", 54.69, 25.28), ("Riga", 56.95, 24.1), ("Tallinn", 59.44, 24.75),
                    ("Kaliningrad", 54.71, 20.51), ("Helsinki", 60.17, 24.94), ("Bucharest", 44.43, 26.1),
                    ("Suwalki gap", 54.1, 23.0)],
    "iran": [("Tehran", 35.69, 51.39), ("Isfahan", 32.65, 51.67), ("Bandar Abbas", 27.18, 56.27), ("Natanz", 33.72, 51.73),
             ("Baghdad", 33.31, 44.36), ("Dubai", 25.2, 55.27)],
    "iraq": [("Baghdad", 33.31, 44.36), ("Erbil", 36.19, 44.01), ("Basra", 30.51, 47.81), ("Ain al-Asad", 33.79, 42.44), ("Kirkuk", 35.47, 44.39)],
    "gulf": [("Riyadh", 24.71, 46.68), ("Abqaiq", 25.94, 49.68), ("Ras Tanura", 26.64, 50.16), ("Kuwait City", 29.38, 47.99), ("Manama", 26.23, 50.59),
             ("Al Udeid", 25.12, 51.32), ("Ras Laffan", 25.91, 51.55), ("Abu Dhabi", 24.45, 54.38), ("Fujairah", 25.13, 56.33), ("Muscat", 23.59, 58.41)],
    "lebanon": [("Beirut", 33.89, 35.5), ("Tyre", 33.27, 35.2), ("Nabatieh", 33.38, 35.48), ("Baalbek", 34.0, 36.21), ("Tripoli, Lebanon", 34.44, 35.85)],
    "syria": [("Damascus", 33.51, 36.29), ("Aleppo", 36.2, 37.16), ("Homs", 34.73, 36.71), ("Latakia", 35.52, 35.78), ("Deir ez-Zor", 35.34, 40.14),
              ("Al-Tanf", 33.5, 38.62), ("Idlib", 35.93, 36.63)],
    "yemen": [("Sanaa", 15.37, 44.19), ("Hodeidah", 14.8, 42.95), ("Aden", 12.78, 45.04), ("Riyadh", 24.71, 46.68),
              ("Djibouti", 11.59, 43.15), ("Jeddah", 21.5, 39.2)],
    "israel": [("Tel Aviv", 32.09, 34.78), ("Jerusalem", 31.77, 35.21), ("Haifa", 32.79, 34.99), ("Beirut", 33.89, 35.5),
               ("Gaza", 31.5, 34.47), ("Damascus", 33.51, 36.29), ("Cairo", 30.04, 31.24)],
    "taiwan": [("Taipei", 25.03, 121.56), ("Kaohsiung", 22.63, 120.3), ("Kinmen", 24.45, 118.38), ("Fuzhou", 26.07, 119.3), ("Xiamen", 24.48, 118.09), ("Okinawa", 26.2, 127.7)],
    "scs": [("Manila", 14.6, 120.98), ("Scarborough Shoal", 15.15, 117.76), ("Second Thomas Shoal", 9.73, 115.86), ("Spratly Is.", 9.5, 114.0), ("Hainan", 19.2, 109.7), ("Cam Ranh", 11.9, 109.2)],
    "korea": [("Seoul", 37.57, 126.98), ("Pyongyang", 39.02, 125.75), ("Busan", 35.18, 129.08), ("DMZ", 38.0, 127.0), ("Yongbyon", 39.8, 125.75)],
    "southasia": [("New Delhi", 28.61, 77.21), ("Islamabad", 33.68, 73.05), ("Srinagar", 34.08, 74.8), ("Mumbai", 19.08, 72.88), ("Karachi", 24.86, 67.0), ("Lahore", 31.55, 74.34)],
    "libya": [("Tripoli", 32.89, 13.19), ("Benghazi", 32.12, 20.09), ("Es Sider", 30.63, 18.35), ("Sharara field", 26.6, 12.3)],
    "sudan": [("Khartoum", 15.5, 32.56), ("Port Sudan", 19.62, 37.22), ("El Fasher", 13.63, 25.35), ("Juba", 4.85, 31.58)],
    "drc": [("Kinshasa", -4.32, 15.31), ("Goma", -1.68, 29.22), ("Lubumbashi", -11.66, 27.48), ("Kolwezi", -10.72, 25.47)],
    "venezuela": [("Caracas", 10.48, -66.9), ("Maracaibo", 10.63, -71.64), ("Georgetown", 6.8, -58.16), ("Bogota", 4.71, -74.07), ("Havana", 23.11, -82.37)],
}

SEAS = [("Black Sea", 43.5, 34.5), ("Baltic Sea", 57.5, 19.5), ("Mediterranean Sea", 35.0, 18.0), ("Red Sea", 20.5, 38.5), ("Arabian Sea", 16.0, 64.0),
        ("Persian Gulf", 27.0, 51.5), ("Gulf of Aden", 12.2, 48.0), ("North Sea", 56.0, 3.0), ("Caspian Sea", 41.5, 50.5), ("Norwegian Sea", 66.5, 3.0),
        ("Gulf of Oman", 24.5, 58.8), ("Adriatic Sea", 42.8, 15.8), ("Taiwan Strait", 24.0, 119.0), ("South China Sea", 14.0, 114.0),
        ("Sea of Japan", 40.0, 134.0), ("Yellow Sea", 36.0, 123.5), ("Caribbean Sea", 14.5, -72.0), ("Bay of Bengal", 14.0, 88.0)]
