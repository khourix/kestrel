"""The data contract's place files (KESTREL_SPEC.md, sections 5 and 15): the demo render's places.json and country files
validate against kestrel/schema/, places.json holds every place exactly once, every PlaceRow.in names a real theatre, and
the size budgets hold. Run with test_kestrel.py."""
import copy
import csv
import datetime as dt
import functools
import gzip
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("KESTREL_HISTORY", tempfile.mkdtemp())
import config as C  # noqa: E402
import contract  # noqa: E402
import countryacled  # noqa: E402
import countrydata  # noqa: E402
import dashboard  # noqa: E402
import demo  # noqa: E402
import geo  # noqa: E402
import run  # noqa: E402
import shipreports  # noqa: E402
import theatrelife  # noqa: E402
import theatres as TH  # noqa: E402
import warning  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACES_GZ = 30_000      # bytes gzipped (section 14)
COUNTRY_GZ = 100_000


@functools.lru_cache(maxsize=1)
def _built():
    return dashboard.build_data(run.evaluate(demo.scenario("buildup")), "2026-12-12 04:30 UTC", True, demo.extras("buildup"), geo.load())


def built():
    """The demo's build-up as the files are made from it, worked out once for this file (half a minute) and copied for each class."""
    return copy.deepcopy(_built())


def _gz(obj):
    return len(gzip.compress(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")))


class DeployGate(unittest.TestCase):
    """The data run deploys only when contract.check_dir finds nothing. On 22 December 2026 it stopped every build: a theatre of
    several countries had just lost its level, the gate still asked for a word there, and no test ran the gate on such a theatre."""

    def test_theatres_with_and_without_a_level_pass(self):
        res = run.evaluate(demo.scenario("buildup"))
        res["regions"], res["global"] = theatrelife.roll_theatres(res, {i: v["p_esc"] for i, v in demo.chances().items() if v.get("p_esc") is not None})
        with tempfile.TemporaryDirectory() as d:
            data = dashboard.build_data(res, "2026-12-22 04:30 UTC", True, demo.extras("buildup"), geo.load())
            contract.write(d, data)
            v1 = os.path.join(d, "data", "v1")
            with open(os.path.join(v1, "brief.json"), encoding="utf-8") as f:
                levels = {t["id"]: t["level"] for t in json.load(f)["theatres"]}
            self.assertIsNone(levels["gulf"])
            self.assertIn(levels["iran"], ("Normal", "Watch", "Elevated", "Critical"))
            self.assertEqual(contract.check_dir(v1), [])


class PlaceFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = built()
        countrydata.write(cls.tmp.name, demo=True, topo=geo.load(), into=cls.data)
        cls.files = contract.files(cls.data)
        cls.places = cls.files["places.json"]
        root = os.path.join(cls.tmp.name, "data", "v1", "country")
        cls.countries = {}
        for fn in sorted(os.listdir(root)):
            with open(os.path.join(root, fn), encoding="utf-8") as f:
                cls.countries[fn[:-5]] = json.load(f)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_places_validates_against_its_schema_and_the_shapes(self):
        self.assertEqual(contract.schema_problems(self.places, contract.load_schema("places")), [])
        self.assertEqual(contract.validate(self.places), [])

    def test_places_holds_every_country_theatre_lane_and_site_exactly_once(self):
        with open(os.path.join(HERE, "data", "countries.csv"), newline="", encoding="utf-8") as f:
            iso3 = {r["iso3"].lower() for r in csv.DictReader(f)}
        tm = TH.load()
        with open(os.path.join(HERE, "data", "bases.json"), encoding="utf-8") as f:
            sites = {b["id"] for b in json.load(f)}
        rows = self.places["places"]
        keys = [(r["k"], r["id"]) for r in rows]
        self.assertEqual(len(keys), len(set(keys)), "a place is listed twice")
        got = {k: {i for kk, i in keys if kk == k} for k in "ctls"}
        self.assertEqual(got["c"], iso3)
        self.assertEqual(got["t"], set(tm["theatres"]))
        self.assertEqual(got["l"], set(tm["lanes"]))
        self.assertEqual(got["s"], sites)

    def test_places_are_sorted_theatres_countries_lanes_sites_each_by_name(self):
        rows = self.places["places"]
        order = "tcls"
        kinds = [order.index(r["k"]) for r in rows]
        self.assertEqual(kinds, sorted(kinds))
        for k in order:
            names = [r["n"].casefold() for r in rows if r["k"] == k]
            self.assertEqual(names, sorted(names), k)

    def test_every_in_names_a_real_theatre_and_provisional_theatres_are_marked(self):
        tm = TH.load()
        for r in self.places["places"]:
            for t in r.get("in", []):
                self.assertIn(t, tm["theatres"], f"{r['k']} {r['id']}")
        prov = {t for t, m in tm["theatres"].items() if m.get("status") == "provisional"}
        self.assertEqual({r["id"] for r in self.places["places"] if r.get("p")}, prov)
        for r in self.places["places"]:   # no level or reading on a country until its reading is switched on (K2b)
            if r["k"] == "c":
                self.assertNotIn("lv", r)
                self.assertNotIn("sc", r)

    def test_country_files_validate_against_their_schema(self):
        schema = contract.load_schema("country")
        self.assertEqual(len(self.countries), 250)
        bad = {c: p for c, obj in self.countries.items() for p in [contract.schema_problems(obj, schema)] if p}
        self.assertEqual(bad, {})
        bad = {c: p for c, obj in self.countries.items() for p in [contract.validate(obj)] if p}
        self.assertEqual(bad, {})

    def test_country_place_fields(self):
        irq = self.countries["irq"]
        self.assertEqual({(m["theatre"], m["role"]) for m in irq["members"]}, {("iraq", "core"), ("iran", "neighbour")})
        self.assertIn({"kind": "lane", "id": "persian_gulf", "name": "Persian Gulf"}, irq["lanes"])
        self.assertTrue(irq["lead"].startswith("Iraq"))
        for c, obj in self.countries.items():
            self.assertLessEqual(len(obj["lead"]), 160, c)
            self.assertTrue(obj["lead"].startswith(obj["name"]), c)
        som = self.countries["som"]   # a provisional theatre's member says so
        self.assertTrue(any(m.get("provisional") for m in som["members"]))

    def test_site_files_validate_and_match_the_old_name(self):
        schema = contract.load_schema("site")
        sites = {k[5:-5]: v for k, v in self.files.items() if k.startswith("site/")}
        self.assertTrue(sites)
        for sid, obj in sites.items():
            self.assertEqual(contract.schema_problems(obj, schema), [], sid)
            self.assertEqual(contract.validate(obj), [], sid)
            self.assertEqual(self.files[f"bases/{sid}.json"], obj, sid)   # identical until bases/ stops (section 5.7)
        ud = sites["al_udeid"]
        self.assertEqual(ud["country"], {"kind": "country", "id": "qat", "name": "Qatar"})
        self.assertTrue(ud["lead"].startswith("Al Udeid Air Base, Qatar: the last radar pass, on "), ud["lead"])
        self.assertIn("fewer aircraft than usual", ud["lead"])
        self.assertIn("differed from usual", sites["nsa_bahrain"]["lead"])
        self.assertIn("about the usual number of aircraft", sites["isfahan_8tab"]["lead"])
        self.assertIn("optical images only", sites["diego_garcia"]["lead"])

    def test_theatre_members_lanes_and_sites(self):
        iran = self.files["theatres/iran.json"]
        self.assertEqual([(m["id"], m["role"]) for m in iran["members"]], [("irn", "core"), ("isr", "party"), ("usa", "party"), ("irq", "neighbour")])
        for m in iran["members"]:
            self.assertEqual(set(m), {"kind", "id", "name", "role", "level", "score", "now", "tw"})
            self.assertIsNone(m["level"])          # not shown until the country gate passes (K2b)
        self.assertEqual([x["id"] for x in iran["lanes"]], ["hormuz", "persian_gulf", "gulf_of_oman"])
        names = [x["name"] for x in iran["sites"]]
        self.assertIn("Al Udeid Air Base, Qatar", names)
        self.assertEqual(names, sorted(names, key=str.casefold))

    def test_tripwires_on_reach_places_and_the_theatre_members(self):
        data = dict(self.data, tells_rows={("country", "irn"): [{"id": "tankers", "on": True}, {"id": "airlines", "on": False}],
                                           ("site", "al_udeid"): [{"id": "bases", "on": False}],
                                           ("site", "nevatim"): [{"id": "bases", "on": None}],
                                           ("country", "ata"): [{"id": "tankers", "on": None}, {"id": "airlines", "on": None}]})
        rows = {(r["k"], r["id"]): r for r in contract.places(data, data["country_index"])["places"]}
        self.assertEqual(rows[("c", "irn")]["tw"], 1)
        self.assertEqual(rows[("s", "al_udeid")]["tw"], 0)
        self.assertNotIn("tw", rows[("c", "irq")])      # no rows: not watched, so no count
        self.assertNotIn("tw", rows[("c", "ata")])      # rows, but none watched: no count either, never a calm 0
        self.assertNotIn("tw", rows[("s", "nevatim")])
        members = {m["id"]: m for m in contract.theatre_places(data, "iran")["members"]}
        self.assertEqual(members["irn"]["tw"], 1)

    def test_the_map_says_what_it_sees_and_tints_by_country_only_once_levels_are_shown(self):
        live = self.files["map/live.json"]
        self.assertNotIn("tint", live)     # the demo has country levels switched off: the map keeps the theatre rule
        self.assertTrue(set(live["sight"].values()) <= {"poor", "unknown"})
        self.assertEqual(live["sight"], {c["id"].upper(): c["sees"] for c in self.data["country_index"] if c["sees"] in ("poor", "unknown")})
        iran = next(o for o in live["outlines"] if o["id"] == "iran")
        self.assertIn("IRN", iran["members"])
        index = [dict(c) for c in self.data["country_index"][:4]]
        index[0]["level"], index[1]["level"], index[2]["level"] = "Critical", "Watch", "Normal"
        m = contract.map_countries(index)
        self.assertEqual(m["tint"], {index[0]["id"].upper(): 3, index[1]["id"].upper(): 1})   # Steady and no level stay untinted

    def test_every_file_carries_the_contract_version(self):
        self.assertEqual({v.get("contract") for v in self.files.values()}, {contract.CONTRACT})
        self.assertEqual({v.get("contract") for v in self.countries.values()}, {contract.CONTRACT})

    def test_size_budgets(self):
        self.assertLessEqual(_gz(self.places), PLACES_GZ)
        biggest = max(self.countries, key=lambda c: _gz(self.countries[c]))
        self.assertLessEqual(_gz(self.countries[biggest]), COUNTRY_GZ, biggest)

    def test_the_schema_checker_catches_what_it_should(self):
        s = contract.load_schema("places")
        bad = dict(self.places, places=[{"k": "x", "id": "Bad Id", "n": "", "zz": 1}], contract=2)
        found = " ".join(contract.schema_problems(bad, s))
        for want in ("$.contract", "not one of", "does not match", "unexpected key zz", "length 0"):
            self.assertIn(want, found)
        self.assertIn("missing places", " ".join(contract.schema_problems({"schema": "kestrel/v1"}, s)))


class WorldPageFields(unittest.TestCase):
    """What the World page reads beside the files' older fields (December 2026): each one optional, and each checked where it is made."""
    BRIEF_MORE_GZ, SHIPS_GZ = 4_000, 15_000      # how much brief.json may grow by, and the whole of ships.json

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        day, cls.tm = "2026-12-12", TH.load()
        res = run.evaluate(demo.scenario("buildup"))
        res["warnings"] = demo.warnings({t: m["core"] for t, m in cls.tm["theatres"].items()}, dt.date.fromisoformat(day))
        res["regions"], res["global"] = warning.apply(res, res["warnings"])
        cls.data = dashboard.build_data(res, day + " 04:30 UTC", True, demo.extras("buildup"), geo.load())
        cls.data.update(attack_months=countryacled.demo_months(day), ship_reports=shipreports.demo(day), ships_checked=day)
        countrydata.write(cls.tmp.name, demo=True, topo=geo.load(), into=cls.data)
        cls.files = contract.files(cls.data)
        cls.brief = cls.files["brief.json"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_theatre_has_a_frame_that_holds_its_countries(self):
        rows, at = TH.countries(), self.files["map/live.json"]["theatres"]
        self.assertEqual(set(at), set(self.tm["theatres"]) | set(C.THEATRES))
        for t, m in self.tm["theatres"].items():
            (west, south), (east, north) = at[t]["view"]
            for c in m["core"]:
                r = rows[c]
                self.assertTrue(west <= float(r["lon_min"]) and float(r["lon_max"]) <= east and south <= float(r["lat_min"]) and float(r["lat_max"]) <= north, (t, c))
            lon, lat = at[t]["center"]
            self.assertTrue(west < lon < east and south < lat < north, t)
            self.assertTrue(at[t]["countries"], t)
            self.assertEqual(self.files[f"theatres/{t}.json"]["view"], at[t]["view"], t)

    def test_every_theatre_says_why_and_shows_its_months(self):
        rows = {t["id"]: t for t in [*self.brief["theatres"], *self.brief["newer"]]}
        self.assertEqual(self.brief["monthsTo"], "2026-12-03")
        for t in self.tm["theatres"]:
            own = self.files[f"theatres/{t}.json"]
            self.assertRegex(own["why"], r"^[A-Z0-9].*\.$", t)
            self.assertEqual((len(own["months"]), own["monthsTo"], len(rows[t]["months"])), (25, "2026-12-03", 18), t)
            self.assertEqual(own["months"][-18:], rows[t]["months"], t)      # one record, drawn in two places
            w = own["warning"]["attacks"] or {}
            self.assertEqual([rows[t]["warning"].get(k) for k in ("last4", "usual4", "to")], [w.get(k) for k in ("last4", "usual4", "to")], t)
        with open(os.path.join(self.tmp.name, "data", "v1", "country", "irn.json"), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["months"]), 25)

    def test_each_item_of_what_changed_has_its_own_id_and_a_group_leads_somewhere(self):
        feed = self.brief["feed"]
        ids = [f["id"] for f in feed]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({f["group"] for f in feed if "group" in f} <= set(ids))
        self.assertEqual(ids, [f["id"] for f in contract.brief(self.data)["feed"]])

    def test_a_signals_short_name_is_its_own_on_its_theatres_page(self):
        seen = set()
        for s in self.files["signals/index.json"]["signals"]:
            self.assertTrue(s["short"] and len(s["short"]) <= len(s["label"]) and s["short"] == s["short"].strip(" ,"), s["label"])
            self.assertNotIn((s["theatre"], s["short"]), seen)
            seen.add((s["theatre"], s["short"]))

    def test_the_six_furthest_signals_are_in_a_theatres_own_file_named_as_in_the_full_list(self):
        full = {}
        for s in self.files["signals/index.json"]["signals"]:
            if s["z"] is not None and s["status"] == "ok":
                full.setdefault(s["theatre"], []).append(s)
        for row in self.brief["theatres"]:
            t = row["id"]
            top = [s for g in self.files[f"theatres/{t}.json"]["groups"].values() for s in g["top"]]
            far = sorted((abs(s["z"]) for s in full[t]), reverse=True)[:6]
            self.assertEqual(sorted((abs(s["z"]) for s in top), reverse=True)[:6], far, t)
            names = {s["id"]: (s["short"], s["sub"]) for s in full[t]}
            self.assertEqual({s["id"]: (s["short"], s["sub"]) for s in top}, {s["id"]: names[s["id"]] for s in top}, t)

    def test_the_signals_far_from_usual_add_up_by_kind(self):
        n = self.brief["counts"]
        self.assertEqual(sum(n["strongKinds"].values()), n["strong"])
        self.assertTrue(set(n["strongKinds"]) <= set(contract.GROUPS.values()))
        self.assertEqual(list(n["strongKinds"].values()), sorted(n["strongKinds"].values(), reverse=True))

    def test_the_long_names_have_a_short_form(self):
        by = {(p["k"], p["id"]): p for p in self.files["places.json"]["places"]}
        self.assertEqual(by[("c", "vct")]["s"], "Saint Vincent")
        self.assertNotIn("s", by[("c", "fra")])

    def test_a_site_has_its_list_picture_or_the_best_it_has(self):
        self.assertEqual([contract.thumb({"img": i, "pr": p}) for i, p in (({"t": "t", "a": "a"}, []), ({"a": "a", "r": "r"}, []), ({"r": "r"}, []),
                                                                       ({}, [{"img": {}}, {"img": {"m": "m"}}]), (None, None))], ["t", "a", "r", "m", ""])

    def test_the_new_fields_stay_within_their_budget(self):
        self.assertLessEqual(_gz(self.brief) - _gz(self.older("brief.json")), self.BRIEF_MORE_GZ)
        text = "UKMTO has received a report of an incident {}NM south of Balhaf, Yemen. The Master of a tanker reported that a small craft with {} people closed to {} cables."
        many = [[str(n), f"2026-12-{1 + n % 12:02d}", "Attack", "Tanker", "Gulf of Aden", f"{12 + n / 97:.3f}", f"{47 + n / 53:.3f}", "", text.format(n * 7 % 90, n % 9, n % 11)] for n in range(1, 131)]
        self.assertLessEqual(_gz(contract.ships(dict(self.data, ship_reports=many))), self.SHIPS_GZ)

    def older(self, name):
        """The file as it was before these fields."""
        f = json.loads(json.dumps(self.files[name]))
        drop = {"months", "monthsTo", "why", "short", "part", "thumb", "small", "last4", "usual4", "to"}

        def strip(x, *keys):
            for k in keys:
                x.pop(k, None)
        strip(f, *drop - {"to"})
        for row in [*f.get("theatres", []), *f.get("newer", [])] if name == "brief.json" else []:
            strip(row, "months")
            strip(row.get("warning") or {}, "last4", "usual4", "to")
        for row in f.get("feed", []):
            strip(row, "id", "group")
        for row in f.get("signals", []) if name == "signals/index.json" else []:
            strip(row, "short", "part")
        return f

    def test_files_with_and_without_the_new_fields_are_both_whole(self):
        for name in ("brief.json", "ships.json", "signals/index.json", "theatres/iran.json", "map/live.json"):
            self.assertEqual(contract.validate(self.files[name]), [], name)
            self.assertEqual(contract.validate(self.older(name)), [], name)


class CountryReadingInTheFile(unittest.TestCase):
    """K2: the reading and the signals' join-rule fields in the country file, from the demo record, still validate."""

    def _write(self, shown):
        import countryreading as CR
        data = built()
        readings = CR.read_all(CR.demo(), today=CR.DEMO_DAY, with_trend=False, shown=shown)
        with tempfile.TemporaryDirectory() as d:
            countrydata.write(d, demo=True, topo=geo.load(), into=data, readings=readings)
            with open(os.path.join(d, "data", "v1", "country", "irn.json"), encoding="utf-8") as f:
                irn = json.load(f)
            with open(os.path.join(d, "data", "v1", "countries.json"), encoding="utf-8") as f:
                rows = json.load(f)["countries"]
        return irn, rows

    def test_country_files_with_readings_validate_once_shown(self):
        """K2b switched the level on: the file says so, the lead may name the level, and countries.json carries it."""
        irn, rows = self._write(None)   # the committed weights: reading_active 1
        self.assertEqual(contract.schema_problems(irn, contract.load_schema("country")), [])
        self.assertTrue(irn["reading"]["shown"])
        self.assertTrue(any("level" in r for r in rows))

    def test_country_files_with_readings_validate(self):
        """Before a gate passes (shown False), nothing says the level."""
        irn, rows = self._write(False)
        self.assertEqual(contract.schema_problems(irn, contract.load_schema("country")), [])
        self.assertFalse(irn["reading"]["shown"])
        self.assertIn(irn["reading"]["level"], ("Watch", "Elevated", "Critical"))
        roles = {s["id"]: s["role"] for s in irn["signals"]}
        self.assertEqual(roles["deaths"], "context")
        self.assertEqual(roles["news_events"], "sight")
        self.assertTrue(irn["lead"].startswith("Iran:"))      # the level is not said while the reading is switched off
        self.assertNotIn("Watch", irn["lead"])
        self.assertFalse(any("level" in r or "score" in r for r in rows))   # not in countries.json until switched on


class PlaceHelpers(unittest.TestCase):
    def test_health_marks_a_family_late_after_its_delay_and_two_days(self):
        h = contract.place_health([("fires", "2026-12-17"), ("fires", "2026-12-16"), ("port_calls", "2026-12-10"),
                                   ("port_calls", "2026-12-09"), ("air_badgps", None)], "2026-12-20", "2026-12-20 08:00 UTC")
        self.assertEqual([f["late"] for f in h["families"]], [False, True, False, True, False])
        self.assertEqual(h["checked"], "2026-12-20 08:00 UTC")

    def test_live_domains_skip_stale_sight_only_and_always_context_families(self):
        sig = [{"id": "fires", "latest": 3.0, "day": "2026-12-18"}, {"id": "news_events", "latest": 9.0, "day": "2026-12-19"},
               {"id": "deaths", "latest": 4.0, "day": "2026-12-19"}, {"id": "port_calls", "latest": 2.0, "day": "2026-12-01"},
               {"id": "tr_conflict", "latest": None, "day": "2026-12-19"}]
        self.assertEqual(contract.live_domains(sig, "2026-12-20"), ["geospatial"])

    def test_members_lanes_and_a_site_country(self):
        import countries as K
        self.assertIn({"theatre": "horn", "name": "Horn of Africa", "role": "party", "provisional": True}, contract.members_of("SOM"))
        self.assertEqual([x["id"] for x in contract.lanes_of("EGY")], ["red_sea", "suez"])
        rows = K.load()
        rings = countrydata.shapes(geo.load(), rows)
        got = contract.site_countries(rows, rings, [{"id": "al_udeid", "lon": 51.315, "lat": 25.117}, {"id": "nowhere", "lon": -30.0, "lat": 0.0}])
        self.assertEqual(got, {"al_udeid": "QA"})


if __name__ == "__main__":
    unittest.main()
