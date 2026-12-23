"""The map's airports (flights.map_items) and the days its archive read only in part (flights.short_days)."""
import csv
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import contract  # noqa: E402
import flights as F  # noqa: E402

DAY = dt.date(2026, 12, 22)
KINDS = ("div_away", "div_in", "turnback", "hold", "bizjet_dep", "bizjet_out")


def before(k):
    return (DAY - dt.timedelta(days=k)).isoformat()


class ShortDays(unittest.TestCase):
    def test_a_day_read_in_part_is_found_and_an_ordinary_dip_is_not(self):
        legs = [(before(k), 1000 + 40 * (k % 3)) for k in range(30, 0, -1)]
        self.assertEqual(F.short_days(legs + [(before(0), 850)]), {before(0)})
        self.assertEqual(F.short_days(legs + [(before(0), 960)]), set())
        self.assertEqual(F.short_days(legs[:10] + [(before(0), 1)]), set())     # too few days before it to tell

    def test_the_map_takes_the_newest_whole_day_and_still_shows_what_was_seen_since(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "places.csv"), "w", newline="") as f:
                csv.writer(f).writerows([["icao", "name", "lat", "lon", "iso"], ["LLBG", "Ben Gurion", "32.01", "34.88", "IL"]])
            for month in ("2026-11", "2026-12"):
                rows = [[before(k), "LLBG", 150 if k == 0 else 200, *(1 if k == 0 and h == "turnback" else 0 for h in KINDS)] for k in range(50, -1, -1) if before(k)[:7] == month]
                with open(os.path.join(d, f"airports-{month}.csv"), "w", newline="") as f:
                    csv.writer(f).writerows([["date", "icao", "dep", *KINDS], *rows])
            got = {short: F.map_items(d, DAY, short=short)[0] for short in ((), (before(0),))}
        self.assertEqual([(a["d"], a["dep"], a["usual"]) for a in got[()]], [(before(0), 150, 200)])
        whole = got[(before(0),)]
        self.assertEqual([(a["d"], a["dep"], a["usual"], a["turnback"]) for a in whole], [(before(1), 200, 200, 1)])


class PartDays(unittest.TestCase):
    """contract._part: a signal whose newest point covers only part of a day says so."""

    def test_a_count_that_still_runs_today_and_a_flight_day_read_in_part(self):
        for sid, last, part in (("civil_iran", before(0), True), ("civil_iran", before(1), False), ("fires_iran", before(0), False),
                                ("flights_LLBG", before(1), True), ("bizjet_out_iran", before(1), True), ("flights_LLBG", before(2), False)):
            self.assertEqual(contract._part(sid, last, before(0), {before(1)}), {"part": 1} if part else {}, sid)


if __name__ == "__main__":
    unittest.main()
