import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
import rasterio
from rasterio.transform import from_origin

import cocoa_screen as c


class CocoaCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.geoms = [
            self.feature("change", 0, 1), self.feature("stable", 1, 2),
            self.feature("gap", 2, 3), self.feature("water", 3, 4),
            self.feature("outside", 4, 5), self.feature("tiny", 0, 0.1, ymin=0.0001, ymax=0.0002)]
        (self.root/"plots.json").write_text(json.dumps({"type": "FeatureCollection", "features": self.geoms}))
        (self.root/"lots.csv").write_text("lot_id,supplier_id,plot_id\n"
            "a,s,change\nb,s,stable\nc,s,gap\nd,s,water\ne,s,outside\nf,s,tiny\n"
            "mixed,s,stable\nmixed,s,gap\n=LOT,=formula,change\n")
        self.raster("loss", [2021-2000, 20, 0, 24])
        self.raster("mask", [1, 1, 0, 2])
        self.raster("forest", [1, 0, 255, 1], nodata=255)

    def feature(self, pid, x0, x1, ymin=0, ymax=0.001):
        x0, x1 = x0*.001, x1*.001
        return {"type": "Feature", "properties": {"plot_id": pid, "private_field": "not in output"},
                "geometry": {"type": "Polygon", "coordinates": [[[x0,ymin],[x1,ymin],[x1,ymax],[x0,ymax],[x0,ymin]]]}}

    def raster(self, stem, row, nodata=None):
        with rasterio.open(self.root/f"{stem}.tif", "w", driver="GTiff", width=len(row), height=1,
                           count=1, dtype="uint8", crs="EPSG:4326", transform=from_origin(0,.001,.001,.001),
                           nodata=nodata) as ds:
            ds.write(np.array([row], dtype="uint8"), 1)

    def invoke(self, forest=True, extra=()):
        script = Path(c.__file__).resolve()
        command = [sys.executable, str(script), "--plots", "plots.json", "--lots", "lots.csv",
                   "--loss-year", "loss.tif", "--data-mask", "mask.tif", "--out", "out"]
        if forest:
            command += ["--forest", "forest.tif"]
        return subprocess.run(command + list(extra), cwd=self.root, capture_output=True, text=True)

    def run_report(self, forest=True):
        process = self.invoke(forest)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads((self.root/"out/report.json").read_text())

    def test_change_stable_unassessed_and_rollup(self):
        report = self.run_report()
        plots = {r["plot_id"]:r for r in report["plots"]}
        self.assertEqual(plots["change"]["status"], c.FLAGGED)
        self.assertEqual(plots["change"]["loss_pixels_by_year"], {"2021":1})
        self.assertEqual(plots["change"]["post_cutoff_loss_on_2020_forest_pixels"],1)
        self.assertEqual(plots["stable"]["status"], c.NEGATIVE)
        self.assertEqual(plots["stable"]["mapped_2020_forest_pixels"],0)
        for name in ("gap", "water", "outside", "tiny"):
            self.assertEqual(plots[name]["status"], c.UNASSESSED)
        self.assertEqual({l["lot_id"]:l["status"] for l in report["lots"]}["mixed"], c.UNASSESSED)
        self.assertTrue(report["not_a_compliance_decision"])
        self.assertNotIn("private_field", (self.root/"out/plots.geojson").read_text())
        self.assertIn("'=formula", (self.root/"out/evidence.csv").read_text())

    def test_without_forest_positive_only(self):
        report = self.run_report(forest=False)
        plots = {r["plot_id"]:r for r in report["plots"]}
        self.assertEqual(plots["change"]["status"], c.FLAGGED)
        self.assertIsNone(plots["change"]["post_cutoff_loss_on_2020_forest_pixels"])
        self.assertEqual(plots["stable"]["status"], c.UNASSESSED)

    def test_hashes_and_no_overwrite(self):
        report = self.run_report()
        self.assertEqual(report["inputs_sha256"]["plots_geojson"], c.sha(self.root/"plots.json"))
        root = self.root/"out"
        for line in (root/"SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ")
            self.assertEqual(digest, hashlib.sha256((root/name).read_bytes()).hexdigest())
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_recent_track_does_not_replace_archive(self):
        from test_cocoa_recent import envelope, point
        feature = point("new",.0015,.0005)
        (self.root/"alerts.json").write_text(json.dumps(envelope([feature])))
        proc = self.invoke(extra=["--recent-alerts","alerts.json","--alert-as-of","2026-12-06"])
        self.assertEqual(proc.returncode,0,proc.stderr)
        report = json.loads((self.root/"out/report.json").read_text())
        archived = {v["plot_id"]:v["status"] for v in report["plots"]}
        self.assertEqual(archived["stable"], c.NEGATIVE)
        self.assertEqual(report["recent_alerts"]["plots"]["stable"]["status"],"on_plot_alert_review")
        self.assertIn("b", report["recent_alerts"]["lots_requiring_on_plot_review"])
        self.assertIn("recent_alert_status",(self.root/"out/evidence.csv").read_text())

    def test_unknown_plot_fails_before_writing(self):
        (self.root/"lots.csv").write_text("lot_id,supplier_id,plot_id\n1,2,does-not-exist\n")
        self.assertEqual(self.invoke().returncode, 2)
        self.assertFalse((self.root/"out").exists())

    def test_nodata_forest_is_not_nonforest(self):
        self.raster("forest", [1, 255, 255, 1], nodata=255)
        report = self.run_report()
        plots = {r["plot_id"]:r for r in report["plots"]}
        self.assertEqual(plots["stable"]["status"], c.UNASSESSED)
        self.assertIsNone(plots["stable"]["mapped_2020_forest_pixels"])

    def test_shifted_mask_is_refused(self):
        self.raster("mask", [1, 1, 1], nodata=255)
        self.assertEqual(self.invoke().returncode, 2)
        self.assertFalse((self.root/"out").exists())


if __name__ == "__main__":
    unittest.main()
