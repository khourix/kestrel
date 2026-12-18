# Watched sites

December 2026. `warwatch/data/bases.json` lists the sites the satellite base watch reads (BASEWATCH_PLAN.md):
155 military sites, built from `warwatch/data/bases_seed.csv` by `warwatch/studies/basesites.py`. With the
scope now global, the list grows to strategic, military and other sites in every country that matters. This
file sets the rules for each site's country and for how the list grows.

## Each site's country

Every site carries:

- `iso3`: the country it stands in.
- `operator`: the countries that use it, as a list. It can differ from `iso3`: Al Udeid stands in Qatar and is
  used by the United States and Qatar. For forces that are not states, it is the country they fight in (the
  Houthis, Sudan's army and the RSF); `side` keeps the force's name.
- `category`: `military`, `energy`, `transport`, `nuclear` or `other`. All 155 sites today are `military`.
- `claimed` (only where it applies): other countries that claim the ground.

Rules for ground that is held or disputed:

- **Occupied ground** takes the internationally recognised country, with the holder as operator. Crimea's five
  sites (Belbek, Saky, Sevastopol, Kurhanne and Cape Zyuk) are `UKR`, operated by `RUS`.
- **Features at sea** that no country's land covers take the state that holds them, with the other claimants
  in `claimed`. Woody Island is `CHN`, claimed by Vietnam and Taiwan. Fiery Cross, Subi and Mischief reefs are
  `CHN`, claimed by the Philippines, Vietnam and Taiwan.
- **Territories** keep their own code: Guam `GUM`, Diego Garcia `IOT`, Puerto Rico `PRI`. Berbera, in
  Somaliland, is `SOM`. RAF Akrotiri is `CYP`.

The country came from the map (Natural Earth, `assets/countries-50m.json`), checked by hand. The map gives
nothing for the reefs, Olenya (on Russia's Kola coast) or Berbera, and it draws Crimea inside Russia. Those 11
sites were set by hand under the rules above.

## Sites and theatres

A site's `theatres` tags stay hand-set. For 150 of the 155 sites, the site's country or one of its operators
is a member of every theatre it is tagged with (THEATRES.md). The other five are staging bases outside a
theatre's countries, watched for build-ups (nine tags in all):

- Akrotiri, for Yemen, Israel, Lebanon and Syria.
- Souda Bay, for Israel and Lebanon.
- Andersen, on Guam, for Taiwan.
- Rzeszów and Mihail Kogălniceanu, for Ukraine.

These keep their tags. A new site in a theatre country joins that theatre through the country's membership.

## How the list grows

Imagery limits the list. Fire, NO2, news, NOTAM and jamming checks cost nothing per site, because they read
whole-world files. So sites come in three tiers:

| Tier | What it gets | Size | Who is in it |
|---|---|---|---|
| 1. Every pass | Radar each pass, optical change, chips and a base-watch score | Up to about 300 | Main air, naval and missile bases of each theatre's core members and parties |
| 2. Weekly | One radar pass and the clearest optical scene a week, and chips | Up to about 1,000 | Spillover members' main bases. Strategic sites in theatre countries: refineries, large power plants, LNG and oil terminals, main ports, nuclear plants, large dams, key bridges and border crossings |
| 3. Listed | No imagery: fire at the site, NO2 change, news, NOTAMs and jamming nearby | Thousands | The same kinds of site in every other country |

A site moves up a tier when its country reaches Elevated, or when a tier-3 signal fires there. It moves back
after 60 calm days. Tier 1 grows in steps of about 50 sites. Each step's run time and CDSE processing units (of
10,000 free a month) are measured before the next step. New sites carry no weight until they have 8 radar
passes, and until the base rule passes its retest on the larger list.

Where new sites come from:

- **Military:** Wikidata (CC0) for the world, OpenStreetMap (ODbL) in the fire boxes, plus hand additions with a
  named public source.
- **Energy:** Global Energy Monitor's trackers and WRI's Global Power Plant Database (both CC BY 4.0).
- **Ports:** NGA's World Port Index (public domain).
- **Nuclear plants, dams and bridges:** Wikidata (CC0) and OpenStreetMap.

Each new site gets a `tier`, a source id and the date it was added.

## The candidate list

`warwatch/data/site_candidates.csv` holds the candidates, built by `warwatch/sitecandidates.py` on the monthly
`sites` job (the day after `fireref`, which refreshes the fire site list). Every candidate is in tier 3. Nothing
reads the list yet: the tier-3 checks come next, and tiers 1 and 2 grow from it in phase 5 under the rules above.

| Source | What it gives | Licence |
|---|---|---|
| Wikidata | Air bases, naval bases, missile bases and other military bases; nuclear power plants; dams 100 m high or more. All three leave out what Wikidata shows as closed (below) | CC0 |
| WRI Global Power Plant Database | Power plants of 1,000 MW or more, and every nuclear plant | CC BY 4.0 |
| NGA World Port Index | Large and medium harbours | Public domain |
| The fire site list (`fire_sites.csv`) | Named refineries, oil and gas works and ports from OpenStreetMap and Global Energy Monitor, in the seven fire boxes only | ODbL, CC BY 4.0 |

Military sites come from Wikidata, not OpenStreetMap as first planned. A whole-world OpenStreetMap read means every
Geofabrik extract, and the fire site list's seven boxes alone ran past the runner's 300-minute limit in three months
out of three. Wikidata lists the bases that have an article somewhere, which is close to the list a watcher wants.
OpenStreetMap's military sites stay in the fire site list for those boxes.

Columns: `id` (the source's own id: `wd:Q…`, `wri:…`, `wpi:…`, `osm:…`), `name`, `lat`, `lon`, `iso3`, `operator`,
`category`, `kind` (`air`, `naval`, `missile`, `base`, `nuclear`, `dam`, `power`, `oilgas`, `port`), `tier`, `src`
and `added` (the day the site first came into the list, kept from one build to the next).

How a site's fields are set:

- **Country:** from the map, as for the signals. A point the map puts at sea takes the nearest country within 25 km
  (a harbour, or a coast the map draws coarsely). Crimea follows the rule above: `UKR`, operated by `RUS`. Where the
  map gives nothing, the source's own country (Wikidata's, WRI's); otherwise the field is empty, as it is for
  some fields far offshore.
- **Operator:** the site's country, or for a Wikidata base the countries of the operators Wikidata names.
- **Closed sites:** Wikidata marks a closed site in several ways, and many closed bases carry none of them. An item
  is left out when it has a date it was dissolved, closed or retired; a state of use that says closed, disused,
  decommissioned, destroyed, planned or the like; or an English description that starts with such a word ("former
  United States Air Force base in Maine" is Loring). A base also needs a class statement with no end date: Clark Air
  Base was a US air base until 1991. On 18 December this left out about 500 bases and 80 nuclear plants.
- **Name:** English, else Wikidata's all-languages label, else the first of 16 other languages that has one.
- **One site, one row:** two candidates of one category within 1.5 km are one site, kept from the source listed
  first in the table. A military candidate within 3 km of a site in `bases.json` is that site, which is tier 1
  already.
- **A source that fails** (or answers nothing) keeps its rows from the last list, so a dead service costs a month's
  refresh, not the list.

Wikidata is asked through QLever's Wikidata endpoint, which answers GitHub's runners, with Wikidata's own query
service as the fallback when QLever fails or answers no rows. Its three questions (bases, nuclear plants, dams) are
sources of their own, so one that fails keeps only its own rows.
