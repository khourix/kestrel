"""What is already happening (countrynow.py, docs/COUNTRY_NOW_PLAN.md, KESTREL_SPEC.md section 6.3): one test per branch of
the rule, the hand word's order, a stale hand entry, the switch, and the months the counts run to. Run with test_warwatch.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import countrynow as N  # noqa: E402

TM = {"theatres": {"t_war": {"core": ["AAA"], "party": ["BBB"], "spillover": ["CCC"]},
                   "t_calm": {"core": ["DDD"], "party": [], "spillover": []}}}
CTX = {"t_war": ("War under way", "2026-12", "war")}
TODAY = "2026-12-20"


def _ucdp(**by):
    """by: iso2 -> (12-month deaths, 3-month deaths), as ucdp_sums gives them."""
    return ("2026-10", dict(by))


def _acled(iso3=None, newest=None, before=()):
    """One country's political violence events: `newest` in 2026-11, and `before` for the months before it, newest first."""
    if iso3 is None:
        return ("2026-11", {})
    months = {"2026-11": newest}
    for k, v in enumerate(before, start=1):
        months[N.add_months("2026-11", -k)] = v
    return ("2026-11", {iso3: months})


def _now(iso3, iso2, ucdp, acled=None, **kw):
    kw.setdefault("rule_on", True)
    kw.setdefault("context", CTX)
    kw.setdefault("country_context", {})
    return N.now(ucdp, acled or _acled(), iso3, iso2, TM, TODAY, **kw)


class Rule(unittest.TestCase):
    def test_war(self):
        cn = _now("EEE", "EE", _ucdp(EE=(1000, 75)))
        self.assertEqual((cn["tier"], cn["basis"], cn["by"]), ("war", "war", "rule"))
        self.assertIn("1,000 deaths", cn["line"])

    def test_a_war_that_stopped_is_not_war(self):
        cn = _now("EEE", "EE", _ucdp(EE=(5000, 74)))
        self.assertEqual((cn["tier"], cn["basis"]), ("strikes", "strikes_ucdp"))

    def test_strikes_from_ucdp(self):
        cn = _now("EEE", "EE", _ucdp(EE=(60, 25)))
        self.assertEqual((cn["tier"], cn["basis"]), ("strikes", "strikes_ucdp"))

    def test_strikes_from_acled(self):
        hot = _now("EEE", "EE", _ucdp(), _acled("EEE", 12, [4] * 12))
        self.assertEqual((hot["tier"], hot["basis"]), ("strikes", "strikes_acled"))
        self.assertEqual((hot["counts"]["acled_violence"], hot["counts"]["acled_usual"]), (12, 4))
        few = _now("EEE", "EE", _ucdp(), _acled("EEE", 9, [1] * 12))        # under 10 events
        not3 = _now("EEE", "EE", _ucdp(), _acled("EEE", 20, [7] * 12))      # under three times the usual
        self.assertIsNone(few["tier"])
        self.assertIsNone(not3["tier"])

    def test_tension_from_one_death(self):
        cn = _now("EEE", "EE", _ucdp(EE=(1, 0)))
        self.assertEqual((cn["tier"], cn["basis"]), ("tension", "tension_ucdp"))
        self.assertIn("1 death ", cn["line"])

    def test_tension_from_a_theatre_at_war(self):
        cn = _now("BBB", "BB", _ucdp())                                      # a party to t_war, no deaths of its own
        self.assertEqual((cn["tier"], cn["basis"]), ("tension", "tension_theatre"))
        self.assertIsNone(_now("CCC", "CC", _ucdp())["tier"])               # a neighbour is not
        self.assertIsNone(_now("DDD", "DD", _ucdp(), context=CTX)["tier"])  # nor a member of a theatre with no hand word

    def test_none_says_nothing(self):
        cn = _now("EEE", "EE", _ucdp())
        self.assertEqual((cn["tier"], cn["line"], cn["basis"]), (None, None, ""))


class Hand(unittest.TestCase):
    def test_a_core_member_never_takes_its_theatres_sentence(self):
        core = _now("AAA", "AA", _ucdp(AA=(0, 0)))   # docs/ROLLUP_PLAN.md: Oman read the GCC's "Houthi strikes on Saudi Arabia"
        self.assertEqual((core["tier"], core["basis"], core["by"]), ("tension", "tension_theatre", "rule"))
        self.assertNotEqual(core["line"], "War under way")
        party = _now("BBB", "BB", _ucdp(BB=(30, 26)))
        self.assertEqual((party["tier"], party["by"]), ("strikes", "rule"))

    def test_a_country_entry_wins_unless_it_is_stale(self):
        own = {"AAA": ("Ceasefire holding", "2026-11", "tension")}
        cn = _now("AAA", "AA", _ucdp(), country_context=own)
        self.assertEqual((cn["tier"], cn["line"], cn["basis"]), ("tension", "Ceasefire holding", "hand"))
        old = {"AAA": ("Ceasefire holding", "2026-09", "tension")}
        cn = _now("AAA", "AA", _ucdp(), country_context=old)
        self.assertEqual(cn["basis"], "tension_theatre")
        self.assertEqual(N.stale_hand(TODAY, old), ["AAA"])

    def test_until_the_rule_is_on_no_country_shows_a_word_but_its_own(self):
        off = dict(rule_on=False)
        self.assertIsNone(_now("AAA", "AA", _ucdp(), **off)["tier"])
        other = _now("EEE", "EE", _ucdp(EE=(2000, 300)), **off)
        self.assertEqual((other["tier"], other["line"], other["basis"]), (None, None, ""))   # basis must not give the word away
        self.assertEqual(other["counts"]["deaths_state_12m"], 2000)
        self.assertEqual(other["rule"]["tier"], "war")
        self.assertNotIn("rule", N.public(other))


class TheatreNow(unittest.TestCase):
    """A theatre's Now from its core members (docs/ROLLUP_PLAN.md, 21 December 2026)."""
    TM = {"theatres": {"two": {"core": ["AAA", "EEE"], "party": ["BBB"], "spillover": []},
                       "none": {"core": ["DDD"], "party": [], "spillover": []}}}
    NAMES = {"AAA": "Aland", "EEE": "Eden", "BBB": "Bree", "DDD": "Dale"}

    def _first(self, ucdp):
        return {i: N.now(ucdp, _acled(), i, i[:2], self.TM, TODAY, context={}, country_context={}, rule_on=True) for i in self.NAMES}

    def test_the_most_severe_member_sets_it_with_its_line(self):
        tn = N.theatre_now(self._first(_ucdp(AA=(60, 30), EE=(1200, 80))), self.TM, TODAY, self.NAMES, context={})
        line, mo, tier, iso3, by = tn["two"]
        self.assertEqual((tier, iso3, by, mo), ("war", "EEE", "members", "2026-10"))
        self.assertTrue(line.startswith("War in Eden: 1,200 deaths"), line)
        self.assertNotIn("none", tn)   # no member has a word: the theatre shows none

    def test_a_fresh_override_wins_then_lapses(self):
        first = self._first(_ucdp(EE=(1200, 80)))
        fresh = N.theatre_now(first, self.TM, TODAY, self.NAMES, context={"two": ("Ceasefire", "2026-12", "tension")})
        self.assertEqual(fresh["two"][2:], ("tension", None, "hand"))
        stale = N.theatre_now(first, self.TM, TODAY, self.NAMES, context={"two": ("Ceasefire", "2026-09", "tension")})
        self.assertEqual(stale["two"][2:], ("war", "EEE", "members"))

    def test_a_members_borrowed_word_does_not_count(self):
        first = self._first(_ucdp())
        first["AAA"] = dict(first["AAA"], tier="tension", basis="tension_theatre")
        self.assertNotIn("two", N.theatre_now(first, self.TM, TODAY, self.NAMES, context={}))


class OnePage(unittest.TestCase):
    """A theatre and the country of its name share a page, so they say one Now (theatres.pairs, makeover step 4)."""
    RULE = {"line": "UCDP counted 3,831 deaths", "month": "2026-10", "tier": "war", "by": "rule", "basis": "war", "as_of": "2026-10", "counts": {}}

    def _one(self, theatre, country):
        nows, tn = {"IRN": dict(self.RULE, **country)}, {"iran": theatre} if theatre else {}
        N.one_page(nows, tn, "iran", "IRN")
        return nows["IRN"], tn.get("iran")

    def test_the_country_takes_the_theatres_hand_word(self):
        cn, t = self._one(("Strikes at sea", "2026-12", "strikes", None, "hand"), {})
        self.assertEqual((cn["tier"], cn["line"], cn["month"], cn["by"], cn["basis"], cn["theatre"]),
                         ("strikes", "Strikes at sea", "2026-12", "hand", "hand_theatre", "iran"))
        self.assertNotIn("as_of", cn)
        self.assertEqual(t[2], "strikes")

    def test_a_word_from_another_member_is_shared_and_names_it(self):
        cn, _ = self._one(("War in Palestine: 2,000 deaths", "2026-10", "war", "PSE", "members"), {"tier": "tension"})
        self.assertEqual((cn["tier"], cn["line"], cn["by"], cn["basis"]), ("war", "War in Palestine: 2,000 deaths", "rule", "theatre_member"))

    def test_the_countrys_own_word_keeps_its_own_line(self):
        cn, _ = self._one(("War in Iran: 3,831 deaths", "2026-10", "war", "IRN", "members"), {})
        self.assertEqual((cn["line"], cn["basis"]), (self.RULE["line"], "war"))

    def test_a_theatre_with_none_takes_its_countrys(self):
        cn, t = self._one(None, {"tier": "tension", "basis": "tension_theatre", "line": "A party to Israel"})
        self.assertEqual(t, ("A party to Israel", "2026-10", "tension", "IRN", "members"))
        self.assertEqual(cn["basis"], "tension_theatre")

    def test_every_basis_is_in_the_contract(self):
        import contract
        basis = contract.load_schema("country")["properties"]["now"]["properties"]["basis"]["enum"]
        self.assertTrue({"hand_theatre", "theatre_member"} <= set(basis))


class InTheFile(unittest.TestCase):
    def test_a_core_members_lead_opens_with_its_own_word(self):
        import contract
        tm = {"theatres": {"ukraine": {"core": ["UKR"], "party": [], "spillover": [], "lanes": []}}, "lanes": {}}
        cn = N.public(N.now(_ucdp(UA=(5000, 900)), _acled(), "UKR", "UA", tm, TODAY, context={"ukraine": ("War under way", "2026-12", "war")},
                            country_context={}, rule_on=True))
        live = [{"id": "news_conflict", "day": TODAY, "latest": 40.0}, {"id": "fires", "day": TODAY, "latest": 9.0}]   # two live domains
        page = {"iso3": "UKR", "name": "Ukraine", "signals": live}
        ex = contract.country_extras(page, "good", TODAY, "2026-12-20 00:00 UTC", tm, (), None, cn)
        self.assertTrue(ex["lead"].startswith("Ukraine, at war"), ex["lead"])
        self.assertEqual(ex["now"]["tier"], "war")


class Months(unittest.TestCase):
    def test_ucdp_month_is_the_newest_month_read_whole(self):
        days = [f"2026-10-{d:02d}" for d in range(1, 32)] + [f"2026-11-{d:02d}" for d in range(1, 20)]
        self.assertEqual(N.ucdp_month(days), "2026-10")
        self.assertIsNone(N.ucdp_month(days[1:31]))

    def test_sums_run_12_and_3_months_to_the_newest(self):
        by = {"EE": {"2025-10-31": 100, "2025-11-01": 1, "2026-08-01": 2, "2026-10-31": 3, "2026-11-01": 50}}
        self.assertEqual(N.ucdp_sums(by, "2026-10")["EE"], (6, 5))

    def test_acled_newest_is_the_month_before_today(self):
        rec = {"2026-11": {("EEE", "political_violence"): (5, 0)}, "2026-12": {("EEE", "political_violence"): (1, 0)}}
        self.assertEqual(N.acled_months(rec, TODAY), ("2026-11", {"EEE": {"2026-11": 5}}))

    def test_late_ucdp_says_as_of(self):
        cn = N.now(("2026-08", {}), _acled(), "EEE", "EE", TM, TODAY, context=CTX, country_context={}, rule_on=True)
        self.assertEqual(cn["as_of"], "2026-08")
        self.assertNotIn("as_of", _now("EEE", "EE", _ucdp()))


if __name__ == "__main__":
    unittest.main()
