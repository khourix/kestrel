"""docs/WARNING_PLAN.md: the theatres' early warning, its two signs, its states and its record."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import contract  # noqa: E402
import demo  # noqa: E402
import flareup as F  # noqa: E402
import lead  # noqa: E402
import marketwarn as M  # noqa: E402
import placechanges as P  # noqa: E402
import share  # noqa: E402
import sources  # noqa: E402
import theatres as TH  # noqa: E402
import warning as W  # noqa: E402

DAY = dt.date(2026, 12, 22)
CORES = {"iran": ["IRN"], "israel": ["ISR", "PSE"], "yemen": ["YEM"], "taiwan": ["TWN"], "horn": ["ETH"]}


def event(q, yes, volume=50000, made="2026-12-01T00:00:00Z", end="2027-01-31T00:00:00Z", slug="x", mid=None, **k):
    return {"slug": slug, "markets": [{"id": mid or q, "question": q, "outcomes": '["Yes", "No"]', "outcomePrices": json.dumps([str(yes), str(1 - yes)]),
                                       "volume": str(volume), "createdAt": made, "endDate": end, "closed": False, **k}]}


class Attacks(unittest.TestCase):
    def test_a_jump_is_five_attacks_and_three_times_the_year_before(self):
        w = [2.0] * 60
        self.assertFalse(any(F.jumps(w)))
        self.assertFalse(F.jumps(w + [5.0])[-1])      # five, under three times two
        self.assertTrue(F.jumps(w + [6.0])[-1])
        self.assertFalse(F.jumps([0.0] * 60 + [4.0])[-1])    # any number is three times nothing, so five at least
        self.assertFalse(any(F.jumps([50.0] * 40)))   # less than a year on record says nothing

    def test_a_second_jump_inside_thirteen_weeks_is_the_same_one(self):
        js = [False] * 60 + [True, False, True] + [False] * 13 + [True]
        self.assertEqual([k for k, x in enumerate(F.starts(js)) if x], [60, 76])

    def test_later_weeks_never_change_a_forecast(self):
        m, w = F.load()["late"]["3"], [float((k * 7) % 5) for k in range(200)]
        a, b = F.Counts(w), F.Counts(w[:150] + [99.0] * 50)
        self.assertEqual(a.features(150), b.features(150))
        self.assertEqual(F.chance(a, 150, m), F.chance(b, 150, m))

    def test_no_forecast_without_attacks_and_none_while_a_jump_is_known(self):
        self.assertFalse(F.Counts([0.0] * 100).alive(100))
        c = F.Counts([1.0] * 100 + [9.0, 1.0])
        self.assertTrue(c.jumped(102))
        self.assertEqual(F.chance(c, 102, None), 0.0)

    def test_the_start_of_a_record_is_not_a_jump(self):
        w = [0.0] * 300 + [20.0] * 200          # a country the record only covers from week 300
        self.assertTrue(any(F.Counts(w).js))
        c = F.Counts(w, 300)
        self.assertFalse(any(c.js))
        self.assertEqual([c.alive(403), c.alive(404)], [False, True])

    def test_deaths_are_never_read(self):
        src = open(os.path.join(os.path.dirname(F.__file__), "flareup.py"), encoding="utf-8").read()
        self.assertNotIn("conflict_deaths", src)


class Markets(unittest.TestCase):
    def test_which_questions_count(self):
        self.assertEqual(M.act("US strikes Iran by January 31, 2027?")[:3], ("strike", ("US",), "IRN"))
        self.assertEqual(M.act("Will China invade Taiwan by end of 2026?")[0], "invade")
        for q in ("Will the war in Ukraine end by March 31?", "US-Iran nuclear deal by March 31?", "Israel x Hamas ceasefire by January 31?", "Will Trump say Iran this week?"):
            self.assertIsNone(M.act(q), q)

    def test_a_price_is_put_on_four_weeks(self):
        self.assertEqual(M.in_28_days(0.2, 20), 0.2)      # nearer: as it stands
        self.assertLess(M.in_28_days(0.2, 56), 0.2)
        self.assertAlmostEqual(1 - (1 - M.in_28_days(0.36, 56)) ** 2, 0.36, places=6)

    def test_the_market_reaches_its_theatre(self):
        got = W.markets(W.parse([event("US strikes Iran by January 31, 2027?", 0.42)]), CORES, DAY, [0.0, 1.0])
        self.assertEqual(list(got), ["iran"])
        self.assertEqual(got["iran"][0]["what"], "the US attacks Iran")
        self.assertTrue(0.2 < got["iran"][0]["p"] < 0.42)
        self.assertEqual(got["iran"][0]["by"], "2027-01-31")

    def test_an_attack_that_just_happened_is_no_longer_ahead(self):
        qs = W.parse([event("US strikes Iran by January 31, 2027?", 0.42),
                      event("US strikes Iran by December 31, 2026?", 0.999, mid="b", closed=True, closedTime="2026-12-20 10:00:00+00")])
        self.assertEqual(W.markets(qs, CORES, DAY, [0.0, 1.0]), {})
        self.assertEqual(W.hits(qs, CORES, DAY), {"iran": {"what": "the US attacked Iran", "day": "2026-12-20", "url": "https://polymarket.com/event/x"}})
        self.assertEqual(W.hits(qs, CORES, DAY + dt.timedelta(days=27)), {})

    def test_an_attack_that_landed_is_the_place_attacked_only(self):
        cores = {"afpak": ["AFG", "PAK"], "southasia": ["IND", "PAK"], "ukraine": ["UKR"]}
        won = lambda q: W.parse([event(q, 0.999, closed=True, closedTime="2026-12-08 10:00:00+00")])
        self.assertEqual(list(W.hits(won("Pakistan military action against Afghanistan by January 31, 2027?"), cores, DAY)), ["afpak"])
        self.assertEqual(W.hits(won("Ukraine strikes a Russian naval vessel again by January 31, 2027?"), cores, DAY), {})

    def test_an_iraqi_militia_is_not_lebanons_hezbollah(self):
        self.assertIsNone(M.act("Iraqi government forces clash with Kataib Hezbollah by December 31, 2026?"))
        self.assertEqual(M.act("Israel strikes Hezbollah by December 31, 2026?")[2], "HEZBOLLAH")

    def test_long_pages_are_asked_for_compressed(self):
        with mock.patch.object(sources, "get", return_value=[]) as g:
            with self.assertRaises(RuntimeError):
                W.fetch_questions(DAY)
        self.assertTrue(all(c.kwargs["headers"] == {"Accept-Encoding": "gzip"} for c in g.call_args_list))

    def test_a_quote_nobody_took_is_not_a_price(self):
        self.assertEqual(W.markets(W.parse([event("US strikes Iran by January 31, 2027?", 0.42, volume=20)]), CORES, DAY, [0.0, 1.0]), {})

    def test_an_empty_list_is_a_failure_and_the_last_reading_stands_three_days(self):
        with self.assertRaises(RuntimeError):
            W.fetch_questions(DAY, get=lambda url: [])
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "k.json")
            W._keep({"iran": [{"p": .3}]}, {"yemen": {"day": "2026-12-20"}}, DAY, p)
            self.assertEqual(W._kept(DAY + dt.timedelta(days=3), p)[1:], ({"iran": [{"p": .3}]}, {"yemen": {"day": "2026-12-20"}}))
            self.assertIsNone(W._kept(DAY + dt.timedelta(days=4), p))

    def test_every_topic_is_read_to_its_last_page(self):
        asked = []

        def get(url):
            asked.append(url)
            return [event("US strikes Iran by January 31, 2027?", 0.4)] * (100 if "offset=0" in url and "closed=false" in url and "tag_slug=iran" in url else 1)
        self.assertEqual(len(W.fetch_questions(DAY, get=get)), 1)
        self.assertEqual(sum("tag_slug=iran" in u and "closed=false" in u for u in asked), 2)


class WhoABetCountsFor(unittest.TestCase):
    """A bet moves the theatre where the attack would come, and is only listed on the attacker's own page (docs/WARNING.md, "After the test")."""
    CORES = {**CORES, "ukraine": ["UKR"], "europe_east": ["POL", "LTU", "LVA", "EST", "FIN", "ROU"], "korea": ["KOR", "PRK"], "southasia": ["IND", "PAK"], "afpak": ["AFG", "PAK"],
             "caucasus": ["ARM", "AZE", "GEO"]}

    def read(self, *questions):
        return W.markets(W.parse([event(q, p, mid=q) for q, p in questions]), self.CORES, DAY, [0.0, 1.0])

    def counted(self, q):
        return sorted(t for t, ms in self.read((q, .4)).items() if W.counts(ms[0]))

    def test_the_attackers_own_theatre_is_not_moved(self):
        got = self.read(("Iran strikes Israel by January 31, 2027?", .4))
        self.assertEqual(sorted(got), ["iran", "israel"])                         # both pages list it
        self.assertEqual([t for t in got if W.counts(got[t][0])], ["israel"])     # it counts for one
        self.assertIs(got["iran"][0]["counts"], False)
        self.assertNotIn("counts", got["israel"][0])
        ws = W.join(self.CORES, {"iran": {"p": .02, "last4": 0, "usual4": 0}}, got)
        self.assertEqual((ws["israel"]["by"], ws["iran"]["by"], ws["iran"]["p"], ws["iran"]["state"]), ("markets", None, .02, "steady"))

    def test_the_bets_that_count_come_first_whatever_their_chance(self):
        got = self.read(("Iran strikes Israel by January 31, 2027?", .6), ("Israel strikes Iran by January 31, 2027?", .2))["iran"]
        self.assertEqual([(m["what"], W.counts(m)) for m in got], [("Israel attacks Iran", True), ("Iran attacks Israel", False)])
        self.assertEqual(W.top(got)["what"], "Israel attacks Iran")
        w = W.join(self.CORES, {}, {"iran": got})["iran"]
        self.assertEqual((w["p"], contract.warning_row(w)["what"]), (got[0]["p"], "Israel attacks Iran"))

    def test_a_bet_that_only_lists_is_no_reading(self):
        got = {"korea": [{"what": "North Korea attacks Japan", "p": .3, "counts": False}]}
        self.assertNotIn("korea", W.join(self.CORES, {}, got))      # with no attack counts either, there is nothing to say
        w = W.join(self.CORES, {"korea": {"last4": 0, "usual4": 0}}, got)["korea"]
        self.assertEqual((w["state"], w["p"], w["by"], len(w["markets"])), ("steady", 0, None, 1))

    def test_a_clash_counts_for_both_sides(self):
        self.assertEqual(self.counted("India x Pakistan military clash by January 31, 2027?"), ["afpak", "southasia"])

    def test_nato_and_russia_count_for_the_eastern_flank(self):
        self.assertEqual(self.counted("NATO x Russia military clash by January 31, 2027?"), ["europe_east"])

    def test_an_attack_on_a_country_with_no_theatre_moves_none(self):
        self.assertEqual(self.counted("Ukraine strikes Moscow, Russia by January 31, 2027?"), [])

    def test_the_record_names_the_rule_and_the_bet_that_counts(self):
        ws = W.join(self.CORES, {"iran": {"p": .02, "last4": 0}}, self.read(("Iran strikes Israel by January 31, 2027?", .4)))
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "warning.csv")
            W.append(ws, "2026-12-23", W.version(), p)
            rows = {r["theatre"]: r for r in W.rows(p)}
        self.assertTrue(rows["israel"]["model"].endswith("-bets2"))
        self.assertEqual((rows["israel"]["market"], rows["iran"]["market"], rows["iran"]["markets"]), ("Iran attacks Israel", "", ""))


class States(unittest.TestCase):
    def test_the_lines(self):
        self.assertEqual([W.state(p, False) for p in (0, .049, .05, .149, .15, .9)], ["steady", "steady", "watch", "watch", "warning", "warning"])
        self.assertEqual(W.state(0.0, True), "flaring")

    def test_the_stronger_sign_alone_sets_the_state(self):
        w = W.join(CORES, {"iran": {"p": .14, "last4": 3}, "yemen": {"p": 0.0, "flaring": True, "last4": 90}}, {"iran": [{"p": .10, "what": "the US attacks Iran"}]})
        self.assertEqual((w["iran"]["state"], w["iran"]["p"], w["iran"]["by"]), ("watch", .14, "attacks"))     # never added up past the line
        self.assertEqual(w["yemen"]["state"], "flaring")
        self.assertNotIn("taiwan", w)
        self.assertEqual(w["yemen"]["markets"], [])

    def test_a_theatre_just_attacked_is_never_steady(self):
        hit = {t: {"what": "the US attacked Iran", "day": "2026-12-20", "url": ""} for t in ("iran", "yemen", "taiwan", "israel")}
        w = W.join(CORES, {"iran": {"p": .01, "last4": 3}, "yemen": {"p": 0.0, "flaring": True, "last4": 90}, "horn": {"p": .01, "last4": 3}}, {"israel": [{"p": .3, "what": "x"}]}, hit)
        self.assertEqual({t: (v["state"], v["by"]) for t, v in w.items()},
                         {"iran": ("watch", "hit"), "yemen": ("flaring", None), "taiwan": ("watch", "hit"), "israel": ("warning", "markets"), "horn": ("steady", None)})
        self.assertEqual(contract.warning_row(w["iran"])["what"], "the US attacked Iran")
        self.assertNotIn("hit", w["horn"])

    def test_a_jump_to_a_few_attacks_is_watch(self):
        w = W.join(CORES, {"iran": {"p": 0.0, "flaring": True, "last4": 6}, "yemen": {"p": 0.0, "flaring": True, "last4": 10}}, {})
        self.assertEqual({t: (v["state"], v["by"]) for t, v in w.items()}, {"iran": ("watch", "few"), "yemen": ("flaring", None)})
        c = F.Counts([0.0] * 100 + [6.0, 0.0])
        self.assertEqual([W.fresh(c, 102), W.fresh(F.Counts([0.0] * 100 + [6.0, 4.0]), 102), W.fresh(F.Counts([0.0] * 102), 102)], [(False, True), (True, False), (False, False)])

    def test_the_level_follows_the_warning(self):
        res = {"theatres": {t: {"theatre": t, "level": "Critical", "score": 10, "zc": 0.0, "rollup": .4} for t in ("iran", "yemen")}}
        W.apply(res, {"iran": {"state": "warning", "p": .2}, "yemen": {"state": "steady", "p": .01}}, [("r", "R", ["iran", "yemen"])])
        self.assertEqual([(v["level"], v["own_level"], v["level_from"], v["rollup"]) for v in res["theatres"].values()],
                         [("Elevated", "Critical", "warning", None), ("Normal", "Critical", "warning", None)])

    def test_newer_counts_from_the_private_collector_win(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "acled.json")
            with open(p, "w") as f:
                json.dump({"to": "2026-12-13", "theatres": {"iran": {"p": .2, "last4": 9, "usual4": 4}, "nowhere": {"p": .5}}}, f)
            self.assertEqual(W.sent(CORES, DAY, p), {"iran": {"p": .2, "last4": 9, "usual4": 4, "to": "2026-12-13", "source": "ACLED"}})
            self.assertEqual(W.sent(CORES, DAY + dt.timedelta(days=90), p), {})      # too old to say anything


class WarningRecord(unittest.TestCase):
    def test_one_row_a_theatre_a_day_chained(self):
        ws = demo.warnings(CORES, DAY)
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "theatre", "warning.csv")
            self.assertEqual(W.append(ws, "2026-12-22", "v", p), len(ws))
            self.assertEqual(W.append(ws, "2026-12-22", "v", p), 0)
            self.assertEqual(W.append(ws, "2026-12-23", "v", p), len(ws))
            self.assertTrue(W.chain_ok(p))
            self.assertEqual(W.since(ws, "2026-12-24", p)["iran"]["since"], "2026-12-22")
            with open(p) as f:
                s = f.read()
            with open(p, "w") as f:
                f.write(s.replace(",0.31,", ",0.32,", 1))
            self.assertFalse(W.chain_ok(p))


class Page(unittest.TestCase):
    def test_every_theatre_has_a_level_and_words(self):
        self.assertEqual(set(W.LEVEL), set(W.STATES))
        self.assertEqual(set(W.WORD), set(W.LEVEL.values()))
        self.assertEqual(set(P.WARNING_WORD) | {"Watch"}, set(W.WORD))
        self.assertTrue(all(P.WARNING_WORD.get(k, k) == v for k, v in W.WORD.items()))

    def test_the_headline_names_them(self):
        ws = {"iran": {"state": "warning", "p": .3}, "yemen": {"state": "flaring", "p": 0.0}, "israel": {"state": "steady", "p": 0.0}}
        self.assertEqual(share.warnings_say({"warnings": ws}), "Yemen is flaring up. A warning is on for Iran.")
        self.assertEqual(share.warnings_say({"warnings": {"iran": ws["israel"]}}), "No theatre has a warning on.")
        self.assertEqual(lead.theatre_headline("Iran", "Elevated", 0, warning=True).split(".")[0], "Iran has a warning on for the next four weeks")

    def test_the_theatres_without_a_history_are_on_the_board(self):
        cores = {t: m["core"] for t, m in TH.load()["theatres"].items()}
        rows = contract.newer({"warnings": demo.warnings(cores, DAY), "theatres": {}})
        self.assertEqual({r["id"] for r in rows}, {t for t, m in TH.load()["theatres"].items() if m.get("status")})
        self.assertTrue(all(r["region"] and r["center"] and r["levelFrom"] == "warning" and r["warning"]["record"] for r in rows))

    def test_a_theatre_without_a_history_has_a_file_like_every_other(self):
        """Its page had one tab and a bare list of countries, because it had no file (makeover step 4)."""
        cores = {t: m["core"] for t, m in TH.load()["theatres"].items()}
        index = [{"id": c.lower(), "name": c, "level": "Watch", "score": 40, "now": None} for c in ("MLI", "BFA", "NER", "MMR")]
        data = {"warnings": demo.warnings(cores, DAY), "theatres": {}, "generated": f"{DAY} 00:00 UTC", "country_index": index,
                "regions": [{"id": "africa_r", "name": "Africa", "kids": []}]}
        files = {r["id"]: contract.newer_theatre(data, r) for r in contract.newer(data)}
        self.assertEqual([contract.validate(f) for f in files.values()], [[]] * 8)
        sahel = files["sahel"]
        self.assertEqual((sahel["region"], sahel["newer"], sahel["status"]), ("Africa", True, "provisional"))
        self.assertEqual({m["id"] for m in sahel["members"] if m["role"] == "core"}, {"mli", "bfa", "ner"})
        self.assertTrue(sahel["warning"]["record"])
        self.assertEqual((files["myanmar"]["country"], sahel.get("country")), ("mmr", None))

    def test_the_switch_is_not_news(self):
        with mock.patch.multiple(P.C, THEATRE_WARNING=True, THEATRE_WARNING_SINCE="2026-12-22"):
            self.assertTrue(P._warning_quiet(("theatre", "iran"), "2026-12-23"))
            self.assertFalse(P._warning_quiet(("theatre", "iran"), "2026-12-24"))
            self.assertFalse(P._warning_quiet(("country", "irn"), "2026-12-22"))
        self.assertEqual(P._words("Iran", "level", "Normal", "Critical", True)[0], "Iran's early warning moved from Steady to Flaring up.")
        self.assertEqual(P._words("Iran", "level", "Normal", "Critical")[0], "Iran's standing danger moved from Steady to Critical.")


if __name__ == "__main__":
    unittest.main()
