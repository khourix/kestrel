"""Phase 5a: escalation weeks (escalation.py), the country model's live side (countrymodel.py) and, where numpy and scipy are
installed, the fit's vectorised score (validate_country.py). Run with test_warwatch.py. The rules are docs/COUNTRY_MODEL_PLAN.md."""
import datetime as dt
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import countrymodel as CM  # noqa: E402
import escalation as E  # noqa: E402
import stats  # noqa: E402

MON = dt.date(2001, 1, 1)      # a Monday


def _have(*mods):
    try:
        for m in mods:
            __import__(m)
        return True
    except ImportError:
        return False


def _record(base, weeks, deaths, unread=()):
    """A UCDP backfill record for one country (SY) over `weeks` weeks from MON. deaths: {day offset: deaths}."""
    d = os.path.join(base, "backfill", "ucdp")
    os.makedirs(d, exist_ok=True)
    by_year = {}
    for k in range(weeks * 7):
        day = MON + dt.timedelta(days=k)
        if k in unread:
            continue
        rows = by_year.setdefault(day.year, [])
        if deaths.get(k):
            rows.append(f"{day},SY,{deaths[k]},,1")
        rows.append(f"{day},*")
    for y, rows in by_year.items():
        with open(os.path.join(d, f"{y}.csv"), "w") as f:
            f.write("\n".join(rows) + "\n")


def _esc(deaths, weeks=70, unread=()):
    with tempfile.TemporaryDirectory() as base:
        _record(base, weeks, deaths, unread)
        by, read = E.deaths(base)
        return [(m, n) for m, n, _ in E.escalations(by.get("SY", {}), E.full_weeks(read))]


class EscalationTest(unittest.TestCase):
    def test_a_week_of_25_deaths_after_a_quiet_year_is_an_escalation_and_20_is_not(self):
        got = _esc({60 * 7 + 2: 30, 62 * 7 + 1: 20})
        self.assertEqual(got, [(MON + dt.timedelta(weeks=60), 30.0)])

    def test_a_week_must_also_reach_three_times_the_median_of_the_52_before(self):
        base = {w * 7: 10 for w in range(53)}                 # 10 deaths every week: three times the median is 30
        self.assertEqual(_esc({**base, 53 * 7: 29}), [])
        self.assertEqual(_esc({**base, 53 * 7: 31}), [(MON + dt.timedelta(weeks=53), 31.0)])

    def test_no_week_is_judged_before_52_weeks_of_record(self):
        self.assertEqual(_esc({51 * 7: 500}), [])
        self.assertEqual(_esc({52 * 7: 500}), [(MON + dt.timedelta(weeks=52), 500.0)])

    def test_an_unread_day_in_the_week_or_its_52_weeks_means_the_week_is_not_judged(self):
        self.assertEqual(_esc({60 * 7: 100}, unread={60 * 7 + 3}), [])      # in the week itself
        self.assertEqual(_esc({60 * 7: 100}, unread={20 * 7}), [])          # in the year before it
        self.assertEqual(len(_esc({60 * 7: 100}, unread={2})), 1)           # before the 52 weeks: no matter

    def test_weeks_run_monday_to_sunday(self):
        got = _esc({60 * 7 + 6: 15, 60 * 7: 15})              # Monday and Sunday of the same week: 30 together
        self.assertEqual(got, [(MON + dt.timedelta(weeks=60), 30.0)])
        self.assertEqual(_esc({60 * 7 + 6: 15, 60 * 7 + 7: 15}), [])        # Sunday and the next Monday: two weeks of 15


def _model():
    th = {"task": {"hit": -4.0, "esc": -3.0}, "continent": {"AS": 0.5}, "country": {"IRN": 0.2}, "hist": [1.0, 0.0, 0.0, 0.0],
          "w": {"news_conflict": 1.0}}
    acts = {"task": {"acts": -4.5}, "continent": {}, "country": {}, "hist": [0.0, 0.0, 0.0, 0.0], "w": {}}
    return {"version": "t", "bands": [0.05, 0.10, 0.25], "members": ["IRN"], "known_lag": 60,
            "families": {"news_conflict": {"sources": ["gdelt"], "kind": "count", "direction": "up", "lag": 1}},
            "shrink": {"hit": {"gamma": 1.0, "phi": 0.0}, "esc": {"gamma": 1.0, "phi": 0.0}, "acts": {"gamma": 1.0, "phi": 0.0}},
            "base": {"hit": {"IRN": 0.02}, "esc": {"IRN": 0.03, "MNG": 0.01}, "acts": {"IRN": 0.01}},
            "joint": {"theta": th, "boot": [th, th]}, "acts": {"theta": acts, "boot": []}}


class CountryModelTest(unittest.TestCase):
    def test_log_odds_add_intercept_offsets_history_and_evidence(self):
        m = _model()
        v = CM.predict(m, "IRN", "AS", [0.5, 0, 0, 0], {"news_conflict": 2.5})
        self.assertAlmostEqual(v["raw"], CM.sigmoid(-4.0 + 0.5 + 0.2 + 0.5 + 1.0 * 2.5 / 5))
        self.assertTrue(v["member"])
        self.assertIsNotNone(v["p_acts"])
        self.assertAlmostEqual(v["p"], v["raw"])              # gamma 1, phi 0: the shrink changes nothing

    def test_a_country_the_codebook_never_watched_gets_no_base_and_no_acts_chance(self):
        v = CM.predict(_model(), "MNG", "AS", [0, 0, 0, 0], {})
        self.assertIsNone(v["base"])
        self.assertIsNone(v["p_acts"])
        self.assertFalse(v["member"])
        self.assertAlmostEqual(v["raw"], CM.sigmoid(-4.0 + 0.5))

    def test_a_family_counts_only_where_it_passed_its_test_or_the_world_decides(self):
        tests = {"fires": {"AF": {"pass": True}, "EU": {"pass": False}, "AS": {"pass": None}, "world": {"pass": False}}}
        self.assertTrue(CM.passed(tests, "fires", "AF"))
        self.assertFalse(CM.passed(tests, "fires", "EU"))
        self.assertFalse(CM.passed(tests, "fires", "AS"))     # too few events there: the world's result, which failed
        self.assertFalse(CM.passed(tests, "news_conflict", "AF"))

    def test_history_counts_only_weeks_known_sixty_days_later(self):
        today = dt.date(2026, 6, 1)
        weeks = [today - dt.timedelta(days=100), today - dt.timedelta(days=50)]     # the second is not known yet
        h = CM.history(weeks, {(today - dt.timedelta(days=90)).isoformat(): 100.0, (today - dt.timedelta(days=10)).isoformat(): 900.0},
                       today, 60)
        self.assertAlmostEqual(h[0], 1 / 3)
        self.assertAlmostEqual(h[3], CM.math.log1p(100) / CM.math.log1p(10000))

    def test_the_forward_record_is_written_once_a_day_and_chained(self):
        per = {"IRN": CM.predict(_model(), "IRN", "AS", [0, 0, 0, 0], {}), "MNG": CM.predict(_model(), "MNG", "AS", [0, 0, 0, 0], {})}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "country", "log.csv")
            self.assertEqual(CM.forward_append(per, "t", "2026-12-18", path=p), 2)
            self.assertEqual(CM.forward_append(per, "t", "2026-12-18", path=p), 0)
            self.assertEqual(CM.forward_append(per, "t", "2026-12-19", path=p), 2)
            ok, bad, rows = CM.forward_verify(p)
            self.assertTrue(ok)
            self.assertEqual([r["iso3"] for r in rows], ["IRN", "MNG", "IRN", "MNG"])
            self.assertEqual(rows[1]["p_acts"], "")
            with open(p) as f:
                text = f.read().replace("2026-12-18,MNG", "2026-12-17,MNG")
            with open(p, "w") as f:
                f.write(text)
            self.assertEqual(CM.forward_verify(p)[:2], (False, 2))


@unittest.skipUnless(_have("numpy", "scipy"), "needs numpy and scipy (the fit only)")
class VectorisedScoreTest(unittest.TestCase):
    """validate_country.zscores must give what stats.score_series gives, cell by cell, or the fit would score other numbers than the
    build. Series with gaps of every length, including gaps that open a window, both baselines, and every noise floor."""

    def _series(self, rng, n, p_gap, flat=False):
        import numpy as np
        v = np.full(n, np.nan)
        k = 0
        while k < n:
            if rng.random() < p_gap:
                k += rng.randint(1, 6)
                continue
            v[k] = 3.0 if flat else max(0.0, rng.gauss(20, 6))
            k += 1
        return v

    def _compare(self, v, scale, lag=1):
        import numpy as np
        import validate_country as V
        ends = np.arange(60, len(v), 3)
        z = V.zscores(v, ends, lag, scale)
        for e, mine in zip(ends, z):
            pts = V.points_of(v, int(e), lag)
            r = stats.score_series(pts, "daily", scale=scale) if pts else None
            if r is None:
                self.assertTrue(np.isnan(mine), (int(e), mine))
            else:
                self.assertAlmostEqual(r["z"], mine, places=9, msg=str(int(e)))

    def test_counts_with_gaps_and_the_count_floor(self):
        rng = random.Random(1)
        for p_gap in (0.0, 0.1, 0.4):
            self._compare(self._series(rng, 700, p_gap), "count")

    def test_a_short_history_uses_the_90_day_baseline(self):
        self._compare(self._series(random.Random(2), 150, 0.05), None)

    def test_shares_levels_flat_series_and_a_lag(self):
        rng = random.Random(3)
        self._compare(self._series(rng, 600, 0.2), ("share", 1.0))
        self._compare(self._series(rng, 600, 0.0, flat=True), None)
        self._compare(self._series(rng, 600, 0.3), "count", lag=8)

    def test_the_fit_and_the_build_compute_the_same_history(self):
        import numpy as np
        import validate_country as V
        mondays = [dt.date(2020, 1, 6) + dt.timedelta(weeks=w) for w in range(120)]
        weeks = [dt.date(2019, 3, 4), dt.date(2020, 8, 3), dt.date(2021, 2, 1)]
        D = V.day_index(mondays[-1]) + 1
        row = np.zeros(D)
        rng = random.Random(4)
        by_day = {}
        for k in range(0, D, 5):
            row[k] = rng.randint(0, 40)
            by_day[(V.DAY0 + dt.timedelta(days=k)).isoformat()] = float(row[k])
        H = V.history(mondays, weeks, row)
        for i in (0, 40, 80, 119):
            self.assertEqual([round(x, 9) for x in H[i]], [round(x, 9) for x in CM.history(weeks, by_day, mondays[i], V.KNOWN_LAG)])

    def test_codebook_labels_are_unknown_before_the_codebook_began_not_zero(self):
        """The first run read 2014 to 2017 as calm for the watched countries. A window that starts before January 2018 is unknown;
        escalation weeks, which UCDP covers, pass no start and keep every row."""
        import validate_country as V
        mondays = [dt.date(2017, 12, 4) + dt.timedelta(weeks=w) for w in range(12)]
        y, excl, unk, eid = V.label(mondays, [dt.date(2018, 1, 20)], dt.date(2018, 12, 31), V.CODEBOOK_FROM)
        first_known = mondays.index(dt.date(2018, 1, 1))
        self.assertTrue(all(unk[:first_known]) and not any(unk[first_known:]))
        self.assertEqual(list(y[first_known:first_known + 3]), [1, 1, 1])
        self.assertFalse(any(V.label(mondays, [], dt.date(2018, 12, 31))[2]))


if __name__ == "__main__":
    unittest.main()
