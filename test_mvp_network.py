import gzip
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import requests

import mvp_network as net


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ctx = {"bounds": (87.45, 25.70, 87.52, 25.80), "center": (25.75, 87.485),
                    "offline": True, "as_of": "2026-12-06", "inputs": {}, "options": {}}

    def write(self, key, text, gzip_file=False):
        path = self.root / (key + (".csv.gz" if gzip_file else ".txt"))
        opener = gzip.open if gzip_file else open
        with opener(path, "wt", encoding="utf8") as out:
            out.write(text)
        self.ctx["inputs"][key] = str(path)

    def result(self, name):
        return net.collect(self.ctx)["data"][name]

    def test_lte_nr_dedup_bbox_density_operator_no_private_ids(self):
        self.write("opencellid_csv",
                   "radio,mcc,net,area,cell,lon,lat\n", gzip_file=True)
        # OpenCellID bulk format uses net, not mnc, for the MNC field.
        path = self.ctx["inputs"]["opencellid_csv"]
        with gzip.open(path, "at", encoding="utf8") as f:
            f.write("LTE,404,45,1,8001,87.46,25.721\nLTE,404,45,1,8001,87.46,25.721\n"
                    "NR,404,45,1,10000000001,87.47,25.731\n"
                    "LTE,404,46,1,8002,87.46,25.725\n"
                    "NR,405,840,1,10000000002,87.51,25.76\n"
                    "NR,405,840,1,10000000003,87.60,25.76\n"
                    "GSM,404,45,1,1,87.51,25.76\n")
        self.write("mcc_mnc_csv", "mcc,mnc,operator\n404,45,Example A\n404,46,Example A\n405,840,Example B\n")
        data = self.result("mobile_cells")
        self.assertEqual(data["observed_cells"], 4)
        self.assertAlmostEqual(data["observed_cells_per_km2"], 4 / data["bbox_area_km2"], places=6)
        self.assertEqual(data["by_operator"][0]["mnc_codes"], ["45", "46"])
        self.assertEqual(data["by_operator"][0]["observed_nr_cells"], 1)
        self.assertEqual(data["by_operator"][1]["operator"], "Example B")
        self.assertNotIn("10000000001", json.dumps(data))
        self.assertNotIn("25.721", json.dumps(data))

    @patch("mvp_network.requests.Session")
    def test_offline_never_network(self, session):
        with patch.dict(os.environ, {"OPENCELLID_API_KEY": "shadow-token"}):
            self.ctx["options"]["opencellid_api_authorized"] = True
            result = net.collect(self.ctx)
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(len(result["missing"]), 4)
        self.assertEqual(result["rf_exposure"]["status"], "not_estimated")
        session.assert_not_called()

    @patch("mvp_network.requests.Session")
    def test_api_order_and_does_not_echo_key_on_exception(self, session):
        self.ctx["offline"] = False
        self.ctx["as_of"] = "2999-12-31"
        self.ctx["options"]["opencellid_api_authorized"] = True
        response = Mock(status_code=200)
        response.json.return_value = {"count": 1, "cells": [
            {"lat": 25.72, "lon": 87.50, "mcc": 405, "mnc": 840, "lac": 1, "cellid": 1234, "radio": "NR"}
        ]}
        wrapped = session.return_value.__enter__.return_value
        wrapped.get.return_value = response
        with patch.dict(os.environ, {"OPENCELLID_API_KEY": "shadow-token"}):
            data = self.result("mobile_cells")
            self.assertEqual(data["observed_cells"], 1)
            self.assertEqual(wrapped.get.call_args.kwargs["params"]["BBOX"], "25.7,87.45,25.8,87.52")
            self.assertFalse(wrapped.get.call_args.kwargs["allow_redirects"])
            wrapped.get.side_effect = requests.RequestException("shadow-token")
            self.assertNotIn("shadow-token", json.dumps(self.result("mobile_cells")))

    def test_mlab_sample_medians_time_and_area(self):
        self.write("mlab_csv", "lat,lon,date,download_mbps,upload_mbps,rtt_ms\n"
                   "25.72,87.50,2026-12-05,12,5,20\n25.73,87.51,2026-12-06,16,7,28\n"
                   "25.73,87.51,2026-12-07,1000,0,0\n25.73,88,2026-12-06,100,100,100\n")
        data = self.result("mlab_ndt")
        self.assertEqual(data["metrics"]["download_mbps"], {"samples": 2, "median": 14})
        self.assertEqual(data["metrics"]["rtt_ms"]["median"], 24)

    def test_ookla_cannot_use_noncommercial_feed_by_default(self):
        self.write("ookla_csv", "tile_x,tile_y,avg_d_kbps,avg_u_kbps,tests\n"
                   "87.50,25.73,10000,5000,2\n87.51,25.73,40000,8000,6\n")
        self.ctx["options"].update(ookla_period_start="2026-07-01", ookla_access_type="mobile")
        self.assertEqual(self.result("ookla_speedtest")["status"], "skipped")
        self.ctx["options"]["research_mode"] = True
        data = self.result("ookla_speedtest")
        self.assertEqual(data["test_weighted_mean"]["download_mbps"], 32.5)
        self.assertTrue(data["source"]["research_only"])

    def test_starlink_address_and_date_only(self):
        data = {"availability": "at_capacity", "checked_on": "2026-12-01", "lat": 25.712, "lon": 87.456}
        self.write("starlink_json", json.dumps(data))
        result = self.result("starlink")
        self.assertEqual(result["availability_at_checked_address"], "at_capacity")
        self.assertNotIn("25.712", json.dumps(result))
        self.ctx["as_of"] = "2027-01-01"
        self.assertEqual(self.result("starlink")["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
