"""UKMTO's reports on ships (shipreports.py): each in the sea it happened in, under a name that never changes, in the report's own words."""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("WARWATCH_HISTORY", tempfile.mkdtemp())
import contract  # noqa: E402
import geo  # noqa: E402
import lanes  # noqa: E402
import osint  # noqa: E402
import shipreports as R  # noqa: E402
import store  # noqa: E402

TODAY = "2026-12-22"
VLCC = "UKMTO has received a report of an incident {}. The Master of a tanker reported being hit by an unknown projectile."


def report(n, lat, lon, sea, text, day="2026-12-21", kind="Attack"):
    return {"incidentNumber": n, "utcDateOfIncident": day + "T06:00:00Z", "incidentTypeName": kind, "locationLatitude": lat, "locationLongitude": lon,
            "place": sea, "vesselName": "", "vesselType": "Tanker", "otherDetails": "UKMTO WARNING\r\n" + VLCC.format(text)}


# The two reports the list placed wrongly on 21 and 22 December 2026: in the middle of Saudi Arabia, and 490 nautical miles too far east
IN_SAUDI_ARABIA = report(259, 21.15, 48.9333, "Northern Arabian Gulf", "32NM southeast of Al Faw, Iraq")
FAR_EAST = report(261, 25.2667, 65.4833, "Gulf of Oman", "7NM southeast of Khor Fakkan, UAE", "2026-12-22")


class _Kept(unittest.TestCase):
    """A history folder of its own, with no reports in it."""

    def setUp(self):
        self.old, self.tmp = store.ROOT, tempfile.TemporaryDirectory()
        store.ROOT = self.tmp.name

    def tearDown(self):
        store.ROOT = self.old
        self.tmp.cleanup()

    def made(self, *rows, today=TODAY):
        return R.rows(R.recent(today, fetch=lambda: list(rows)))


class Position(unittest.TestCase):
    def test_a_position_its_own_sentence_contradicts_is_placed_by_the_sentence(self):
        for r in (IN_SAUDI_ARABIA, FAR_EAST):
            la, lo, moved = R.locate(r["locationLatitude"], r["locationLongitude"], r["place"], r["otherDetails"])
            self.assertTrue(moved)
            self.assertEqual((la, lo), R.said(r["otherDetails"])[0])
        shapes = lanes.load_shapes()
        x, y = (osint.parse_ukmto([r], dt.date.fromisoformat(TODAY))[0] for r in (IN_SAUDI_ARABIA, FAR_EAST))
        self.assertEqual([lanes.lane_at(r["lat"], r["lon"], shapes) for r in (x, y)], ["persian_gulf", "gulf_of_oman"])
        self.assertEqual([r["th"] for r in (x, y)], ["iran", "iran"])
        self.assertFalse(R.on_land(x["lat"], x["lon"]))

    def test_a_position_that_agrees_stays_to_the_last_digit(self):
        self.assertEqual(R.locate(25.267, 56.483, "Gulf of Oman", VLCC.format("7NM southeast of Khor Fakkan, UAE")), (25.267, 56.483, False))
        self.assertEqual(R.locate(12.1, 48.2, "Gulf of Aden", VLCC.format("85 nautical miles south of a place nobody lists")), (12.1, 48.2, False))

    def test_a_port_named_alone_can_be_where_the_ship_was_bound(self):
        self.assertEqual(R.said("alongside Jizan oil terminal"), ((16.89, 42.54), False))
        self.assertEqual(R.locate(13.0, 43.2, "Southern Red Sea", "a ship near Jeddah reported")[2], False)

    @unittest.skipUnless(geo.load(), "no basemap")
    def test_a_report_the_list_has_dropped_only_ever_leaves_the_land(self):
        self.assertEqual(R.locate(21.15, 48.93, "Northern Arabian Gulf"), (29.0, 49.5, True))      # inside Saudi Arabia
        self.assertEqual(R.locate(12.6, 48.2, "Persian Gulf"), (12.6, 48.2, False))           # at sea, where the sea's name may be the slip
        self.assertEqual(R.locate(21.15, 48.93, "UKMTO VRA"), (21.15, 48.93, False))              # no words to place it by

    def test_every_spot_and_sea_the_words_can_name_is_at_or_by_the_sea(self):
        for n, (la, lo) in {**R.SPOTS, **{k: v[1] for k, v in R.SEAS.items()}}.items():
            self.assertTrue(-5 < la < 31 and 32 < lo < 68, n)
        for sea, (lane, (la, lo)) in R.SEAS.items():
            self.assertTrue(lanes.contains(lanes.load_shapes()[lane], lo, la), sea)


class Kept(_Kept):
    def test_the_same_report_has_the_same_id_on_every_run_and_every_wording(self):
        first = self.made(FAR_EAST, IN_SAUDI_ARABIA)
        self.assertEqual([r["id"] for r in first], ["ukmto-2026-261", "ukmto-2026-259"])
        again = self.made(dict(FAR_EAST, otherDetails="UKMTO has received a report. Update: crew safe."), IN_SAUDI_ARABIA)
        self.assertEqual([r["id"] for r in again], [r["id"] for r in first])
        self.assertIn("crew safe", again[0]["text"])

    def test_a_new_year_counts_from_one_again(self):
        rows = self.made(report(1, 26.5, 56.4, "Strait of Hormuz", "in the strait", "2026-10-20"), today="2026-12-31")
        self.assertEqual([r["id"] for r in rows], ["ukmto-2026-1"])
        rows = self.made(report(1, 26.5, 56.4, "Strait of Hormuz", "in the strait", "2027-01-02"), today="2027-01-03")
        self.assertEqual([r["id"] for r in rows], ["ukmto-2027-1", "ukmto-2026-1"])

    def test_a_list_that_does_not_answer_leaves_the_reports_as_kept(self):
        before = self.made(FAR_EAST, IN_SAUDI_ARABIA)

        def down():
            raise OSError("timed out")
        self.assertEqual(R.rows(R.recent(TODAY, fetch=down)), before)

    def test_ninety_days_newest_first(self):
        rows = self.made(IN_SAUDI_ARABIA, FAR_EAST, report(100, 26.5, 56.4, "Strait of Hormuz", "in the strait", "2026-09-24"),
                         report(99, 26.5, 56.4, "Strait of Hormuz", "in the strait", "2026-09-23"))
        self.assertEqual([r["n"] for r in rows], [261, 259, 100])

    def test_a_row_says_what_happened_where_and_whether_it_was_placed(self):
        r = self.made(IN_SAUDI_ARABIA, report(262, 25.267, 56.483, "Gulf of Oman", "7NM southeast of Khor Fakkan, UAE"))
        by = {x["n"]: x for x in r}
        self.assertEqual((by[259]["what"], by[259]["attack"], by[259]["where"]), ("Attack on a tanker", True, "32 nautical miles southeast of Al Faw, Iraq"))
        self.assertEqual((by[259].get("approx"), by[262].get("approx")), (1, None))
        self.assertEqual((by[259]["lane"], by[262]["lane"]), ("persian_gulf", "gulf_of_oman"))
        self.assertNotIn("NM", by[259]["text"])
        self.assertNotIn("UKMTO WARNING", by[259]["text"])

    def test_the_file(self):
        f = contract.ships({"generated": "2026-12-22 04:30 UTC", "ship_reports": R.demo(TODAY), "ships_checked": None})
        self.assertEqual(contract.validate(f), [])
        self.assertEqual((f["kind"], f["days"], f["checked"], len(f["reports"])), ("ships", 90, None, 2))


if __name__ == "__main__":
    unittest.main()
