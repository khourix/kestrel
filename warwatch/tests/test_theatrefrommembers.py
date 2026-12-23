"""K9: theatres read their core members' summed signals (theatrefrommembers.py). Run with test_warwatch.py."""
import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import theatrefrommembers as TFM  # noqa: E402

END = dt.date(2026, 12, 20)
DAYS = [(END - dt.timedelta(days=459 - i)).isoformat() for i in range(460)]
M = {"families": {"news_conflict": {"how": "sum", "kind": "count", "direction": "up", "lag": 1},
                  "air_badgps": {"how": "pool", "kind": "share", "direction": "up", "lag": 1},
                  "web_traffic": {"how": "strongest", "kind": "level", "direction": "down", "lag": 1}},
     "pool": {"air_badgps": {"denominator": "air_aircraft", "minimum": 20.0}}}
SPEC = {"theatres": {"israel": {"core": ["ISR", "PSE"], "party": [], "spillover": []},
                     "horn": {"core": ["ETH"], "party": [], "spillover": [], "status": "provisional"}}}


def _record(rise=("IL",)):
    """Israel and Palestine: news counts steady, Israel's (or `rise`'s) tripling in the last week; GPS shares and aircraft; Palestine's
    web traffic falls in the last week."""
    vals = {"news_conflict": {}, "air_badgps": {}, "air_aircraft": {}, "web_traffic": {}}
    for iso, base in (("IL", 40.0), ("PS", 20.0)):
        for i, d in enumerate(DAYS):
            late = i >= len(DAYS) - 7
            vals["news_conflict"].setdefault(iso, {})[d] = base * (3 if late and iso in rise else 1) + (i * 7 % 5)
            vals["air_badgps"].setdefault(iso, {})[d] = 0.02 + (i % 3) * 0.001
            vals["air_aircraft"].setdefault(iso, {})[d] = 500.0 + (i % 4)
            vals["web_traffic"].setdefault(iso, {})[d] = 100.0 * (0.4 if late and iso == "PS" else 1) + (i % 6)
    return vals, {"gdelt": DAYS, "gpsjam": DAYS, "radar": DAYS}


class Names(unittest.TestCase):
    def test_every_family_a_theatre_sums_has_a_name_in_plain_words(self):
        for fam in TFM.TM._json(TFM.TM.WEIGHTS)["families"]:
            self.assertNotRegex(TFM.family_name(fam), r"_", fam)


class Build(unittest.TestCase):
    def test_one_summed_series_per_family_for_the_17_only(self):
        summed, parts = TFM.build(_record(), END, m=M, spec=SPEC)
        self.assertEqual(set(summed), {"israel"})    # a provisional theatre has no box composite to replace
        ids = {s["id"]: s for s in summed["israel"]}
        self.assertEqual(set(ids), {"sum_news_conflict_israel", "sum_air_badgps_israel", "sum_web_traffic_israel"})
        news = ids["sum_news_conflict_israel"]
        self.assertEqual((news["basis"], news["domain"], news["members"]), ("summed", "information", ["ISR", "PSE"]))
        d = dict(news["points"])
        self.assertAlmostEqual(d[DAYS[100]], 40 + 100 * 7 % 5 + 20 + 100 * 7 % 5)   # Israel plus Palestine
        web = ids["sum_web_traffic_israel"]
        self.assertEqual(web["strongest"], "PSE")    # the strongest warning: Palestine's fall
        self.assertIn("Palestine today", web["label"])
        self.assertGreater(parts["israel"]["ISR"]["news_conflict"], 0)
        self.assertLess(parts["israel"]["PSE"]["news_conflict"], parts["israel"]["ISR"]["news_conflict"] / 100)   # steady: next to no push
        self.assertEqual(parts["israel"]["PSE"]["web_traffic"], 1.0)

    def test_apply_takes_the_replaced_box_series_out_of_the_composite_and_marks_the_rest(self):
        summed, _ = TFM.build(_record(), END, m=M, spec=SPEC)
        series = [{"id": "gdelt_fight_israel", "theatre": "israel", "scored": True}, {"id": "gpsjam_israel", "theatre": "israel", "scored": True},
                  {"id": "ais_presence_israel", "theatre": "israel", "scored": True}]
        n = TFM.apply(series, summed, where={"news_conflict": {"israel"}, "air_badgps": {"israel"}})
        by = {s["id"]: s for s in series}
        self.assertEqual(n, 2)
        self.assertEqual((by["gdelt_fight_israel"]["scored"], by["gdelt_fight_israel"]["replaced_by"]), (False, "sum_news_conflict_israel"))
        self.assertFalse(by["gpsjam_israel"]["scored"])
        self.assertTrue(by["ais_presence_israel"]["scored"])          # a sea series with no member sum stays (K9 scope, note a)
        self.assertEqual(by["ais_presence_israel"]["basis"], "box")
        self.assertIn("sum_news_conflict_israel", by)
        self.assertTrue(by["sum_news_conflict_israel"]["scored"])

    def test_a_sum_that_does_not_track_its_box_is_shown_beside_it_unscored(self):
        summed, _ = TFM.build(_record(), END, m=M, spec=SPEC)
        series = [{"id": "gdelt_fight_israel", "theatre": "israel", "scored": True}, {"id": "gpsjam_israel", "theatre": "israel", "scored": True}]
        self.assertEqual(TFM.apply(series, summed, where={"news_conflict": {"israel"}}), 1)
        by = {s["id"]: s for s in series}
        self.assertTrue(by["gpsjam_israel"]["scored"])                # the gate found no tracking here: the box stays
        self.assertNotIn("replaced_by", by["gpsjam_israel"])
        self.assertEqual((by["sum_air_badgps_israel"]["scored"], by["sum_air_badgps_israel"]["context"]), (False, True))

    def test_a_sum_too_short_to_score_does_not_replace_its_box(self):
        summed, _ = TFM.build(_record(), END, m=M, spec=SPEC)
        for s in summed["israel"]:
            s["points"] = s["points"][-5:]
        series = [{"id": "gdelt_fight_israel", "theatre": "israel", "scored": True}]
        self.assertEqual(TFM.apply(series, summed, where={"news_conflict": {"israel"}}), 0)
        self.assertTrue(series[0]["scored"])

    def test_a_box_kept_out_of_the_score_keeps_its_sum_out_too(self):
        """catalog.ZERO_WEIGHT (IODA, OONI) and NOT_TESTED boxes are unscored; their sums must not bring the family back into the
        theatre's reading (Syria, 21 December 2026: two IODA sums at z 5 took it from 3.7 to 46.7)."""
        import engine
        news = {"id": "gdelt_fight_israel", "theatre": "israel", "domain": "information", "direction": "up", "lag": False,
                "kind": "daily", "scored": True, "score": {"z": 1.0}, "points": []}
        box = {"id": "cfr_http_israel", "theatre": "israel", "domain": "geospatial", "direction": "down", "lag": False,
               "kind": "daily", "scored": False, "score": {"z": -3.0}, "points": []}
        before = engine.theatre_items([dict(news), dict(box)], "israel")
        summed, _ = TFM.build(_record(), END, m=M, spec=SPEC)
        for s in summed["israel"]:
            s["score"] = {"z": 5.0 if s["direction"] == "up" else -5.0}
        series = [dict(news), box]
        self.assertEqual(TFM.apply(series, summed, where={"web_traffic": {"israel"}, "news_conflict": set(), "air_badgps": set()}), 0)
        by = {s["id"]: s for s in series}
        self.assertNotIn("replaced_by", by["cfr_http_israel"])
        self.assertEqual((by["sum_web_traffic_israel"]["scored"], by["sum_web_traffic_israel"]["context"]), (False, True))
        self.assertEqual(by["sum_web_traffic_israel"]["scale"], ("level", 0.01, 0.0))   # as the country's own page scores it
        self.assertEqual(engine.theatre_items(series, "israel"), before)

    def test_ukraine_keeps_its_military_aircraft_box(self):
        """The phase 3 gate: Ukraine's own military aircraft are 0.4% of the box (r 0.04), so the box stays scored."""
        where = TFM.tracks()
        self.assertNotIn("ukraine", where["air_mil"])
        self.assertIn("gulf", where["air_mil"])
        pts = [(d, 3.0 + i % 4) for i, d in enumerate(DAYS[-200:])]
        summed = {"ukraine": [{"id": "sum_air_mil_ukraine", "family": "air_mil", "kind": "daily", "status": "ok", "points": pts}]}
        series = [{"id": "adsb_ukraine_mil", "theatre": "ukraine", "scored": True}]
        self.assertEqual(TFM.apply(series, summed, where=where), 0)
        self.assertTrue(series[0]["scored"])

    def test_the_committed_replace_list_is_the_tools_output(self):
        """data/member_tracks.json is written by tools/member-tracks.py; rerun it after the gate report changes."""
        import importlib.util
        import json
        tool = os.path.join(os.path.dirname(TFM.HERE), "tools", "member-tracks.py")
        spec = importlib.util.spec_from_file_location("member_tracks", tool)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with open(TFM.TRACKS) as f:
            self.assertEqual(json.load(f), mod.current())

    def test_the_chance_model_reads_the_same_evidence_before_and_after(self):
        import model
        summed, _ = TFM.build(_record(), END, m=M, spec=SPEC)
        box = [{"id": "gdelt_fight_israel", "theatre": "israel", "scored": True, "direction": "up", "score": {"z": 2.5}},
               {"id": "gpsjam_israel", "theatre": "israel", "scored": True, "direction": "up", "score": {"z": 1.5}}]
        for s in summed["israel"]:
            s["score"] = {"z": 4.0}
        before = model.evidence([dict(b) for b in box], "israel")
        series = [dict(b) for b in box]
        TFM.apply(series, summed, where={"news_conflict": {"israel"}, "air_badgps": {"israel"}})
        self.assertEqual(model.evidence(series, "israel"), before)


class Shares(unittest.TestCase):
    def test_a_sum_shown_beside_its_box_does_not_count_toward_shares(self):
        parts = {"ISR": {"news_conflict": 1.0, "air_badgps": 0.0}, "PSE": {"news_conflict": 0.0, "air_badgps": 1.0}}
        series = [{"id": "a", "family": "news_conflict", "domain": "information", "direction": "up", "score": {"z": 3.0}},
                  {"id": "b", "family": "air_badgps", "domain": "information", "direction": "up", "score": {"z": 3.0},
                   "scored": False, "context": True}]
        self.assertEqual(TFM.shares(parts, series, {"information": 1.0}), {"ISR": 1.0, "PSE": 0.0})

    def _series(self, z_news, z_web):
        return [{"id": "a", "family": "news_conflict", "domain": "information", "direction": "up", "score": {"z": z_news}},
                {"id": "b", "family": "web_traffic", "domain": "geospatial", "direction": "down", "score": {"z": z_web}}]

    def test_shares_split_each_warning_by_push_weighted_by_domain_and_sum_to_one(self):
        parts = {"ISR": {"news_conflict": 3.0, "web_traffic": 0.0}, "PSE": {"news_conflict": 1.0, "web_traffic": 1.0}}
        sh = TFM.shares(parts, self._series(2.0, -2.0), {"information": 0.5, "geospatial": 0.5})
        self.assertAlmostEqual(sum(sh.values()), 1.0, places=2)
        # news: 0.5 x 2 split 3:1; web: 0.5 x 2 all Palestine's -> Israel 0.75, Palestine 1.25, of 2
        self.assertAlmostEqual(sh["ISR"], 0.375, places=3)
        self.assertAlmostEqual(sh["PSE"], 0.625, places=3)

    def test_no_share_when_nothing_reads_a_warning(self):
        parts = {"ISR": {"news_conflict": 1.0}, "PSE": {"news_conflict": 1.0}}
        self.assertEqual(TFM.shares(parts, self._series(-1.0, 1.0), {"information": 0.5, "geospatial": 0.5}), {})


class Switch(unittest.TestCase):
    def test_the_switch_day_and_the_day_after_are_quiet(self):
        with mock.patch.object(TFM.C, "THEATRE_FROM_MEMBERS", True), mock.patch.object(TFM.C, "THEATRE_SUMS_SINCE", "2026-12-21"):
            self.assertEqual([TFM.quiet(d) for d in ("2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23")], [False, True, True, False])
        with mock.patch.object(TFM.C, "THEATRE_FROM_MEMBERS", False):
            self.assertFalse(TFM.quiet("2026-12-21"))

    def test_a_theatres_level_move_on_the_switch_day_is_not_a_change(self):
        import placechanges as P
        places = [{"k": "t", "id": "iraq", "n": "Iraq", "lv": "Watch", "tw": 2}]
        snap = {"2026-12-20": {("theatre", "iraq"): {"day": "2026-12-20", "kind": "theatre", "id": "iraq", "level": "Normal", "now": "",
                                                    "tw": "1", "advice": ""}}}
        with mock.patch.multiple(TFM.C, THEATRE_FROM_MEMBERS=True, THEATRE_SUMS_SINCE="2026-12-21", THEATRE_WARNING_SINCE=None):
            self.assertEqual(P.changes(snap, places, [], "2026-12-21"), [])
            got = {c["what"] for c in P.changes(snap, places, [], "2026-12-23")}
        self.assertEqual(got, {"level", "tripwire"})

    def test_rolled_up_tripwires_name_the_place_that_set_them_off(self):
        import tells
        theatres = {"iraq": {"tells": [{"id": "bases", "n": "Bases emptying", "on": False, "date": None}, {"id": "x", "n": "X", "on": True}]}}
        rolled = {"iraq": [{"id": "bases", "on": True, "date": "2026-12-19", "place": {"kind": "site", "id": "ain_asad", "name": "Ain al-Asad"},
                            "line": "On in Ain al-Asad since 18 Dec"}, {"id": "x", "on": None}]}
        self.assertEqual(tells.apply_rollup(theatres, rolled, record={}), 1)
        b, x = theatres["iraq"]["tells"]
        self.assertEqual((b["on"], b["place"]["id"], b["line"]), (True, "ain_asad", "On in Ain al-Asad since 18 Dec"))
        self.assertTrue(x["on"])     # not read at its places: the theatre's own row stands
        self.assertEqual(b["rec_of"], "box")     # the roll-up has no record of its own here: the box rule's stays, and says so

    def test_a_rolled_lamp_carries_the_roll_ups_own_record(self):
        import tells
        theatres = {"iraq": {"tells": [{"id": "bases", "n": "Bases emptying", "on": False, "rec": {"episodes": 9, "hits": 2}}]}}
        rolled = {"iraq": [{"id": "bases", "on": True, "date": "2026-12-19", "place": None, "line": "On"}]}
        record = {"places": {"rollup": {"bases": {"iraq": {"box": {"episodes": 9}, "places": {"episodes": 4, "hits": 1, "without": 3,
                                                                                            "days": 20, "first": "2024-06-19", "last": "2026-12-03"}}}}}}
        tells.apply_rollup(theatres, rolled, record=record)
        b = theatres["iraq"]["tells"][0]
        self.assertEqual((b["place_rec"]["episodes"], b["place_rec"]["hits"], b["rec_of"]), (4, 1, "places"))
        self.assertEqual(b["rec"], {"episodes": 9, "hits": 2})     # the box rule's, summed over every theatre, stays

    def test_the_box_record_is_the_same_in_every_theatre_file(self):
        """The Record page sums `record` from one theatre's file, so a roll-up must not change it."""
        import contract
        import tells
        glob = {"episodes": 29, "hits": 3, "events": 159, "caught": 4, "first": "2018-03-11", "theatres": 14}
        theatres = {t: {"tells": [{"id": "bases", "n": "Bases emptying", "on": False, "rec": dict(glob)}]} for t in ("iraq", "iran")}
        rolled = {"iraq": [{"id": "bases", "on": True, "date": "2026-12-19", "place": None, "line": "On"}]}
        record = {"places": {"rollup": {"bases": {"iraq": {"places": {"episodes": 4, "hits": 1, "without": 3, "first": "2024-06-19"}}}}}}
        tells.apply_rollup(theatres, rolled, record=record)
        data = {"theatres": theatres}
        iraq, iran = contract.theatre_tells(data, "iraq")[0], contract.theatre_tells(data, "iran")[0]
        self.assertEqual(iraq["record"], iran["record"])
        self.assertEqual((iraq["placeRecord"]["episodes"], iraq["recordOf"]), (4, "places"))
        self.assertNotIn("placeRecord", iran)
