import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import mvp_air as a


class AirTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ctx = {"bounds": (87.0, 25.0, 87.1, 25.1), "center": (25.05, 87.05),
                    "as_of": "2025-01-02", "inputs": {}, "options": {}, "offline": True}

    def save(self, name, payload):
        p = self.root / f"{name}.json"
        p.write_text(json.dumps(payload))
        self.ctx["inputs"][name] = str(p)

    def row(self, **kwargs):
        return {"latitude": 25.05, "longitude": 87.05, "location_id": 11, "sensor_id": 12,
                "license_id": 33, "observed_at": "2025-01-02T13:00:00Z", "value": 5,
                "unit": "ug/m3", "parameter": "pm25", "attribution": "Test provider",
                "commercial_use_allowed": True, "redistribution_allowed": True, **kwargs}

    def forecast(self, values, cycle="2025-01-02T00:00:00Z", unit="kg/m3"):
        p = self.root / "forecast.csv"
        self.ctx["inputs"]["cams_pm25"] = str(p)
        with p.open("w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["issued_at","valid_at","latitude","longitude","value","unit"])
            for day, hour, value in values:
                out.writerow([cycle, f"2025-01-{day:02d}T{hour:02d}:00:00Z",25.05,87.05,value,unit])

    def test_open_empty_fails_closed(self):
        with patch("mvp_air.requests.Session") as session:
            r = a.collect(self.ctx)
            session.assert_not_called()
        self.assertEqual(r["status"], "skipped")

    def test_observations_have_freshness_and_license_checks(self):
        self.save("openaq_snapshot", {"observations": [
            self.row(value=7),
            self.row(value=2, observed_at="2025-01-02T12:00:00Z"),
            self.row(sensor_id=3, commercial_use_allowed=False),
            self.row(sensor_id=4, longitude=80),
            self.row(sensor_id=5, observed_at="2024-12-01T00:00:00Z"),
            self.row(sensor_id=6, redistribution_allowed=False)]})
        out = a.collect(self.ctx)["ground"]["observations"]
        self.assertEqual([(x["sensor_id"], x["value"]) for x in out], [(12,7)])
        self.assertEqual(out[0]["attribution"], "Test provider")

    def test_cams_units_peak_and_partial_day(self):
        self.forecast([(2, x, 10e-9) for x in range(0,24,3)] +
                      [(3, x, 30e-9) for x in range(0,24,3)] + [(4, 0, 100e-9)])
        out = a.collect(self.ctx)["forecast"]
        self.assertEqual(out["status"], "partial")
        self.assertEqual(out["peak_day"]["date_utc"], "2025-01-03")
        self.assertTrue(out["peak_day_flag"])
        self.assertAlmostEqual(out["peak_day"]["mean_pm25_ug_m3"], 30.)
        self.assertIsNone(out["days_utc"][2]["above_guideline"])

    def test_incomplete_only_is_not_a_negative_peak(self):
        self.forecast([(2, 0, 1e-9)])
        out = a.collect(self.ctx)["forecast"]
        self.assertIsNone(out["peak_day"])
        self.assertIsNone(out["peak_day_flag"])

    def test_no2_keeps_negative_and_requires_same_bbox(self):
        self.save("tropomi_no2", {"bbox": self.ctx["bounds"], "observed_at":"2025-01-02T03:00Z",
                                 "coverage_pct":75, "min_qa_pct":75, "asset_id":"fixture",
                                 "mean_no2_mol_m2":-1e-5})
        self.assertEqual(a.collect(self.ctx)["satellite"]["mean_no2_mol_m2"], -1e-5)
        self.ctx["bounds"] = (80,25,87.1,25.1)
        self.assertEqual(a.collect(self.ctx)["satellite"]["status"], "skipped")

    @patch.dict("os.environ", {"OPENAQ_API_KEY":"mock"})
    @patch("mvp_air._get")
    def test_live_locations_sensor_and_license_shape(self, get):
        self.ctx["offline"] = False
        get.side_effect = [
            [{"id":11, "isMonitor":True, "isMobile":False,
              "coordinates":{"latitude":25.05,"longitude":87.05},
              "licenses":[{"id":33, "dateFrom":"2020-01-01",
                           "attribution":{"name":"Official test provider"}}],
              "sensors":[{"id":12,"parameter":{"name":"pm25","units":"µg/m³"}}]}],
            [{"sensorsId":12,"value":47,"datetime":{"utc":"2025-01-02T23:00:00Z"}}],
            [{"id":33,"commercialUseAllowed":True,"redistributionAllowed":True,"shareAlikeRequired":False}]]
        out = a.collect(self.ctx)["ground"]
        self.assertEqual(out["mode"],"live")
        self.assertEqual(out["observations"][0]["attribution"],"Official test provider")
        self.assertEqual(out["observations"][0]["unit"],"µg/m³")
        self.assertNotIn("mock", json.dumps(out))


    @patch.dict("os.environ", {"CDSE_CLIENT_ID":"mock-id", "CDSE_CLIENT_SECRET":"mock-secret"})
    @patch("additional_sources.sentinel")
    def test_satellite_live_collector_adapter(self, sentinel):
        import numpy as np
        self.ctx["offline"] = False
        def deliver(_session, area, _ring, args, sink, _end, layer, _state):
            self.assertEqual(area["bbox"], self.ctx["bounds"])
            self.assertEqual(layer, "sentinel5p")
            self.assertGreaterEqual(args.resolution_m, 7_000)
            sink.record(layer, status="partial", coverage_pct=67)
            sink.raster(layer, "unused.tif", np.array([[[1e-5, -2e-5, np.nan]]]))
        sentinel.side_effect = deliver
        with patch.dict("os.environ", {"OPENAQ_API_KEY":""}):
            out = a.collect(self.ctx)["satellite"]
        self.assertEqual(out["mode"], "live")
        self.assertEqual(out["coverage_pct"], 67)
        self.assertAlmostEqual(out["mean_no2_mol_m2"], -0.5e-5)
        self.assertEqual(out["valid_pixels"], 2)
        self.assertNotIn("mock-secret", json.dumps(out))

if __name__ == "__main__":
    unittest.main()
