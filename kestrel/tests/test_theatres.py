"""Theatres as groups of countries and lanes, and the where / acting / areas of every event (theatres.py,
data/theatres.json, data/event_scope.csv, docs/THEATRES.md). Run with test_kestrel.py."""
import csv
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
import theatres as T  # noqa: E402

# Labels the codebook filed (theatre plus site_theatre) that the member rule does not give. Each is a use of force in Syria
# by a country that is not a member of the theatre it was filed under. docs/THEATRES.md explains why they stay dropped.
DROPPED = {
    ("2018-01-20", "israel"), ("2018-04-14", "israel"), ("2019-10-09", "israel"), ("2020-02-27", "israel"),
    ("2021-02-25", "iran"), ("2024-11-27", "israel"), ("2026-10-26", "israel"),
}


def ev(where, acting="", areas="", type_="strike"):
    split = lambda v: [x for x in v.split(";") if x]
    return {"where": split(where), "acting": split(acting), "areas": split(areas), "type": type_}


class TheatreMembers(unittest.TestCase):
    def setUp(self):
        self.d = T.load()

    def test_the_theatre_file_names_only_known_countries_and_lanes_and_no_country_twice(self):
        self.assertEqual(T.problems(self.d), [])

    def test_the_theatre_file_holds_the_same_theatres_as_config(self):
        """config's theatres are the watched ones; a provisional theatre lives only in the file until phase 5c switches the site to it."""
        self.assertEqual(sorted(T.watched(self.d)), sorted(t for t in C.THEATRES if t != "global"))
        self.assertFalse([t for t in self.d["theatres"] if t not in T.watched(self.d) and self.d["theatres"][t].get("status") != "provisional"])

    def test_every_country_the_live_feeds_read_for_a_theatre_is_a_member_of_it(self):
        to3 = {r["iso2"]: iso3 for iso3, r in T.countries().items()}
        for table in (C.ADVISE, C.EVENTS_IN):
            for t, cs in table.items():
                held = set(T.members(t, d=self.d))
                self.assertEqual([c for c in cs if to3[c] not in held], [], t)

    def test_a_theatre_named_after_its_country_shares_that_countrys_page(self):
        """Makeover step 4: one place, one page. Taiwan Strait, Horn of Africa and the groups keep pages of their own."""
        self.assertEqual(T.pairs(T.load(raw=True)), {
            "ukraine": "UKR", "iran": "IRN", "iraq": "IRQ", "lebanon": "LBN", "syria": "SYR", "yemen": "YEM", "israel": "ISR", "libya": "LBY",
            "sudan": "SDN", "drc": "COD", "car": "CAF", "mozambique": "MOZ", "myanmar": "MMR"})

    def test_lanes_with_a_chokepoint_box_carry_the_same_box(self):
        for lid, lane in self.d["lanes"].items():
            if "portwatch" in lane:
                self.assertIn(lane["portwatch"], C.CHOKE_BOX, lid)
                self.assertEqual(list(C.CHOKE_BOX[lane["portwatch"]]), lane["box"], lid)

    def test_a_typo_or_a_double_role_is_reported(self):
        bad = {"lanes": {"x": {"name": "X", "shores": ["ZZZ"]}},
               "theatres": {"a": {"core": [], "party": ["IRN"], "spillover": ["IRN"], "lanes": ["nope"]}}}
        got = T.problems(bad)
        self.assertIn("lane x: unknown country ZZZ", got)
        self.assertIn("a: no core member", got)
        self.assertIn("a: IRN is both party and spillover", got)
        self.assertIn("a: unknown lane nope", got)

    def test_theatres_of_gives_each_role(self):
        got = T.theatres_of("IRN", self.d)
        self.assertEqual(got["iran"], "core")
        self.assertEqual(got["gulf"], "party")
        self.assertEqual(T.theatres_of("ZZZ", self.d), {})


class EventScope(unittest.TestCase):
    def setUp(self):
        self.d, self.rows = T.load(), T.scope()

    def test_every_event_has_a_scope_row_with_known_codes(self):
        known = T.countries()
        with open(os.path.join(T.DATA, "events.csv"), newline="", encoding="utf-8") as f:
            self.assertEqual(len(self.rows), sum(1 for _ in csv.DictReader(f)))
        for r in self.rows:
            self.assertTrue(r["where"], r["description"])
            self.assertEqual([c for c in r["where"] + r["acting"] if c not in known], [], r["description"])
            self.assertEqual([a for a in r["areas"] if a not in self.d["lanes"]], [], r["description"])
            self.assertIn(r["kind"], T.KINDS)

    def test_where_matches_the_country_file_the_sar_study_reads(self):
        to2 = {iso3: r["iso2"] for iso3, r in T.countries().items()}
        with open(os.path.join(T.DATA, "event_countries.csv"), newline="", encoding="utf-8") as f:
            old = list(csv.DictReader(f))
        self.assertEqual([[to2[c] for c in r["where"]] for r in self.rows], [r["where"].split(";") for r in old])

    def test_a_scope_file_out_of_step_with_events_is_an_error(self):
        tmp = tempfile.mkdtemp()
        try:
            src = os.path.join(T.DATA, "event_scope.csv")
            with open(src, encoding="utf-8") as f:
                lines = f.readlines()
            short = os.path.join(tmp, "short.csv")
            with open(short, "w", encoding="utf-8") as f:
                f.writelines(lines[:-1])
            with self.assertRaises(ValueError):
                T.scope(short)
            swapped = os.path.join(tmp, "swapped.csv")
            with open(swapped, "w", encoding="utf-8") as f:
                f.writelines(lines[:1] + [lines[2], lines[1]] + lines[3:])
            with self.assertRaises(ValueError):
                T.scope(swapped)
        finally:
            shutil.rmtree(tmp)

    def test_the_member_rule_keeps_every_filed_label_but_the_listed_ones(self):
        with open(os.path.join(T.DATA, "events.csv"), newline="", encoding="utf-8") as f:
            filed = list(csv.DictReader(f))
        lost = set()
        for a, e in zip(filed, self.rows):
            new = set(T.labelled(e, self.d))
            lost |= {(a["date"], t) for t in ({a["theatre"]} | set(C.sites(a["site_theatre"]))) - new}
        self.assertEqual(lost, DROPPED)

    def test_kinds(self):
        self.assertEqual(T.kind(["UKR", "POL", "MDA"], ["RUS"], []), "wave")
        self.assertEqual(T.kind(["YEM"], ["USA"], ["red_sea"]), "sea_air")
        self.assertEqual(T.kind(["SYR"], ["ISR"], []), "cross_border")
        self.assertEqual(T.kind(["SDN"], ["SDN"], []), "inside")

    def test_touches(self):
        d = self.d
        self.assertTrue(T.touches(ev("YEM", "USA"), "yemen", d))                       # force in a core member
        self.assertTrue(T.touches(ev("QAT", "ISR"), "israel", d))                      # force by a core member, anywhere
        self.assertFalse(T.touches(ev("YEM", "USA"), "venezuela", d))                  # a party's force elsewhere
        self.assertTrue(T.touches(ev("IRQ", "IRN"), "iran", d))                        # a member's force in a spillover member
        self.assertFalse(T.touches(ev("SYR", "TUR"), "israel", d))                     # an outsider's force in a spillover member
        self.assertTrue(T.touches(ev("OMN", "", "hormuz"), "gulf", d))                 # a lane
        self.assertTrue(T.touches(ev("BLR;RUS", "RUS;BLR", type_="exercise"), "ukraine", d))  # a party's exercise at home
        self.assertFalse(T.touches(ev("TWN", "CHN", "taiwan_strait", "exercise"), "scs", d))  # not on the theatre's ground
        self.assertFalse(T.touches(ev("CHN", "CHN"), "taiwan", d))                     # a party at home, not an exercise

    def test_country_dates_split_hit_from_acting(self):
        rows = [dict(ev("YEM", "USA"), date="2024-01-12"), dict(ev("ISR", "YEM"), date="2024-07-19")]
        self.assertEqual(T.country_dates("YEM", "hit", rows), ["2024-01-12"])
        self.assertEqual(T.country_dates("YEM", "acting", rows), ["2024-07-19"])
        self.assertEqual(T.theatre_dates("yemen", rows, self.d), ["2024-01-12", "2024-07-19"])
