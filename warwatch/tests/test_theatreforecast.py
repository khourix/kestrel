"""The theatre's own forecast: features, chances and the forward record (theatreforecast.py)."""
import csv
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import theatreforecast as TF  # noqa: E402

M = TF.load()


class Weeks(unittest.TestCase):
    def test_a_day_not_read_ends_the_known_weeks(self):
        read = {(TF.START + dt.timedelta(days=i)).isoformat() for i in range(30)}
        self.assertEqual(TF.known_weeks(read), 4)
        self.assertEqual(TF.known_weeks(read - {(TF.START + dt.timedelta(days=10)).isoformat()}), 1)

    def test_deaths_fall_in_their_week_and_later_ones_are_left_out(self):
        self.assertEqual(TF.weekly({"1989-01-02": 3, "1989-01-08": 4, "1989-01-09": 5, "1989-01-30": 9}, 3), [7.0, 5.0, 0.0])

    def test_escalation_week_needs_a_year_before_it_25_deaths_and_three_times_the_median(self):
        e = TF.escalation_weeks([40.0] * 10 + [10.0] * 50 + [24.0, 29.0, 30.0])
        self.assertEqual([j for j, x in enumerate(e) if x], [62])


class Predict(unittest.TestCase):
    def test_more_fighting_means_higher_chances_and_larger_sizes_are_rarer(self):
        said = [TF.predict([n] * 200, M) for n in (0.0, 5.0, 60.0, 900.0)]
        for a, b in zip(said, said[1:]):
            for n in TF.SIZES:
                self.assertLessEqual(a["p"][n], b["p"][n])
        for v in said:
            self.assertGreaterEqual(v["p"][25], v["p"][250])
            self.assertGreaterEqual(v["p"][250], v["p"][2500])
            self.assertLessEqual(v["range"][0], v["range"][1])
            self.assertTrue(0 < v["jump"] < 1 and 0 < v["usual"] < 1)
        self.assertEqual([TF.size(v["p"]) for v in said], [0, 1, 2, 3])

    def test_a_sudden_rise_raises_the_chance_of_a_jump(self):
        self.assertGreater(TF.predict([5.0] * 196 + [60.0] * 4, M)["jump"], TF.predict([5.0] * 200, M)["jump"])

    def test_every_theatre_is_forecast_from_the_record_and_none_from_an_old_one(self):
        import theatres as T
        places = T.load()["theatres"]
        by, read = TF.E.deaths()
        known = TF.START + dt.timedelta(days=7 * TF.known_weeks(read) - 1)
        out = TF.forecasts(places, known + dt.timedelta(days=TF.LATE))
        self.assertEqual(set(out), set(places))
        self.assertTrue(all(not v["share"] or abs(sum(v["share"].values()) - 1) < 1e-9 for v in out.values()))
        self.assertEqual(TF.forecasts(places, known + dt.timedelta(days=TF.LATE + 1)), {})


class Record(unittest.TestCase):
    def test_one_row_a_theatre_a_day_each_hash_covering_the_last(self):
        places = {"a": {"core": ["UKR"]}, "b": {"core": ["SDN", "SSD"]}}
        per = {t: {**TF.predict([20.0] * 200, M), "known": "2026-10-25", "share": {}} for t in places}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x", "forecast.csv")
            self.assertEqual(TF.shadow(places, per, "2026-12-22", "1", p), 2)
            self.assertEqual(TF.shadow(places, per, "2026-12-22", "1", p), 0)
            self.assertEqual(TF.shadow(places, per, "2026-12-23", "1", p), 2)
            with open(p, newline="") as f:
                rows = list(csv.DictReader(f))
        self.assertEqual([r["theatre"] for r in rows], ["a", "b", "a", "b"])
        self.assertEqual(rows[1]["core"], "SDN SSD")
        prev = "0" * 64
        for r in rows:
            self.assertEqual((r["prev_hash"], r["hash"]), (prev, TF._digest(prev, r)))
            prev = r["hash"]


if __name__ == "__main__":
    unittest.main()
