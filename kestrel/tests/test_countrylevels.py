"""Levels that come from the countries (21 December 2026): the site's headline counts countries, a theatre of several has no level
of its own, the Record page reads the test of the chance that sets them, and ship attacks reach What changed."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C
import contract
import lanes
import placechanges
import share
import theatrelife as TL


class Headline(unittest.TestCase):
    USUAL = {"Critical": {"median": 23, "low": 21, "high": 28}}

    def test_countries_against_their_usual_number(self):
        say = lambda n: share._countries_say({"now": {"Critical": n}, "usual": self.USUAL})
        self.assertEqual(say(24), "24 countries read Critical, about as many as usual.")
        self.assertEqual(say(5), "Five countries read Critical, fewer than the usual 23.")
        self.assertEqual(say(31), "31 countries read Critical, more than the usual 23.")
        self.assertEqual(share._countries_say({"now": {"Critical": 1}}), "One country reads Critical.")

    def test_counts_each_level_and_nothing_before_levels_show(self):
        index = [{"id": "ukr", "level": "Critical"}, {"id": "irq", "level": "Elevated"}, {"id": "fra", "level": "Normal"}, {"id": "ata", "level": None}]
        got = share.country_levels({"country_index": index, "country_chance": {"UKR": .2}})
        self.assertEqual(got["now"], {"Critical": 1, "Elevated": 1, "Watch": 0})
        self.assertEqual(set(got.get("usual") or {"Critical": 0, "Elevated": 0, "Watch": 0, "from": 0, "to": 0}), {"Critical", "Elevated", "Watch", "from", "to"})
        self.assertIsNone(share.country_levels({"country_index": [{"id": "ukr"}]}))


class TheatresOfSeveralCountries(unittest.TestCase):
    def test_they_have_no_level_and_say_how_many_stand_highest(self):
        ml = TL.member_levels(["SAU", "QAT", "ARE"], {"SAU": "Critical", "QAT": "Watch", "ARE": "Normal"})
        self.assertEqual(ml, {"n": 3, "Critical": 1, "Watch": 1})
        self.assertEqual(contract._members_top(ml), "1 of 3 countries Critical")
        self.assertEqual(contract._members_top({"n": 3}), "")
        self.assertEqual(contract._members_top(None), "")

    def test_the_badge_says_it_and_carries_no_number(self):
        svg = contract.badge({"name": "GCC (Gulf states)", "buildup": "2 of 6 countries Watch", "reading": 41.2})
        self.assertIn("GCC · 2 of 6 countries Watch</title>", svg)
        self.assertNotIn("41", svg.split("<title>")[1].split("</title>")[0])


class Now(unittest.TestCase):
    def test_who_gave_the_word(self):
        data = {"theatre_now": {"iraq": ("Tension in Iraq", "2026-10", "tension", "IRQ", "members"), "iran": ("Strikes at sea", "2026-12", "strikes", None, "hand")}}
        self.assertEqual([contract.now_by(t, data) for t in ("iraq", "iran", "korea")], ["members", "hand", None])


class LevelsRecord(unittest.TestCase):
    HEAD = ("| Rule | What it is | Calm at Watch+ | Calm at Critical | Passes calm test | AUC (95%) | Shifted control | Positives at Watch+ | "
            "Positive / calm days |\n|---|---|---|---|---|---|---|---|---|\n")

    def test_reads_the_two_tests_from_the_report(self):
        x = contract.chance_record()
        self.assertEqual((x["test"]["watch"], x["test"]["critical"], x["test"]["passes"]), (12.1, 1.6, True))   # round 2's test days, not its fit days
        self.assertEqual([(r["watch"], r["critical"], r["passes"]) for r in x["theatres"].values()], [(60.2, 8.4, False), (21.2, 8.2, False)])
        self.assertEqual(x["lines"], {"Critical": .099, "Elevated": .027, "Watch": .010})

    def test_a_missing_row_is_none(self):
        text = "## Round 3\n\n" + self.HEAD + "| R8 | a rule | 74.9% | 21.6% | no | 0.853 (0.733 to 0.934) | 0.858 (0.742 to 0.935) | 94.4% | 603 / 1,495 |\n"
        self.assertEqual(contract.rollup_row(text, "## Round 3", "R8")["calm"], 1495)
        self.assertIsNone(contract.rollup_row(text, "## Round 3", "R9"))
        self.assertIsNone(contract.rollup_row(text, "## Round 4", "R8"))

    def test_counts_the_days_since_the_levels_went_live(self):
        with tempfile.TemporaryDirectory() as d:
            log, esc, w = (os.path.join(d, x) for x in ("log.csv", "e.csv", "w.json"))
            with open(log, "w") as f:
                f.write("date,iso3,p_esc\n2026-12-20,IRQ,0.5\n"          # before the levels were shown: left out
                        "2026-12-21,IRQ,0.2\n2026-12-21,JOR,0.001\n"      # judged; a week starts in Iraq on 4 January
                        "2027-02-01,IRQ,0.03\n2027-02-01,JOR,\n")         # its 30 days pass the record; no chance that day
            with open(esc, "w") as f:
                f.write("iso3,week,deaths,median52\nIRQ,2027-01-04,40,5\n")
            with open(w, "w") as f:
                json.dump({"horizon": 30, "ucdp_through": "2027-01-31"}, f)
            b = contract.chance_before(log, esc, w, since="2026-12-21")
            self.assertEqual({x["level"]: (x["days"], x["judged"], x["followed"], x["expected"]) for x in b["levels"]},
                             {"Critical": (1, 1, 1, .2), "Elevated": (1, 0, 0, 0), "Watch": (0, 0, 0, 0), "Normal": (1, 1, 0, 0)})
            self.assertEqual((b["days"], b["countries"], b["judgedFrom"]), (2, 2, "2027-01-20"))
            self.assertNotIn("2027-01-04", json.dumps(b))   # the weeks themselves stay unpublished


class Question(unittest.TestCase):
    """"Is the Strait of Hormuz open?" is answered against normal traffic, never against the crisis's own low."""

    def ask(self, ships, attacks):
        import datetime as dt
        d0 = dt.date(2026, 12, 21)
        pts = [[(d0 - dt.timedelta(days=k)).isoformat(), ships] for k in range(400, -1, -1)]   # low all year: its own usual is low too
        return contract.question({"generated": "2026-12-21 21:00 UTC", "series": [{"id": "hormuz_cross_iran", "l": "Ships", "url": "", "pts": pts}],
                                  "ship_attacks": [{"n": str(i), "day": "2026-12-20", "lat": 26.5, "lon": 56.4} for i in range(attacks)]}, "gulf")

    def test_a_strait_nearly_shut_all_year_reads_barely(self):
        q = self.ask(10, 2)
        self.assertEqual((q["word"], q["attacks"]), ("Barely.", 2))
        self.assertEqual(q["say"], "About 10 ships a day in the week to 21 Dec (hormuz.now), against about 90 in 2023 to 2025, and 2 attacks on ships "
                                   "nearby reported to the UK Navy this week.")
        self.assertEqual((q["by"], q["also"]), ("hormuz.now", []))

    def test_two_counts_of_one_strait_are_both_named(self):
        import datetime as dt
        back = lambda end, n: [[(dt.date.fromisoformat(end) - dt.timedelta(days=k)).isoformat(), n] for k in range(400, -1, -1)]     # noqa: E731
        data = {"generated": "2026-12-21 21:00 UTC", "ship_attacks": [], "series": [{"id": "hormuz_cross_iran", "l": "Ships", "url": "", "pts": back("2026-12-21", 9)},
                                                                                   {"id": "portwatch_hormuz", "l": "Ships", "url": "", "pts": back("2026-12-20", 4)}]}
        q = contract.question(data, "iran")
        self.assertEqual(q["say"], "About 4 ships a day in the week to 20 Dec (IMF PortWatch), or 9 by hormuz.now's count, against about 90 in 2023 to 2025.")
        data["generated"] = "2027-01-15 21:00 UTC"
        data["series"][0]["pts"] = back("2027-01-15", 9)       # PortWatch has gone quiet: the count that still runs leads, alone
        q = contract.question(data, "iran")
        self.assertEqual((q["by"], q["value"], q["also"]), ("hormuz.now", 9, []))

    def test_normal_traffic_reads_yes_unless_ships_were_attacked(self):
        self.assertEqual(self.ask(88, 0)["word"], "Yes, much as usual.")
        self.assertEqual(self.ask(88, 1)["word"], "Yes, but ships were attacked there this week.")


class WhatChanged(unittest.TestCase):
    def test_a_ship_attack_is_a_key_item_on_its_lane(self):
        data = {"theatres": {"iran": {"name": "Iran"}, "global": {"name": "World"}}, "ship_attacks": [
            {"n": "257", "day": "2026-12-21", "lat": 26.5, "lon": 56.4}, {"n": "256", "day": "2026-12-21", "lat": 26.4, "lon": 56.5},
            {"n": "1", "day": "2026-12-21", "lat": 48.0, "lon": 2.0}]}      # a misplaced point, in Paris: in no lane or theatre
        out = contract.attack_items(data)
        self.assertEqual(len(out), 1)
        x = out[0]
        self.assertEqual((x["kind"], x["tier"], x["title"], x["to"]), ("attack", "key", "2 ships attacked", {"view": "lane", "id": "hormuz"}))
        self.assertIn("incidents 256, 257", x["detail"])

    def test_a_ship_attacked_outside_every_lane_is_in_the_sea_the_list_names(self):
        rows = [["UKMTO 259: Attack, Tanker near Northern Arabian Gulf 2026-12-21", "2026-12-21", "21.15", "48.93"]]
        data = {"theatres": {"gulf": {"name": "GCC"}, "global": {"name": "World"}}, "ship_attacks": lanes.attacks(rows, "2026-12-21")}
        self.assertEqual([(x["where"], x["to"]["id"]) for x in contract.attack_items(data)], [("Northern Persian Gulf", "gulf")])

    def test_the_switch_of_method_is_not_a_change(self):
        since = C.LEVEL_CHANCE_SINCE
        self.assertEqual(since, "2026-12-21")
        q = lambda key, day: placechanges._level_quiet(key, day)
        self.assertTrue(q(("country", "som"), "2026-12-21"))
        self.assertTrue(q(("country", "som"), "2026-12-22"))
        self.assertFalse(q(("country", "som"), "2026-12-23"))
        self.assertFalse(q(("theatre", "iran"), "2026-12-21"))


if __name__ == "__main__":
    unittest.main()
