import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import farmer_log as journal
import mvp_farmer as farmer


class FarmerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.db = self.dir / "test.db"
        self.ctx = {"center": (25.8, 87.5), "bounds": (87.2, 25.5, 87.8, 26.1),
                    "as_of": "2026-12-06", "offline": True, "inputs": {},
                    "options": {"field_id": "field1", "country_code": "IN", "district_id": "district-1",
                                "municipality_id": "municipality-1"}}
        journal.register(self.db, "field1", 87.5, 25.8)
        journal.register(self.db, "field2", 87.6, 25.9)

    def event(self, kind="watering", details=None, field="field1", eid="event1", occurred="2026-10-01T10:00:00+05:30"):
        return {"field_id": field, "event_id": eid, "occurred_at": occurred, "kind": kind,
                "details": {"quantity": 5, "unit": "mm"} if details is None else details}

    def add_file(self, key, value):
        path = self.dir / (key + ".json")
        path.write_text(json.dumps(value))
        self.ctx["inputs"][key] = str(path)

    def test_replay_and_validation(self):
        event = self.event()
        self.assertEqual(journal.append(self.db, event)["status"], "recorded")
        self.assertEqual(journal.append(self.db, event)["status"], "already_recorded")
        for invalid in (self.event(details={"quantity": 6, "unit": "mm"}),
                        self.event(details={"quantity": -1, "unit": "L"}),
                        self.event(details={"quantity": 1, "unit": "acre"}),
                        self.event(details={"quantity": float("nan"), "unit": "L"}),
                        self.event(occurred="2026-10-01"),
                        self.event(field="missing")):
            with self.assertRaises(ValueError):
                journal.append(self.db, invalid)
        if os.name == "posix":
            self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)

    def test_all_events_and_scoped_read(self):
        self.ctx["inputs"]["farmer_db"] = str(self.db)
        details = {"crop": {"crop": "cocoa", "stage": "mature"},
                   "fertilizer": {"product": "compost", "quantity": 12, "unit": "kg"},
                   "watering": {"quantity": 1, "unit": "m3"},
                   "harvest": {"crop": "cocoa", "quantity": 15, "unit": "kg"},
                   "pest": {"observed_label": "unknown insect", "note": "on leaf"}}
        for kind, value in details.items():
            journal.append(self.db, self.event(kind, value, eid=kind))
        journal.append(self.db, self.event(field="field2"))
        report = farmer.collect(self.ctx)
        self.assertTrue(report["private"])
        self.assertEqual(report["logs"]["status"], "ok")
        self.assertEqual({x["kind"] for x in report["logs"]["events"]}, set(details))
        self.assertTrue(all(x["occurred_at"].startswith("2026-10-01T04:30:") for x in report["logs"]["events"]))
        self.assertNotIn("lon", report["logs"])
        self.ctx["as_of"] = "2026-09-30"
        self.assertEqual(farmer.collect(self.ctx)["logs"]["events"], [])
        self.ctx["as_of"] = "2026-12-06"
        self.ctx["bounds"] = (0, 0, 1, 1)
        self.assertEqual(farmer.collect(self.ctx)["logs"]["status"], "skipped")
        self.ctx["options"].pop("field_id")
        self.assertFalse(farmer.collect(self.ctx)["private"])

    def test_shop_matches_are_public_and_not_stock_guesses(self):
        self.add_file("farmer_osm_shops", {"elements": [
            {"type": "node", "id": 1, "lon": 87.6, "lat": 25.8, "tags": {"shop": "agrarian", "name": "Ag shop", "phone": "private"}},
            {"type": "way", "id": 2, "center": {"lon": 87.7, "lat": 25.8}, "tags": {"shop": "agrarian"}},
            {"type": "node", "id": 3, "lon": 87.52, "lat": 25.8, "tags": {"shop": "garden_centre"}},
            {"type": "node", "id": 4, "lon": 88, "lat": 25.8, "tags": {"shop": "agrarian"}}]})
        self.add_file("farmer_shop_records", [
            {"shop_id": "node/1", "checked_on": "2026-12-01", "products": ["compost"], "source_url": "https://example.org/dated"},
            {"shop_id": "node/1", "checked_on": "2026-12-07", "products": ["future"], "source_url": "https://example.org/dated"},
            {"shop_id": "manual", "checked_on": "2026-10-01", "products": ["other"], "source_url": "https://example.org/old",
             "name": "Shop", "lon": 87.55, "lat": 25.8}])
        result = farmer.collect(self.ctx)["fertilizer_shops"]
        rows = result["records"]
        self.assertEqual([r["shop_id"] for r in rows], ["manual", "node/1", "way/2"])
        self.assertEqual(rows[0]["stock_status"], "stale_confirmation")
        self.assertEqual(rows[1]["stock"]["last_reported_products"], ["compost"])
        self.assertEqual(rows[2]["stock"], None)
        self.assertNotIn("phone", rows[1])

    def test_admin_scope_and_dates(self):
        base = {"country_code": "IN", "publisher": "Agriculture agency", "agency": "Local extension",
                "source_url": "https://example.org/original", "title": "Crop bulletin", "published_on": "2026-11-30",
                "metric": "fertilizer use", "value": 500, "unit": "t", "year": 2025}
        self.add_file("farmer_advisories", [dict(base, level="district", admin_id="district-1", expires_on="2026-12-01"),
            dict(base, level="municipality", admin_id="municipality-1", expires_on="2026-12-07"),
            dict(base, level="district", admin_id="district-2")])
        self.add_file("fertilizer_statistics", [dict(base, level="district", admin_id="district-1"),
            dict(base, level="district", admin_id="district-2"), dict(base, level="national", value=1000),
            dict(base, level="national", country_code="AU")])
        result = farmer.collect(self.ctx)
        self.assertEqual({x["validity"] for x in result["advisories"]["records"]}, {"expired", "within_stated_dates"})
        self.assertEqual([x["value"] for x in result["fertilizer_statistics"]["district_records"]], [500])
        self.assertEqual([x["value"] for x in result["fertilizer_statistics"]["national_records"]], [1000])

    def test_no_inputs_no_false_zero_claim(self):
        result = farmer.collect(self.ctx)
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(len(result["missing"]), 4)

    def test_stdin_cli(self):
        def invoke(*args, payload=None):
            return subprocess.run([sys.executable, str(Path(journal.__file__).resolve()), "--db", str(self.db), *args],
                                  input=payload, text=True, capture_output=True)
        created = invoke("append", payload=json.dumps(self.event()))
        self.assertEqual(created.returncode, 0, created.stderr)
        listed = invoke("list", "field1")
        self.assertEqual(json.loads(listed.stdout)["events"][0]["kind"], "watering")
        self.assertEqual(invoke("list", "no-such-field").returncode, 2)


if __name__ == "__main__":
    unittest.main()
