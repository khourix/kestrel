"""What changed (feedgroups.py): an item's id is the same on every run, and the items that tell of one event carry one group."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import feedgroups as G  # noqa: E402
import tells  # noqa: E402

NAME = {x["id"]: x["name"] for x in tells.TELLS}


def attack(day, lane, n, theatre="iran"):
    return {"date": day, "kind": "attack", "theatre": theatre, "where": lane, "title": "Ship attacked", "detail": f"incident {n}",
            "to": {"view": "lane", "id": lane}, "tier": "key"}


def radar(day, site, theatre, tier="key"):
    return {"date": day, "kind": "base", "theatre": theatre, "title": f"{site}: far fewer bright objects than usual", "detail": "Satellite radar",
            "to": {"view": "base", "id": site}, "tier": tier}


def wire(day, theatre, tell, place=None):
    return {"date": day, "kind": "tell", "theatre": theatre, "title": NAME[tell], "detail": "Tripwire", "to": {"view": "theatre", "id": theatre},
            **({"_place": place} if place else {})}


def place(day, view, pid, title="1 tripwire fired, 0 before"):
    return {"date": day, "kind": "place", "theatre": "", "title": title, "detail": f"{pid} · Tripwires", "to": {"view": view, "id": pid}}


def quake(source, title, n, to="tur"):
    return {"date": "2026-12-19", "kind": "alert", "theatre": "", "title": title, "detail": source, "to": {"view": "country", "id": to},
            "hazard": "earthquake", "_id": f"{source.split()[0].lower()}-{n}"}


def groups(items):
    """{group: how many items carry it}, after stamp()."""
    out = {}
    for f in G.stamp(copy.deepcopy(items)):
        if "group" in f:
            out[f["group"]] = out.get(f["group"], 0) + 1
    return out


class Groups(unittest.TestCase):
    def test_a_ship_attacked_its_lane_and_its_theatre_are_one_event(self):
        items = [attack("2026-12-22", "hormuz", 264), place("2026-12-22", "lane", "hormuz"), wire("2026-12-22", "iran", "sea", ("lane", "hormuz"))]
        self.assertEqual(groups(items), {"attack-2026-12-22-hormuz": 3})

    def test_a_countrys_tripwire_belongs_to_the_theatres_it_set_off(self):
        self.assertEqual(groups([wire("2026-12-22", "iran", "wave", ("country", "irn")), place("2026-12-22", "country", "irn"), place("2026-12-22", "country", "qat")]),
                         {"tell-2026-12-22-iran-wave": 2})

    def test_an_emptied_base_and_the_tripwires_it_set_off_are_one_event(self):
        items = [radar("2026-12-21", "nevatim", "israel"), wire("2026-12-22", "israel", "bases", ("base", "nevatim")), place("2026-12-22", "base", "nevatim"),
                 radar("2026-12-21", "tel_nof", "israel")]
        self.assertEqual(groups(items), {"base-2026-12-21-nevatim": 3})      # the other base keeps its own row

    def test_a_tripwire_days_from_the_pass_is_not_its_event(self):
        self.assertEqual(groups([radar("2026-12-18", "nevatim", "israel"), wire("2026-12-22", "israel", "bases", ("base", "nevatim"))]), {})

    def test_two_places_on_one_day_stay_two_events(self):
        self.assertEqual(groups([attack("2026-12-22", "hormuz", 264), attack("2026-12-22", "red_sea", 263, "yemen"), wire("2026-12-22", "yemen", "sea", ("lane", "red_sea"))]),
                         {"attack-2026-12-22-red_sea": 2})

    def test_one_earthquake_from_two_agencies(self):
        got = groups([quake("USGS, PAGER yellow", "M 5.8 - 34 km ESE of Erciş, Turkey", "us1"), quake("GDACS Orange alert", "Earthquake in Turkey", "2"),
                      quake("USGS", "M 4.6 - 40 km ESE of Erciş, Turkey", "us3")])
        self.assertEqual(got, {"alert-2026-12-19-gdacs-2": 2})      # the aftershock is its own

    def test_a_tripwire_that_was_switched_off_joins_nothing(self):
        self.assertEqual(groups([attack("2026-12-22", "hormuz", 264), place("2026-12-22", "lane", "hormuz", "0 tripwires fired, 1 before")]), {})


class Ids(unittest.TestCase):
    ITEMS = [attack("2026-12-22", "hormuz", 264), radar("2026-12-22", "nevatim", "israel"), wire("2026-12-22", "iran", "sea", ("lane", "hormuz")),
             quake("USGS", "M 4.8 - 2 km WNW of Agrón, Spain", "us7", "esp"),
             {"date": "2026-12-22", "kind": "official", "theatre": "iran", "title": "US travel advisories raised", "detail": "", "to": {"view": "theatre", "id": "iran"}}]

    def test_the_same_items_have_the_same_ids_on_the_next_run(self):
        one, two = (G.stamp(copy.deepcopy(x)) for x in (self.ITEMS, list(reversed(self.ITEMS))))
        self.assertEqual({f["title"]: (f["id"], f.get("group")) for f in one}, {f["title"]: (f["id"], f.get("group")) for f in two})
        self.assertEqual(len({f["id"] for f in one}), len(one))

    def test_a_second_ship_the_same_day_changes_the_words_and_not_the_id(self):
        more = dict(self.ITEMS[0], title="2 ships attacked", detail="incidents 264, 265")
        self.assertEqual(G.ident(more), G.ident(self.ITEMS[0]))
        self.assertEqual(G.ident(self.ITEMS[0]), "attack-2026-12-22-hormuz")

    def test_two_items_about_one_thing_are_told_apart(self):
        got = [f["id"] for f in G.stamp([dict(self.ITEMS[-1]), dict(self.ITEMS[-1], detail="another")])]
        self.assertEqual(got, ["official-2026-12-22-iran-us", "official-2026-12-22-iran-us-2"])

    def test_no_private_key_reaches_the_file(self):
        self.assertFalse([k for f in G.stamp(copy.deepcopy(self.ITEMS)) for k in f if k.startswith("_")])


if __name__ == "__main__":
    unittest.main()
