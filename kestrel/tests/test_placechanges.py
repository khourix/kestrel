"""KESTREL_SPEC.md 5.9 and 6.7: the daily place snapshot and What changed."""
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import placechanges as P  # noqa: E402

PLACES = [{"k": "t", "id": "iraq", "n": "Iraq", "lv": "Watch", "now": "strikes", "tw": 2},
          {"k": "t", "id": "sahel", "n": "Sahel", "p": 1},
          {"k": "c", "id": "irq", "n": "Iraq", "in": ["iraq"], "now": "tension", "tw": 1},
          {"k": "c", "id": "jor", "n": "Jordan", "in": ["iraq"]},
          {"k": "l", "id": "red_sea", "n": "Red Sea"},
          {"k": "s", "id": "ain_asad", "n": "Ain al-Asad", "in": ["iraq"], "tw": 0}]
INDEX = [{"id": "irq", "advice": 4}, {"id": "jor", "advice": None}]


def day(snap, d, **moved):
    """A day's rows: today's, with some values moved ({(kind, id): {col: value}})."""
    rows = {(r["kind"], r["id"]): dict(r, day=d) for r in P.rows_of(PLACES, INDEX)}
    for k, v in moved.items():
        kind, pid = k.split(":")
        rows[(kind, pid)].update(v)
    snap[d] = rows


class _BeforeTheSwitch(unittest.TestCase):
    """These cases date their moves around 18 to 20 December 2026; the Now switches (config.COUNTRY_NOW_SINCE and
    THEATRE_NOW_SINCE) and the early warning's (THEATRE_WARNING_SINCE) would quiet them, so they run as if none had happened. Each
    switch has its own test."""

    def setUp(self):
        from unittest import mock
        for name in ("COUNTRY_NOW_SINCE", "THEATRE_NOW_SINCE", "THEATRE_WARNING_SINCE"):
            p = mock.patch.object(P.C, name, None, create=True)
            p.start()
            self.addCleanup(p.stop)


class Snapshot(unittest.TestCase):
    def test_rows_leave_out_provisional_theatres_and_read_advice_for_countries_only(self):
        rows = {(r["kind"], r["id"]): r for r in P.rows_of(PLACES, INDEX)}
        self.assertNotIn(("theatre", "sahel"), rows)
        self.assertEqual(rows[("country", "irq")]["advice"], "4")
        self.assertEqual(rows[("country", "jor")]["advice"], "")
        self.assertEqual(rows[("site", "ain_asad")]["tw"], "0")
        self.assertEqual(rows[("lane", "red_sea")]["tw"], "")
        # Now: a word, read with none (null in places.json), and not read (left out of places.json)
        self.assertEqual(rows[("country", "irq")]["now"], "tension")
        self.assertEqual(rows[("country", "jor")]["now"], "")
        self.assertEqual(P.rows_of([{"k": "c", "id": "x", "n": "X", "now": None}])[0]["now"], "none")

    def test_appends_once_a_day_and_reads_the_last_seven_days_across_new_year(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(P.snapshot(PLACES, INDEX, "2026-12-30", root), 5)
            self.assertEqual(P.snapshot(PLACES, INDEX, "2026-12-30", root), 0)   # the day is there: the next run adds nothing
            self.assertEqual(P.snapshot(PLACES, INDEX, "2027-01-02", root), 5)
            with open(os.path.join(root, "2026.csv")) as f:
                lines = f.read().splitlines()
            self.assertEqual(lines[0], ",".join(P.COLS))
            self.assertEqual(len(lines), 6)
            got = P.load("2027-01-03", root=root)
            self.assertEqual(sorted(got), ["2026-12-30", "2027-01-02"])
            self.assertEqual(got["2026-12-30"][("country", "irq")]["now"], "tension")
            self.assertEqual(P.load("2027-01-30", root=root), {})


class Changes(_BeforeTheSwitch):
    def test_one_change_per_place_and_kind_the_last_move_newest_first(self):
        snap = {}
        day(snap, "2026-12-14", **{"country:irq": {"now": "none", "advice": "3"}})
        day(snap, "2026-12-16", **{"country:irq": {"now": "war"}, "site:ain_asad": {"tw": "1"}})
        day(snap, "2026-12-18")
        chs = P.changes(snap, PLACES, INDEX, "2026-12-20")
        got = {(c["place"]["id"], c["what"]): c for c in chs}
        # Now went "" -> war (16th) -> tension (18th): the last move is written, once
        self.assertEqual(got[("irq", "now")]["day"], "2026-12-18")
        self.assertEqual(got[("irq", "now")]["text"], "Iraq moved from War to Tension.")
        self.assertEqual(got[("irq", "advice")]["text"], "Iraq's travel advice moved from level 3 to level 4.")
        self.assertEqual(got[("ain_asad", "tripwire")]["text"], "Ain al-Asad: 0 tripwires on, down from 1.")
        self.assertEqual([c["day"] for c in chs], sorted((c["day"] for c in chs), reverse=True))
        self.assertEqual(len(chs), 3)

    def test_a_level_is_a_change_only_while_shown_and_a_missing_day_is_skipped(self):
        snap = {}
        day(snap, "2026-12-17", **{"country:jor": {"level": ""}, "theatre:iraq": {"level": "Normal"}})
        day(snap, "2026-12-19", **{"country:irq": {"tw": ""}})
        snap["2026-12-19"].pop(("theatre", "iraq"))   # no row that day: not read as a change
        places = [dict(r, lv="Watch") if r["id"] == "jor" else r for r in PLACES]
        chs = P.changes(snap, places, INDEX, "2026-12-20")
        got = {(c["place"]["id"], c["what"]): c for c in chs}
        self.assertNotIn(("jor", "level"), got)         # shown only from today: the gate passing is not a change
        self.assertNotIn(("irq", "tripwire"), got)      # not read on the 19th
        self.assertEqual(got[("iraq", "level")]["text"], "Iraq's early warning moved from Steady to Watch.")
        self.assertEqual(got[("iraq", "level")]["day"], "2026-12-20")

    def test_an_unread_value_is_skipped_so_a_move_across_it_still_counts(self):
        snap = {}
        day(snap, "2026-12-14", **{"country:irq": {"advice": "3"}})
        day(snap, "2026-12-16", **{"country:irq": {"advice": "", "now": ""}})   # the feeds were down at midnight
        day(snap, "2026-12-18")
        got = {(c["place"]["id"], c["what"]): c for c in P.changes(snap, PLACES, INDEX, "2026-12-20")}
        self.assertEqual((got[("irq", "advice")]["day"], got[("irq", "advice")]["from"]), ("2026-12-18", "3"))
        self.assertNotIn(("irq", "now"), got)   # Now not read one day neither ends nor starts again

    def test_country_now_moves_up_to_the_rules_switch_day_are_left_out(self):
        from unittest import mock
        snap = {}
        day(snap, "2026-12-17", **{"country:irq": {"now": "none"}, "theatre:iraq": {"now": "none"}})
        day(snap, "2026-12-18")   # the day the rule came on: Iraq's word appears with it
        with mock.patch.object(P.C, "COUNTRY_NOW_SINCE", "2026-12-18", create=True):
            got = {(c["place"]["id"], c["what"]) for c in P.changes(snap, PLACES, INDEX, "2026-12-20")}
        self.assertNotIn(("irq", "now"), got)
        self.assertIn(("iraq", "now"), got)   # a theatre's Now has a switch day of its own
        day(snap, "2026-12-19", **{"country:irq": {"now": "war"}})   # the day after the switch: a merge near midnight
        day(snap, "2026-12-20")   # back to tension, as today
        with mock.patch.object(P.C, "COUNTRY_NOW_SINCE", "2026-12-18", create=True):
            got = [c for c in P.changes(snap, PLACES, INDEX, "2026-12-21") if c["place"]["id"] == "irq" and c["what"] == "now"]
        self.assertEqual([c["day"] for c in got], ["2026-12-20"])   # two days on, a move counts again

    def test_theatre_now_moves_with_the_switch_to_its_members_are_left_out(self):
        """22 December 2026: World said South Asia "is now at war" the day its Now began to come from its members' Now."""
        from unittest import mock
        snap = {}
        day(snap, "2026-12-17", **{"theatre:iraq": {"now": "none"}})
        day(snap, "2026-12-18")
        got = lambda today: [c["day"] for c in P.changes(snap, PLACES, INDEX, today) if c["place"]["id"] == "iraq" and c["what"] == "now"]
        with mock.patch.object(P.C, "THEATRE_NOW_SINCE", "2026-12-18"):
            self.assertEqual(got("2026-12-20"), [])
            day(snap, "2026-12-20", **{"theatre:iraq": {"now": "none"}})
            self.assertEqual(got("2026-12-21"), ["2026-12-21"])   # two days on, a move counts again

    def test_one_place_with_two_rows_says_its_now_once(self):
        """Iraq the theatre and Iraq the country share a page and one Now (theatres.pairs): the move is the theatre's row, and the
        country taking its theatre's word is no news. Its level and advice stay its own."""
        places = [dict(r, co="irq") if r["id"] == "iraq" else r for r in PLACES]
        snap = {}
        day(snap, "2026-12-18", **{"country:irq": {"now": "none", "advice": "3"}, "theatre:iraq": {"now": "tension"}})
        got = {(c["place"]["id"], c["what"]) for c in P.changes(snap, places, INDEX, "2026-12-20")}
        self.assertIn(("iraq", "now"), got)
        self.assertNotIn(("irq", "now"), got)
        self.assertIn(("irq", "advice"), got)
        provisional = [dict(r, p=1) if r["id"] == "iraq" else r for r in places]   # its own rows are not kept: the country's stand
        self.assertIn(("irq", "now"), {(c["place"]["id"], c["what"]) for c in P.changes(snap, provisional, INDEX, "2026-12-20")})

    def test_a_change_keeps_the_day_it_was_first_seen_on_build_after_build(self):
        """Review of K8c: the first build of a day writes the day that closed, then reads; a change seen at 16:00 on the 18th is
        dated the 18th by every build for 7 days, then leaves the window."""
        import contract
        before = [dict(r, now="none") if r["id"] == "irq" else r for r in PLACES]
        with tempfile.TemporaryDirectory() as root:
            def build(when, places):
                data = {"generated": when, "country_index": INDEX, "place_history": root}
                return [(c["day"], c["text"]) for c in contract.changes(data, {"places": places}) if c["place"]["id"] == "irq"]
            build("2026-12-17T00:30:00Z", before)
            self.assertEqual(build("2026-12-18T00:30:00Z", before), [])
            seen = [("2026-12-18", "Iraq is now under tension.")]
            self.assertEqual(build("2026-12-18T16:00:00Z", PLACES), seen)
            for when in ("2026-12-19T00:30:00Z", "2026-12-19T12:00:00Z", "2026-12-20T12:00:00Z", "2026-12-24T23:00:00Z"):
                self.assertEqual(build(when, PLACES), seen, when)
            self.assertEqual(build("2026-12-25T00:30:00Z", PLACES), [])
            data = {"generated": "2026-12-25T01:00:00Z", "country_index": INDEX, "place_history": root}
            contract.changes(data, {"places": PLACES})
            self.assertEqual(data["place_kept"], {})   # 7 days kept: no "since" any more

    def test_feed_items_skip_a_theatres_level_and_tripwires_and_link_each_place(self):
        snap = {}
        day(snap, "2026-12-18", **{"theatre:iraq": {"level": "Normal", "now": "tension", "tw": "1"}, "country:irq": {"now": "none"}})
        items = P.feed_items(P.changes(snap, PLACES, INDEX, "2026-12-20"), PLACES)
        self.assertEqual({(i["where"], i["title"]) for i in items},
                         {("Iraq", "Moved from Tension to Strikes"), ("Iraq", "Is now under tension")})
        country = next(i for i in items if i["to"]["view"] == "country")
        self.assertEqual((country["theatre"], country["tier"], country["kind"]), ("iraq", "key", "place"))

    def test_demo_shows_each_kind_once_and_watch_lists_shown_countries(self):
        chs = P.changes(P.demo(PLACES, INDEX, "2026-12-20"), PLACES, INDEX, "2026-12-20")
        self.assertEqual({c["what"] for c in chs}, {"now", "tripwire", "advice"})
        self.assertTrue(all(c["day"] == "2026-12-20" for c in chs))
        self.assertEqual(P.watch(PLACES), [])
        self.assertEqual(P.watch([dict(PLACES[2], lv="Elevated"), dict(PLACES[3], lv="Normal")]),
                         [{"kind": "country", "id": "irq", "name": "Iraq", "level": "Elevated", "in": ["iraq"], "inNames": {}}])
        self.assertEqual(P.watch(PLACES[:1] + [dict(PLACES[2], lv="Watch")])[0]["inNames"], {"iraq": "Iraq"})
        # highest level first, then by name, so the board's cap keeps the highest
        ranked = P.watch([dict(PLACES[2], lv="Watch"), dict(PLACES[3], lv="Critical")])
        self.assertEqual([c["level"] for c in ranked], ["Critical", "Watch"])
        self.assertNotIn("_short", P.public(chs)[0])


class Contract(_BeforeTheSwitch):
    def test_the_brief_feed_and_each_place_file_carry_the_changes(self):
        import json
        import contract
        snap = {}
        day(snap, "2026-12-18", **{"country:irq": {"now": "none"}})
        data = {"generated": "2026-12-20T06:00:00Z", "country_index": INDEX, "place_snaps": snap}
        chs = contract.changes(data, {"places": PLACES})
        self.assertEqual([c["text"] for c in chs], ["Iraq is now under tension."])
        self.assertEqual(data["place_feed"][0]["where"], "Iraq")
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "country"))
            for iso in ("irq", "jor"):
                with open(os.path.join(root, "country", f"{iso}.json"), "w") as f:
                    json.dump({"id": iso}, f)
            self.assertEqual(contract.place_file_changes(root, data), 2)
            with open(os.path.join(root, "country", "irq.json")) as f:
                self.assertEqual(json.load(f)["changes"][0]["what"], "now")
            with open(os.path.join(root, "country", "jor.json")) as f:
                self.assertEqual(json.load(f)["changes"], [])   # read, and nothing changed: the page says so
            self.assertEqual(contract.place_file_changes(root, dict(data, place_snapped=False)), 0)

    def test_a_place_with_fewer_than_7_days_kept_says_since_when(self):
        import json
        import contract
        snap = {}
        day(snap, "2026-12-19")
        data = {"generated": "2026-12-20T06:00:00Z", "country_index": INDEX, "place_snaps": snap}
        contract.changes(data, {"places": PLACES})
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "country"))
            with open(os.path.join(root, "country", "irq.json"), "w") as f:
                json.dump({"id": "irq"}, f)
            contract.place_file_changes(root, data)
            with open(os.path.join(root, "country", "irq.json")) as f:
                self.assertEqual(json.load(f)["changesFrom"], "2026-12-20")   # the row of the 19th closes it: watched from the 20th
            data["place_kept"] = {("country", "irq"): "2026-12-20"}   # no row yet (new to places.json): never "since" tomorrow
            contract.place_file_changes(root, data)
            with open(os.path.join(root, "country", "irq.json")) as f:
                self.assertEqual(json.load(f)["changesFrom"], "2026-12-20")


class RecordPlaces(unittest.TestCase):
    """8.10: the Record's Countries section and its tripwires by place kind."""

    def test_country_record_counts_the_forward_record_and_reads_check_1(self):
        import json
        import contract
        with tempfile.TemporaryDirectory() as d:
            fw, doc, w = (os.path.join(d, x) for x in ("r.csv", "c.md", "w.json"))
            with open(fw, "w") as f:
                f.write("day,iso3,reading,level,zc,live,active,prev_hash,hash\n2026-12-19,IRQ,3,Normal,0,2,0,a,b\n"
                        "2026-12-20,IRQ,4,Watch,0,2,0,b,c\n2026-12-20,JOR,1,Normal,0,2,0,c,d\n")
            with open(doc, "w") as f:
                f.write("# Checks\n\nWritten on 2026-12-20, on data.\n\n## Check 1: the gate\n\nCalm country-days with a reading: "
                        "**24,346** (more).\n\n| Test | Result | Rule | Pass |\n|---|---|---|---|\n| Share at Watch or above | 5.9% | "
                        "5% to 15% | yes |\n| Share at Critical | 4.0% | 3% or less | no |\n\n**Check 1 passes.**\n\n## Check 2\n\n"
                        "| Test | Result | Rule | Pass |\n|---|---|---|---|\n| AUC | 0.7 | none | yes |\n")
            with open(w, "w") as f:
                json.dump({"reading_active": 0}, f)
            r = contract.country_record(fw, doc, w)
            self.assertEqual((r["rows"], r["days"], r["countries"], r["first"], r["shown"]), (3, 2, 2, "2026-12-19", False))
            self.assertNotIn("level", json.dumps(r).replace("levels", ""))   # no level leaves the record before it is shown
            c = r["check1"]
            self.assertEqual((c["made"], c["calm"], c["pass"]), ("2026-12-20", 24346, True))
            self.assertEqual([t["pass"] for t in c["tests"]], [True, False])   # check 2's table is not check 1's
            self.assertIsNone(contract.country_check1(os.path.join(d, "missing.md")))

    def test_country_before_counts_published_days_per_level_against_escalation_weeks(self):
        """K2b: only days published with a level (active) count; a day is judged when its 30 days fall inside the UCDP read; an
        escalation week starting 1 to 30 days after it counts as followed. Counts only."""
        import json
        import contract
        with tempfile.TemporaryDirectory() as d:
            fw, esc, w = (os.path.join(d, x) for x in ("r.csv", "e.csv", "w.json"))
            with open(fw, "w") as f:
                f.write("day,iso3,reading,level,zc,live,active,prev_hash,hash\n"
                        "2026-09-01,IRQ,60,Watch,0,2,1,a,b\n"      # judged, a week starts on the 14th: followed
                        "2026-09-01,JOR,10,Normal,0,2,1,b,c\n"     # judged, no week for Jordan
                        "2026-08-01,IRQ,60,Watch,0,2,0,c,d\n"      # not published (active 0): left out
                        "2026-10-15,IRQ,90,Critical,0,2,1,d,e\n")  # its 30 days pass the UCDP read: counted, not judged
            with open(esc, "w") as f:
                f.write("iso3,week,deaths,median52\nIRQ,2026-09-14,40,5\nIRQ,2026-01-05,40,5\n")
            with open(w, "w") as f:
                json.dump({"reading_active": 1, "horizon": 30, "ucdp_through": "2026-10-31"}, f)
            b = contract.country_before(fw, esc, w)
            got = {x["level"]: (x["days"], x["judged"], x["followed"]) for x in b["levels"]}
            self.assertEqual(got, {"Normal": (1, 1, 0), "Watch": (1, 1, 1), "Elevated": (0, 0, 0), "Critical": (1, 0, 0)})
            self.assertNotIn("2026-09-14", json.dumps(b))   # the weeks themselves stay unpublished

    def test_place_wires_reads_each_kind_and_counts_only_tested_firings(self):
        import contract
        rec = {"window": 7, "places": {"made": "2026-12-20", "kinds": {
            "airlines": {"country": {"places": 188, "episodes": 769, "hits": 4, "without": 189, "days": 1, "events_watched": 48}},
            "bases": {"site": {"places": 113, "episodes": 164, "hits": 9, "without": 155, "days": 1, "events_watched": 113}}}}}
        w = contract.place_wires(rec)
        self.assertEqual(w["window"], 7)
        self.assertEqual([(r["kind"], r["name"], r["followed"], r["tested"]) for r in w["rows"]],
                         [("country", "Airliners thin out", 4, 193), ("site", "Bases emptying", 9, 164)])
        self.assertIsNone(contract.place_wires({"window": 7}))


if __name__ == "__main__":
    unittest.main()


class PlaceCards(unittest.TestCase):
    """6.10: a share card per lane and per country that has something to say, and the page's og:image when the workflow drew it."""

    @classmethod
    def setUpClass(cls):
        import dashboard
        import demo
        import geo
        import run
        cls.topo = geo.load()
        cls.data = dashboard.build_data(run.evaluate(demo.scenario("buildup")), "2026-12-20 06:00 UTC", True, None, cls.topo)

    def test_which_places_get_a_card(self):
        import share
        self.assertTrue(share.carded({"k": "l", "id": "red_sea"}))
        self.assertTrue(share.carded({"k": "c", "id": "irq", "now": "tension"}))
        self.assertTrue(share.carded({"k": "c", "id": "irn", "lv": "Watch"}))
        self.assertTrue(share.carded({"k": "c", "id": "isr", "r": "p"}))
        self.assertFalse(share.carded({"k": "c", "id": "fra", "lv": "Normal"}))
        self.assertFalse(share.carded({"k": "t", "id": "iraq", "lv": "Critical"}))   # theatres keep their own cards
        self.assertFalse(share.carded({"k": "s", "id": "ain_asad"}))

    def test_a_card_shows_the_level_only_when_shown_and_no_number(self):
        import share
        place = {"kind": "country", "id": "irq", "name": "Iraq", "cont": "AS", "now": "strikes", "level": "Normal", "lead": "Iraq: lead."}
        card = share.place_card_html(self.data, self.topo, place)
        self.assertIn("Country · Asia", card)
        self.assertIn(">Strikes</span>", card)
        self.assertNotIn(">Normal</span>", card)
        self.assertIn("Iraq: lead.", card)
        self.assertIn("/country/irq</span>", card)
        card = share.place_card_html(self.data, self.topo, dict(place, level="Elevated", now=None))
        self.assertIn(f">{share.LEVEL_WORD['Elevated']}</span>", card)
        self.assertNotIn(">Strikes</span>", card)
        lane = share.place_card_html(self.data, self.topo, {"kind": "lane", "id": "red_sea", "name": "Red Sea", "lead": "Red Sea: calm."},
                                     shape=[[[32, 12], [44, 12], [44, 28], [32, 28], [32, 12]]])
        self.assertIn(">Sea lane</div>", lane)
        self.assertIn("/lane/red_sea</span>", lane)

    def test_a_card_centres_a_country_across_the_antimeridian_and_rings_a_tiny_one(self):
        """Review of K8d: Russia's ring spans the antimeridian, so its box is read on 0 to 360; Bahrain is a sliver, so it is ringed."""
        import share
        lon0, _lat0, wlon, _ = share._box([[(30, 50), (180, 70), (-170, 65), (-175, 60), (30, 50)]])
        self.assertTrue(90 < lon0 < 120, lon0)
        self.assertLess(wlon, 180)
        tiny = [[(50.4, 25.8), (50.7, 25.8), (50.7, 26.3), (50.4, 26.3), (50.4, 25.8)]]
        place = {"kind": "country", "id": "bhr", "name": "Bahrain", "cont": "AS", "lead": "Bahrain: quiet."}
        self.assertIn("<circle", share.place_card_html(self.data, self.topo, place, rings=tiny))
        big = [[(40, 10), (50, 10), (50, 20), (40, 20), (40, 10)]]
        self.assertNotIn('r="28"', share.place_card_html(self.data, self.topo, dict(place, id="x"), rings=big))

    def test_cards_are_written_from_the_place_files_and_used_by_their_pages(self):
        import json
        import pages
        import share
        with tempfile.TemporaryDirectory() as site:
            v1 = os.path.join(site, "data", "v1")
            for d in ("country", "lane", "map"):
                os.makedirs(os.path.join(v1, d))
            places = [{"k": "c", "id": "irq", "n": "Iraq", "c": "AS", "now": "tension"}, {"k": "c", "id": "jor", "n": "Jordan", "c": "AS"},
                      {"k": "l", "id": "red_sea", "n": "Red Sea"}]
            files = {"places.json": {"places": places}, "country/irq.json": {"lead": "Iraq is under tension."},
                     "country/jor.json": {"lead": "Jordan: quiet."}, "lane/red_sea.json": {"lead": "Red Sea: 1 incident in 30 days."},
                     "map/lanes.json": {"features": [{"id": "red_sea", "geometry": {"type": "Polygon", "coordinates": [[[32, 12], [44, 12], [44, 28], [32, 12]]]}}]},
                     "countries.json": {"countries": [{"id": "irq", "name": "Iraq"}, {"id": "jor", "name": "Jordan"}]},
                     "brief.json": {"generated": "2026-12-20T06:00:00Z", "headline": "H.", "theatres": [], "counts": {}}}
            for name, doc in files.items():
                with open(os.path.join(v1, name), "w") as f:
                    json.dump(doc, f)
            self.assertEqual(share.write_place_cards(site, self.data, self.topo), 2)
            self.assertEqual(sorted(n for n in os.listdir(site) if n.startswith("og-card")), ["og-card-country-irq.html", "og-card-lane-red_sea.html"])
            with open(os.path.join(site, "og-card-country-irq.html")) as f:
                self.assertIn("Iraq is under tension.", f.read())
            os.makedirs(os.path.join(site, "og"))
            open(os.path.join(site, "og", "country-irq.jpg"), "wb").close()   # the workflow drew Iraq's card, not the lane's
            dist = os.path.join(site, "..", os.path.basename(site) + "-dist")
            os.makedirs(dist)
            try:
                with open(os.path.join(dist, "index.html"), "w") as f:
                    f.write('<!doctype html><html><head><meta charset="utf-8"><title>Kestrel</title><meta name="description" content="x">'
                            '</head><body><div id="root"></div></body></html>')
                pages.build(site, dist)
            finally:
                shutil.rmtree(dist)

            def og(*p):
                with open(os.path.join(site, *p, "index.html")) as f:
                    return re.search(r'<meta property="og:image" content="([^"]+)"', f.read()).group(1)
            self.assertIn("/og/country-irq.jpg?v=", og("country", "irq"))
            self.assertIn("/og/country-irq.jpg?v=", og("country", "irq", "signals"))
            self.assertIn("/og.jpg?v=", og("country", "jor"))
            self.assertIn("/og.jpg?v=", og("lane", "red_sea"))
