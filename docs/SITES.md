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

- **Military:** OpenStreetMap (ODbL), plus hand additions with a named public source.
- **Energy:** Global Energy Monitor's trackers and WRI's Global Power Plant Database (both CC BY 4.0).
- **Ports:** NGA's World Port Index (public domain).
- **Nuclear plants, dams and bridges:** Wikidata (CC0) and OpenStreetMap.

Each new site gets a `tier`, a source id and the date it was added. Tiers and these fields come with the
candidate builder in phase 4 of PER_COUNTRY.md.
