"""Phase 5b: theatres as provisional or watched (theatres.py), the step 2 sums (theatresums.py), the theatre routes' live side
(theatremodel.py) and, where numpy and scipy are installed, the fit's arrays (validate_theatres.py) against the same rules. Run with
test_warwatch.py. The rules are docs/THEATRE_ROUTES_PLAN.md."""
import datetime as dt
import math
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stats  # noqa: E402
import theatremodel as TM  # noqa: E402
import theatres as T  # noqa: E402
import theatresums as TS  # noqa: E402

D0 = dt.date(2024, 1, 1)


def _day(k):
    return (D0 + dt.timedelta(days=k)).isoformat()


def _have(*mods):
    try:
        for m in mods:
            __import__(m)
        return True
    except ImportError:
        return False


class TheatreListTest(unittest.TestCase):
    def test_the_seventeen_are_watched_since_2018_and_the_eight_only_since_they_opened(self):
        d = T.load()
        self.assertEqual(len(T.watched(d)), 17)
        prov = [t for t in d["theatres"] if t not in T.watched(d)]
        self.assertEqual(sorted(prov), sorted(["horn", "lake_chad", "sahel", "car", "mozambique", "myanmar", "afpak", "thai_cambodia"]))
        self.assertEqual(T.watched_from("iran", d), dt.date(2018, 1, 1))
        for t in prov:
            self.assertEqual(T.watched_from(t, d), dt.date.fromisoformat(d["theatres"][t]["opened"]))
            self.assertTrue(d["theatres"][t]["name"])
        self.assertEqual(T.problems(d), [])

    def test_the_codebook_still_watches_the_same_48_countries(self):
        d = T.load()
        self.assertEqual(len({c for t in T.watched(d) for c in T.members(t, d=d)}), 48)
        self.assertNotIn("ETH", {c for t in T.watched(d) for c in T.members(t, d=d)})


class SumsTest(unittest.TestCase):
    def test_every_family_of_the_country_model_has_one_rule(self):
        fams = ["news_conflict", "news_preforce", "tr_conflict", "tr_preforce", "fires", "air_mil", "air_badgps", "net_blocked",
                "airspace_warn", "news_headlines", "sea_incidents", "wiki_en", "wiki_local", "air_aircraft", "net_bgp", "net_ping",
                "web_traffic", "net_flows", "port_calls", "lights", "power_mean"]
        self.assertEqual(sorted(TS.SUM + tuple(TS.POOL) + TS.STRONGEST), sorted(fams))

    def test_a_member_counts_only_with_a_reading_in_the_450_days_up_to_the_cut(self):
        cut = _day(1000)
        series = {"A": {_day(1000 - 449): 1.0}, "B": {_day(1000 - 450): 1.0}, "C": {_day(1001): 1.0}}
        self.assertEqual(TS.counting(series, cut), ["A"])

    def test_a_sum_leaves_out_a_day_a_counting_member_missed_so_a_gap_never_reads_as_a_fall(self):
        a = {_day(k): 10.0 for k in range(10)}
        b = {_day(k): 5.0 for k in range(10) if k != 4}
        old = {_day(-600): 99.0}                     # no reading in the lookback: does not count, and does not block days
        s = TS.summed({"A": a, "B": b, "O": old}, _day(8))
        self.assertEqual(sorted(s), [_day(k) for k in range(9) if k != 4])
        self.assertEqual(s[_day(3)], 15.0)

    def test_shares_pool_over_their_denominators_from_the_minimum(self):
        shares = {"A": {_day(0): 50.0, _day(1): 10.0}, "B": {_day(0): 0.0}}
        dens = {"A": {_day(0): 30.0, _day(1): 15.0}, "B": {_day(0): 90.0}}
        s = TS.pooled(shares, dens, 20.0, _day(1))
        self.assertAlmostEqual(s[_day(0)], 100.0 * 15 / 120)
        self.assertNotIn(_day(1), s)                 # 15 aircraft: under the minimum


def _model(choice="blend"):
    th_b = {"intercept": -2.0, "offset": {"iran": 0.5}, "hist": [0.1, 0.2, -1.0], "w": {"news_preforce": 1.0, "fires": 0.5}}
    th_a = {"a0": -1.5, "a": {"iran": 0.2}, "b": 0.5}
    return {"version": "t", "choice": choice, "bands": [0.05, 0.10, 0.25], "levels": ["Normal", "Watch", "Elevated", "Critical"],
            "chance_weights": {"core": 1.0, "spillover": 0.5, "party": 0.0}, "base": {"iran": 0.2}, "pooled_base": 0.1,
            "shrink": {"A": {"gamma": 1.0, "phi": 0.0}, "B": {"gamma": 1.0, "phi": 0.0}},
            "B": {"theta": th_b, "boot": [th_b, dict(th_b, intercept=-2.2)]}, "A": {"theta": th_a, "boot": [th_a, dict(th_a, a0=-1.7)]}}


class LiveModelTest(unittest.TestCase):
    def test_history_counts_events_before_the_day_in_one_and_three_years(self):
        h = TM.history(["2026-01-10", "2025-03-01", "2024-06-01", "2023-06-01", "2026-12-19"], dt.date(2026, 12, 18))
        self.assertAlmostEqual(h[0], 1 / 3)
        self.assertAlmostEqual(h[1], 3 / 5)
        self.assertAlmostEqual(h[2], math.log1p((dt.date(2026, 12, 18) - dt.date(2026, 1, 10)).days) / math.log1p(3650))
        self.assertEqual(TM.history([], dt.date(2026, 12, 18))[2], 1.0)

    def test_the_routes_add_up_in_log_odds_and_the_blend_is_their_mean(self):
        m = _model()
        mem = [("IRN", "core"), ("IRQ", "spillover"), ("USA", "party")]
        chance = {"IRN": 0.3, "IRQ": 0.2, "USA": 0.9}
        v = TM.predict(m, "iran", [0, 0, 1], {"news_preforce": 5.0}, mem, chance, {"IRN": 0.1, "IRQ": 0.1})
        zb = -2.0 + 0.5 - 1.0 + 1.0
        raw = 1 - (1 - 0.3) * (1 - 0.5 * 0.2)       # the party weighs 0
        za = -1.5 + 0.2 + 0.5 * TM.logit(raw)
        self.assertAlmostEqual(v["p_b"], TM.sigmoid(zb))
        self.assertAlmostEqual(v["p_a"], TM.sigmoid(za))
        self.assertAlmostEqual(v["p"], TM.sigmoid((za + zb) / 2))
        self.assertTrue(v["lo"] <= v["p"] <= v["hi"])
        self.assertEqual(v["drivers"].split(";")[0].split(":")[0], "news_preforce")
        self.assertNotIn("USA", v["drivers"])

    def test_a_provisional_theatre_uses_the_shared_terms_and_the_pooled_base(self):
        m = _model("A")
        v = TM.predict(m, "horn", [0, 0, 1], {}, [("ETH", "core")], {"ETH": 0.2})
        self.assertEqual(v["base"], 0.1)
        self.assertAlmostEqual(v["p"], TM.sigmoid(-1.5 + 0.5 * TM.logit(0.2)))

    def test_the_forward_record_is_written_once_a_day_and_chained(self):
        m = _model()
        per = {t: dict(TM.predict(m, t, [0, 0, 1], {}, [("IRN", "core")], {"IRN": 0.1}), provisional=int(t == "horn")) for t in ("iran", "horn")}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "theatre", "log.csv")
            self.assertEqual(TM.forward_append(per, "t", "2026-12-18", path=p), 2)
            self.assertEqual(TM.forward_append(per, "t", "2026-12-18", path=p), 0)
            self.assertEqual(TM.forward_append(per, "t", "2026-12-19", path=p), 2)
            ok, bad, rows = TM.forward_verify(p)
            self.assertTrue(ok)
            self.assertEqual([(r["theatre"], r["provisional"]) for r in rows[:2]], [("horn", "1"), ("iran", "0")])
            with open(p) as f:
                text = f.read().replace("2026-12-18,iran", "2026-12-17,iran")
            with open(p, "w") as f:
                f.write(text)
            self.assertEqual(TM.forward_verify(p)[:2], (False, 2))


@unittest.skipUnless(_have("numpy", "scipy"), "needs numpy and scipy (the fit only)")
class FitArraysTest(unittest.TestCase):
    """validate_theatres must add members up and score them exactly as theatresums and stats.score_series do, or the fit would
    weigh other numbers than the build."""

    def _members(self, rng, k, n, p_gap):
        import numpy as np
        v = np.full((k, n), np.nan)
        for i in range(k):
            start = rng.randint(0, 200)
            for d in range(start, n):
                if rng.random() > p_gap:
                    v[i, d] = max(0.0, rng.gauss(30, 8))
        return v

    def test_sums_with_members_that_start_late_and_miss_days(self):
        import numpy as np
        import validate_theatres as VT
        import validate_country as V
        rng = random.Random(11)
        vals = self._members(rng, 3, 900, 0.08)
        ends = np.arange(150, 900, 7)
        z = VT.sum_z(vals, ends, 1, "count")
        dicts = {i: VT._series_dict(vals[i]) for i in range(3)}
        for e, mine in zip(ends, z):
            cut = (V.DAY0 + dt.timedelta(days=int(e) - 1)).isoformat()
            pts = sorted(TS.summed(dicts, cut).items())[-V.KEEP:]
            r = stats.score_series(pts, "daily", scale="count") if pts else None
            if r is None:
                self.assertTrue(np.isnan(mine), (int(e), mine))
            else:
                self.assertAlmostEqual(r["z"], mine, places=9, msg=str(int(e)))

    def test_pooled_shares_match(self):
        import numpy as np
        import validate_country as V
        import validate_theatres as VT
        rng = random.Random(12)
        sh = self._members(rng, 2, 300, 0.2)
        den = np.where(np.isnan(sh), np.nan, 8.0 + np.arange(300) % 20)      # some days under the minimum
        arr = VT.pool_series(sh, den, 20.0)
        got = TS.pooled({i: VT._series_dict(sh[i]) for i in range(2)}, {i: VT._series_dict(den[i]) for i in range(2)}, 20.0, "9999-12-31")
        for d, v in got.items():
            self.assertAlmostEqual(arr[(dt.date.fromisoformat(d) - V.DAY0).days], v, places=9)
        self.assertEqual(int((~np.isnan(arr)).sum()), len(got))

    def test_the_fit_and_the_build_compute_the_same_history(self):
        import validate_theatres as VT
        starts = [dt.date(2019, 3, 4), dt.date(2020, 8, 3), dt.date(2021, 2, 1), dt.date(2021, 2, 9)]
        days = [dt.date(2019, 1, 1) + dt.timedelta(days=k) for k in range(0, 1200, 13)]
        H = VT.history(days, starts)
        for i, d in enumerate(days):
            self.assertEqual([round(x, 12) for x in H[i]], [round(x, 12) for x in TM.history([s.isoformat() for s in starts], d)])


if __name__ == "__main__":
    unittest.main()
