"""theatrelife.py: theatres that confirm, open, close and take parties by written rules (docs/ROLLUP_PLAN.md)."""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import theatrelife as TL  # noqa: E402

TODAY = "2026-12-21"


def days(n, today=TODAY):
    t = dt.date.fromisoformat(today)
    return [(t - dt.timedelta(days=k)).isoformat() for k in range(n)]


def base():
    return {"theatres": {
        "ukraine": {"core": ["UKR"], "party": ["RUS"], "spillover": [], "lanes": []},
        "horn": {"name": "Horn", "core": ["ETH"], "party": ["ERI"], "spillover": [], "lanes": [], "status": "provisional",
                 "opened": "2026-11-01"},
    }, "lanes": {}}


NAMES = {"NER": "Niger", "ETH": "Ethiopia", "UKR": "Ukraine", "SRB": "Serbia", "SDN": "Sudan", "TCD": "Chad"}
WAR = {"deaths_state_12m": 300}
TCD_LINK = {"NER": {"states": [], "groups": {"TCD": ["JAS"]}}, "TCD": {"states": [], "groups": {"NER": ["JAS"]}}}


class Rules(unittest.TestCase):
    def test_confirms_after_thirty_days_when_seen(self):
        ch = TL.step(TODAY, base(), {}, {}, {"ETH": "fair"}, NAMES)
        self.assertEqual([(c["theatre"], c["change"]) for c in ch], [("horn", "confirmed")])

    def test_waits_while_a_core_member_is_poorly_seen(self):
        self.assertEqual(TL.step(TODAY, base(), {}, {}, {"ETH": "poor"}, NAMES), [])

    def test_waits_before_thirty_days(self):
        d = base()
        d["theatres"]["horn"]["opened"] = "2026-12-10"
        self.assertEqual(TL.step(TODAY, d, {}, {}, {"ETH": "good"}, NAMES), [])

    def test_never_touches_a_watched_theatre(self):
        lv = {"UKR": {x: "Watch" for x in days(70)}}
        ch = TL.step(TODAY, base(), lv, {}, {}, NAMES, parties={"UKR": ["BLR"]})
        self.assertFalse([c for c in ch if c["theatre"] == "ukraine"])

    def test_opens_on_seven_of_ten_days_with_fighting(self):
        lv = {"NER": {x: ("Elevated" if k < 7 else "Normal") for k, x in enumerate(days(10))}}
        ch = TL.step(TODAY, base(), lv, {"NER": WAR}, {}, NAMES, links=TCD_LINK)
        self.assertEqual(ch[0]["change"], "opened")
        self.assertEqual((ch[0]["theatre"], ch[0]["core"]), ("niger_and_chad", ["NER", "TCD"]))
        self.assertIn("JAS fights in each", ch[0]["why"])

    def test_fighting_inside_one_country_opens_nothing(self):
        """Haiti's gangs or Mexico's cartels: a level and a page of its own, but no theatre (21 December 2026)."""
        lv = {"NER": {x: "Critical" for x in days(10)}}
        for links in (None, {}, {"SRB": {"states": ["USA"], "groups": {}}}):
            self.assertEqual(TL.step(TODAY, base(), lv, {"NER": WAR}, {}, NAMES, links=links), [])

    def test_a_group_shared_with_an_open_theatre_opens_nothing(self):
        lv = {"NER": {x: "Critical" for x in days(10)}}
        links = {"NER": {"states": [], "groups": {"ETH": ["Some group"], "TCD": ["JAS"]}}}
        self.assertEqual(TL.step(TODAY, base(), lv, {"NER": WAR}, {}, NAMES, links=links), [])

    def test_a_foreign_government_makes_it_a_theatre(self):
        lv = {"NER": {x: "Critical" for x in days(10)}}
        ch = TL.step(TODAY, base(), lv, {"NER": WAR}, {}, NAMES, links={"NER": {"states": ["SDN"], "groups": {}}})
        self.assertEqual([(c["theatre"], c["core"], c["party"]) for c in ch], [("niger", ["NER"], ["SDN"])])

    def test_no_fighting_no_theatre(self):
        lv = {"SRB": {x: "Elevated" for x in days(10)}}
        self.assertEqual(TL.step(TODAY, base(), lv, {"SRB": {"acled_violence": 12, "acled_usual": 9}}, {}, NAMES), [])

    def test_acled_above_twice_usual_is_fighting(self):
        self.assertTrue(TL.fighting({"acled_violence": 30, "acled_usual": 10}))
        self.assertFalse(TL.fighting({"acled_violence": 8, "acled_usual": 1}))

    def test_six_days_is_not_enough(self):
        lv = {"NER": {x: ("Watch" if k < 6 else "Normal") for k, x in enumerate(days(10))}}
        self.assertEqual(TL.step(TODAY, base(), lv, {"NER": WAR}, {}, NAMES, links=TCD_LINK), [])

    def test_a_party_does_not_open_its_own(self):
        lv = {"ERI": {x: "Critical" for x in days(10)}}
        self.assertEqual(TL.step(TODAY, base(), lv, {"ERI": WAR}, {}, NAMES), [])

    def test_hand_closed_never_reopens(self):
        raw = base()
        raw["theatres"]["niger"] = {"core": ["NER"], "party": [], "spillover": [], "lanes": [], "status": "closed", "hand": True}
        d = TL.apply(raw, [])
        lv = {"NER": {x: "Critical" for x in days(10)}}
        self.assertNotIn("niger", d["theatres"])
        links = {"NER": {"states": ["SDN"], "groups": {}}}
        self.assertEqual(TL.step(TODAY, d, lv, {"NER": WAR}, {}, NAMES, raw=raw, links=links), [])

    def test_closes_after_sixty_calm_days(self):
        d = base()
        d["theatres"]["niger"] = {"name": "Niger", "core": ["NER"], "party": [], "spillover": [], "lanes": [],
                                  "status": "emerging", "opened": "2026-09-01", "auto": True}
        lv = {"NER": {x: "Normal" for x in days(60)}}
        ch = TL.step(TODAY, d, lv, {}, {"NER": "poor"}, NAMES)
        self.assertEqual([(c["theatre"], c["change"]) for c in ch], [("niger", "closed")])
        lv["NER"][TODAY] = "Watch"
        self.assertEqual(TL.step(TODAY, d, lv, {}, {"NER": "poor"}, NAMES), [])

    def test_monthly_parties_add_never_remove(self):
        ch = TL.step(TODAY, base(), {}, {}, {"ETH": "poor"}, NAMES, parties={"ETH": ["SDN"]})
        self.assertEqual(ch[0]["change"], "members")
        self.assertEqual(ch[0]["party"], ["ERI", "SDN"])


class LifeRecord(unittest.TestCase):
    def test_append_apply_and_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "life.csv")
            TL.append([{"theatre": "niger", "change": "opened", "name": "Niger", "core": ["NER"], "party": ["TCD"],
                        "why": "test"}], "2026-12-20", p)
            self.assertEqual(TL.append([{"theatre": "horn", "change": "confirmed"}], "2026-12-20", p), 0)   # once a day
            TL.append([{"theatre": "horn", "change": "confirmed"}], TODAY, p)
            self.assertTrue(TL.chain_ok(p))
            d = TL.apply(base(), TL.read(p))
            self.assertEqual(d["theatres"]["niger"]["status"], "emerging")
            self.assertEqual(d["theatres"]["niger"]["party"], ["TCD"])
            self.assertEqual(d["theatres"]["horn"]["status"], "confirmed")
            with open(p) as f:
                body = f.read()
            with open(p, "w") as f:
                f.write(body.replace("TCD", "SDN"))
            self.assertFalse(TL.chain_ok(p))

    def test_hand_theatre_ignores_the_record(self):
        raw = base()
        raw["theatres"]["horn"]["hand"] = True
        rows = [{"day": TODAY, "theatre": "horn", "change": "confirmed", "name": "", "core": "", "party": "", "spillover": ""}]
        self.assertEqual(TL.apply(raw, rows)["theatres"]["horn"]["status"], "provisional")


class Parties(unittest.TestCase):
    def test_governments_that_fought_there(self):
        named = {"Ethiopia": "ETH", "Eritrea": "ERI", "Sudan": "SDN"}.get
        ev = [{"type_of_violence": 1, "date_start": "2026-10-02", "country": "Ethiopia", "side_a": "Government of Ethiopia",
               "side_b": "Government of Eritrea", "best": 40},
              {"type_of_violence": 1, "date_start": "2026-10-02", "country": "Ethiopia", "side_a": "Government of Sudan",
               "side_b": "TPLF", "best": 5},
              {"type_of_violence": 2, "date_start": "2026-10-02", "country": "Ethiopia", "side_a": "Government of Sudan",
               "side_b": "X", "best": 500}]
        self.assertEqual(TL.party_states(ev, named, TODAY), {"ETH": ["ERI"]})


    def test_links_across_a_border(self):
        named = {"Benin": "BEN", "Niger": "NER", "Kenya": "KEN", "Sri Lanka": "LKA", "Iran": "IRN", "Israel": "ISR", "Mexico": "MEX",
                 "Guatemala": "GTM", "Philippines": "PHL"}.get
        near = {"BEN": {"NER"}, "NER": {"BEN"}, "MEX": {"GTM"}, "GTM": {"MEX"}}
        e = lambda country, a, b, best, kind=1, day="2026-10-02": {"type_of_violence": kind, "date_start": day, "country": country,
                                                                   "side_a": a, "side_b": b, "best": best}
        links = TL.country_links([
            e("Benin", "Government of Benin", "JNIM", 28), e("Niger", "Government of Niger", "JNIM", 300),
            e("Sri Lanka", "Government of Iran", "Government of Israel, Government of United States of America", 104),   # neither is its own war
            e("Mexico", "XXX70", "Cartel A", 900, 2), e("Guatemala", "XXX70", "Civilians", 60, 3), e("Guatemala", "Cartel A", "XXX1", 9, 2),
            e("Philippines", "Government of Philippines", "JNIM", 90),   # the same name, not a neighbour
            e("Iran", "Government of Iran", "Government of Israel", 40), e("Kenya", "Government of Iran", "X", 90, day="2025-01-01"),
        ], named, near, TODAY)
        self.assertEqual(links, {"BEN": {"states": [], "groups": {"NER": ["JNIM"]}}, "NER": {"states": [], "groups": {"BEN": ["JNIM"]}},
                                 "IRN": {"states": ["ISR"], "groups": {}}})

    def test_the_months_check_keeps_the_links(self):
        rows = [{"iso3": "NER", "name": "Niger"}]
        with tempfile.TemporaryDirectory() as tmp:
            p, calls = os.path.join(tmp, "life.csv"), []
            fn = lambda: calls.append(1) or ({}, TCD_LINK)
            for _ in range(2):
                TL.update(TODAY, {}, {}, rows, fn, path=p, base=base())
            self.assertEqual(len(calls), 1)
            self.assertEqual(TL.links_kept(os.path.join(tmp, "links.json")), TCD_LINK)
            # a failed check keeps the last links
            TL.update("2027-01-01", {}, {}, rows, lambda: 1 / 0, path=p, base=base())
            self.assertEqual(TL.links_kept(os.path.join(tmp, "links.json")), TCD_LINK)


class LifeRollup(unittest.TestCase):
    def test_population_weighted_mean(self):
        sc, lv = TL.rollup_level(["A", "B"], {"A": 80, "B": 40}, {"A": 3, "B": 1})
        self.assertAlmostEqual(sc, 70.0)
        self.assertEqual(lv, "Elevated")
        self.assertEqual(TL.rollup_level(["A"], {"A": None}, {"A": 1}), (None, None))


    def test_most_at_risk_core_country(self):
        p, lv = TL.rollup_chance(["A", "B"], {"A": 0.02, "B": 0.12})
        self.assertAlmostEqual(p, 0.12)
        self.assertEqual(lv, "Critical")
        self.assertEqual(TL.rollup_chance(["A"], {}), (None, None))
        self.assertEqual(TL.rollup_chance(["A"], {"A": 0.005})[1], "Normal")

    def test_chance_lines(self):
        self.assertEqual([TL.chance_level(p) for p in (0.005, 0.01, 0.03, 0.2)], ["Normal", "Watch", "Elevated", "Critical"])


    def test_roll_theatres_moves_levels_regions_and_world(self):
        th = lambda name, lv, sc: {"theatre": name, "level": lv, "score": sc, "zc": 0.5}
        res = {"theatres": {"ukraine": th("ukraine", "Normal", 10.0), "horn": th("horn", "Normal", 5.0)}}
        regions = [("europe_r", "Europe", ["ukraine"]), ("africa_r", "Africa", ["horn"])]
        reg, gl = TL.roll_theatres(res, {"UKR": 0.3, "ETH": 0.005}, base(), regions)
        self.assertEqual(res["theatres"]["ukraine"]["level"], "Critical")
        self.assertEqual(res["theatres"]["ukraine"]["own_level"], "Normal")
        self.assertEqual(res["theatres"]["horn"]["level"], "Normal")
        self.assertEqual([r["level"] for r in reg], ["Critical", "Normal"])
        self.assertEqual((gl["level"], gl["lead"]), ("Critical", "europe_r"))


if __name__ == "__main__":
    unittest.main()
