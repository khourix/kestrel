"""Lead sentences (lead.py, KESTREL_SPEC.md sections 6.6 and 12.2): one case per template row, never past 160 characters,
and the app's name from brand.NAME. Run with test_warwatch.py."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import brand  # noqa: E402
import lead  # noqa: E402
import share  # noqa: E402

FIRE, GPS, NEWS = ("Fire detections", 2.6), ("Aircraft with bad GPS", 3.4), ("Material conflict in the news", 0.4)
BANNED = re.compile(r"\b(peace|safe|calm|predicts?|will)\b|[!?]", re.I)


class CountryLead(unittest.TestCase):
    def test_not_enough_to_read(self):
        self.assertEqual(lead.country("Tuvalu", False, have=["information"]),
                         f"Tuvalu: not enough to read yet. {brand.NAME} watches only the news here.")
        self.assertEqual(lead.country("Nauru", False), f"Nauru: not enough to read yet. {brand.NAME} has no live signal here.")

    def test_hand_now_line(self):
        hand = {"tier": "strikes", "line": "Israeli strikes under way", "by": "hand"}
        self.assertEqual(lead.country("Lebanon", True, shown=True, level="Watch", now=hand),
                         "Lebanon: Israeli strikes under way. Its signals read Watch.")
        self.assertEqual(lead.country("Lebanon", True, now=hand, signals=[NEWS]),
                         "Lebanon: Israeli strikes under way. Its signals are near their usual.")   # scored, nothing at z 2
        self.assertEqual(lead.country("Lebanon", True, now=hand, signals=[FIRE, GPS, NEWS]),
                         "Lebanon: Israeli strikes under way. Aircraft with bad GPS and fire detections are furthest above their usual.")
        self.assertEqual(lead.country("Ukraine", True, now={"tier": "war", "line": "War under way", "by": "hand"}, signals=[NEWS]),
                         "Ukraine: war under way. Its signals are near their usual.")

    def test_rule_now_with_a_level_at_watch_or_above(self):
        self.assertEqual(lead.country("Sudan", True, shown=True, level="Elevated", now={"tier": "war", "by": "rule"}, signals=[FIRE, NEWS]),
                         "Sudan, at war: its signals read Elevated, led by fire detections and material conflict in the news.")

    def test_rule_now_reading_shown_steady(self):
        self.assertEqual(lead.country("Myanmar", True, shown=True, level="Normal", now={"tier": "war", "by": "rule"}),
                         "Myanmar, at war: its signals are near their usual.")

    def test_rule_now_reading_not_shown(self):
        self.assertEqual(lead.country("Sudan", True, signals=[("Fire detections", 4.1)], now={"tier": "war", "by": "rule"}),
                         "Sudan, at war: fire detections are furthest above their usual.")
        self.assertEqual(lead.country("Myanmar", True, level="Critical", now={"tier": "tension", "by": "rule"}, signals=[NEWS]),
                         "Myanmar, under tension: its signals are near their usual.")   # a level not shown is never said

    def test_nothing_scored_yet(self):
        have = ["information", "geospatial"]
        self.assertEqual(lead.country("Sudan", True, have=have, now={"tier": "war", "by": "rule"}),
                         f"Sudan, at war: {brand.NAME} watches the news and physical signals here.")
        self.assertEqual(lead.country("Lebanon", True, have=have, now={"tier": "strikes", "line": "Israeli strikes under way", "by": "hand"}),
                         f"Lebanon: Israeli strikes under way. {brand.NAME} watches the news and physical signals here.")
        self.assertEqual(lead.country("Iraq", True, have=have + ["logistics"], signals=[("Fire detections", None)]),
                         f"Iraq: {brand.NAME} watches the news, physical signals and logistics here.")
        self.assertEqual(lead.country("Iraq", True), f"Iraq: {brand.NAME} has no live signal here.")
        self.assertEqual(lead.country("Chad", True, sees="poor"), f"Chad: {brand.NAME} has no live signal here.")   # said once, not twice
        for out in (lead.country("Iraq", True, have=have), lead.country("Sudan", True, have=have, now={"tier": "war", "by": "rule"})):
            self.assertNotIn("usual", out)    # never "near their usual" without a score

    def test_no_now_level_shown(self):
        self.assertEqual(lead.country("Iraq", True, shown=True, level="Watch", signals=[FIRE, GPS]),
                         "Iraq reads Watch: aircraft with bad GPS and fire detections are above their usual.")
        self.assertEqual(lead.country("Iraq", True, shown=True, level="Watch", signals=[FIRE, NEWS]),
                         "Iraq reads Watch: fire detections are above their usual.")
        self.assertEqual(lead.country("Iraq", True, shown=True, level="Watch", signals=[("Web traffic", 2.2), NEWS]),
                         "Iraq reads Watch: web traffic is above its usual.")
        self.assertEqual(lead.country("Portugal", True, shown=True, level="Normal", signals=[FIRE]),
                         "Portugal reads Steady: its signals are near their usual.")

    def test_no_now_reading_not_shown(self):
        self.assertEqual(lead.country("Iraq", True, signals=[FIRE, GPS]),
                         "Iraq: aircraft with bad GPS and fire detections are furthest above their usual.")
        self.assertEqual(lead.country("Iraq", True, signals=[NEWS, ("Port calls", None)]), "Iraq: its signals are near their usual.")
        self.assertNotIn("usual", lead.country("Iraq", True, have=["information"], signals=[("Port calls", None)]))

    def test_added_sentences_in_order_while_they_fit(self):
        tw = {"short": "Tankers forward", "date": "2026-12-12"}
        self.assertEqual(lead.country("Iraq", True, signals=[NEWS], tripwire=tw, sees="poor"),
                         f"Iraq: its signals are near their usual. Tankers forward since 12 Dec. {brand.NAME} sees little here.")
        long_name = "The United Kingdom of Great Britain and Northern Ireland, with its overseas territories"
        out = lead.country(long_name, True, signals=[FIRE, GPS], tripwire=tw, sees="poor")
        self.assertLessEqual(len(out), lead.MAX)
        self.assertTrue(out.startswith(long_name))

    def test_never_past_160_and_never_a_banned_word(self):
        names = ["Iraq", "Saint Vincent and the Grenadines", "Democratic Republic of the Congo", "X" * 150]
        hands = [None, {"tier": "war", "line": "A very long hand line about fighting that goes on and on across several provinces and borders", "by": "hand"},
                 {"tier": "strikes", "by": "rule"}]
        for n in names:
            for enough in (True, False):
                for shown, level in ((False, None), (True, "Normal"), (True, "Critical")):
                    for now in hands:
                        out = lead.country(n, enough, have=["information"], shown=shown, level=level, now=now, signals=[FIRE, GPS],
                                           tripwire={"short": "Strike waves", "date": "2026-12-01"}, sees="poor")
                        self.assertLessEqual(len(out), lead.MAX, out)
                        self.assertTrue(out.startswith(n[:20]), out)
                        self.assertIsNone(BANNED.search(out.replace(n, "")), out)

    def test_the_app_name_comes_from_brand(self):
        old = brand.NAME
        try:
            brand.NAME = "Kestrel"
            self.assertIn("Kestrel watches only the news here", lead.country("Tuvalu", False, have=["information"]))
        finally:
            brand.NAME = old

    def test_the_app_side_constant_agrees(self):
        here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(here, "web", "src", "data", "brand.ts"), encoding="utf-8") as f:
            ts = f.read()
        self.assertIn(f"export const NAME = '{brand.NAME}'", ts)
        self.assertIn(f"export const DESCRIPTION = '{brand.DESCRIPTION}'", ts)


    def test_plural_labels(self):
        import countrysignals as CS
        one = {"Web traffic", "Network traffic", "Electricity demand", "Material conflict in the news", "Nitrogen dioxide in the air",
               "Material conflict in other-language news"}
        for m, row in CS.METRICS.items():
            self.assertEqual(lead.plural(row[1]), row[1] not in one, row[1])


class Warned(unittest.TestCase):
    """The first card of a theatre's page: one sentence or two on why its early warning stands where it does."""

    def why(self, state, by, now=None, p=.03, markets=(), hit=None, **attacks):
        return lead.warned_why({"state": state, "by": by, "p": p, "attacks": attacks or None, "markets": list(markets), "hit": hit}, now)

    def test_a_jump_says_its_week_and_never_a_chance(self):
        self.assertEqual(self.why("flaring", "attacks", "war", .62, last4=1899, usual4=221, jump="2026-11-07"),
                         "Attacks jumped in the week of 7 Nov. 1,899 attacks in the last four weeks counted, against a usual 221.")

    def test_a_bet_names_the_attack(self):
        self.assertEqual(self.why("warning", "markets", p=.214, markets=[{"what": "the US attacks Iran"}], last4=10, usual4=9),
                         "Betting markets give a 21% chance that the US attacks Iran within four weeks.")

    def test_a_pattern_above_the_count_says_so(self):
        self.assertEqual(self.why("watch", "attacks", p=.09, last4=100, usual4=210),
                         "The pattern of weekly attacks gives a 9% chance of a jump within four weeks, although the count itself is below usual: 100 against 210.")
        self.assertEqual(self.why("watch", "attacks", p=.09, last4=12, usual4=0),
                         "The pattern of weekly attacks gives a 9% chance of a jump within four weeks. 12 attacks in the last four weeks counted, where none is usual.")

    def test_watch_without_a_sign_ahead(self):
        self.assertEqual(self.why("watch", "hit", hit={"what": "the US attacked Iran", "day": "2026-12-20"}),
                         "The US attacked Iran around 20 Dec, which keeps it on Watch for four weeks. Neither attack counts nor betting markets point to more.")
        self.assertEqual(self.why("watch", "few", jump="2026-11-28", last4=6, usual4=1),
                         "Attacks jumped in the week of 28 Nov, but they are few: 6 attacks in four weeks, against a usual 1.")

    def test_steady_is_not_calm(self):
        self.assertEqual(self.why("steady", None, "war", last4=226, usual4=212), "War is under way. No sign of a jump: 226 attacks in four weeks, close to the usual 212.")
        self.assertEqual(self.why("steady", None, last4=1, usual4=4), "Little fighting. No sign of a jump: 1 attack in four weeks, below the usual 4.")
        self.assertEqual(self.why("steady", None, last4=0, usual4=0), "No fighting. No attacks counted in the last four weeks, which is usual.")
        self.assertEqual(self.why("steady", None), "No fighting. No attacks are counted here, and no betting market points to one.")


class OtherLeads(unittest.TestCase):
    def test_theatre_moved_unchanged_with_the_hand_line_in_front(self):
        self.assertEqual(lead.theatre_headline("Iran", "Normal", 0), share.theatre_headline("Iran", "Normal", 0))
        self.assertEqual(lead.theatre("Iran", "Normal", 0), "Iran reads steady. No tripwires fired this week.")
        self.assertEqual(lead.theatre("Ukraine", "Watch", 1, "War under way"),
                         "Ukraine: war under way. Ukraine reads watch. One tripwire fired this week.")
        self.assertEqual(lead.theatre("South Asia (India-Pakistan)", "Normal", 2, "Houthi strikes on Saudi Arabia"),
                         "South Asia: Houthi strikes on Saudi Arabia. South Asia reads steady. Two tripwires fired this week.")

    def test_lane(self):
        self.assertEqual(lead.lane("Strait of Hormuz", 3, 0.82), "Strait of Hormuz: 3 incidents in 30 days, transits at 82% of their usual.")
        self.assertEqual(lead.lane("Red Sea", 1), "Red Sea: 1 incident in 30 days.")
        self.assertEqual(lead.lane("Strait of Hormuz", 3, 0.04, (90, "2023 to 2025")),
                         "Strait of Hormuz: 3 incidents in 30 days, ships at 4% of the usual 90 a day.")
        self.assertEqual(lead.lane("Panama Canal", transits=1.04), "Panama Canal: transits at 104% of their usual.")
        self.assertEqual(lead.lane("Caribbean Sea"), f"Caribbean Sea: {brand.NAME} has no live signal for it yet.")

    def test_site(self):
        self.assertEqual(lead.site("Al Udeid Air Base", "Qatar", "2026-12-12", "fewer"),
                         "Al Udeid Air Base, Qatar: the last radar pass, on 12 Dec, read fewer aircraft than usual.")
        self.assertEqual(lead.site("Tartus", "Syria", "2026-12-03", "usual", port=True),
                         "Tartus, Syria: the last radar pass, on 3 Dec, read about the usual number of ships.")
        self.assertEqual(lead.site("Somewhere", None, None, None), "Somewhere: no radar pass has been read here yet.")
        self.assertEqual(lead.site("NSA Bahrain", "Bahrain", "2026-12-10", "changed", port=True),
                         "NSA Bahrain, Bahrain: the last radar pass, on 10 Dec, differed from usual; the next pass will confirm it or not.")
        self.assertEqual(lead.site("Diego Garcia", None, "2026-12-10", "optical"),
                         f"Diego Garcia: no radar covers it, so {brand.NAME} reads optical images only.")


if __name__ == "__main__":
    unittest.main()
