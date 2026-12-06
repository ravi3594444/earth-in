import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import mapping, box, Point

from mvp_land import collect


class LandTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        self.ctx = {"bounds": (0, 0, .004, .004), "center": (.002, .002), "as_of": "2026-12-06",
                    "inputs": {}, "offline": True, "options": {"worldcover_resolution_m": 50}}

    def fixture(self, geom, **props):
        return {"type": "Feature", "geometry": mapping(geom), "properties": props}

    def vector(self, key, *features):
        p = self.d/f"{key}.json"
        p.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
        self.ctx["inputs"][key] = str(p)

    def raster(self):
        p = self.d/"cover.tif"
        row = [10, 10, 50, 0]
        with rasterio.open(p, "w", driver="GTiff", crs="EPSG:4326", count=1,
                           height=4, width=4, dtype="uint8", nodata=0,
                           transform=from_origin(0, .004, .001, .001)) as dst:
            dst.write(np.array([row]*4, dtype="uint8"), 1)
        self.ctx["inputs"]["worldcover_geotiff"] = str(p)

    def test_offline_missing_never_fetches(self):
        self.ctx["options"]["allow_public_overpass"] = True
        with patch("mvp_land.requests.Session", side_effect=AssertionError), patch(
                "mvp_land.overpass_rows", side_effect=AssertionError):
            self.assertEqual(collect(self.ctx)["status"], "skipped")

    def test_worldcover_and_construction(self):
        self.raster()
        self.vector("construction_geojson",
                    self.fixture(Point(.0005,.002), stage="approved", source="permit", observed_on="2026-12-01"),
                    self.fixture(Point(.0026,.002), stage="officially_started", source="inspection", observed_on="2026-12-02"),
                    self.fixture(Point(.0026,.002), stage="completed", source="future", observed_on="2026-12-07"))
        result = collect(self.ctx)["data"]
        wc = result["worldcover"]
        self.assertEqual(wc["status"], "partial")
        self.assertTrue(60 < wc["coverage_pct"] < 90)
        self.assertTrue(55 < wc["tree_cover_pct_of_mapped"] < 80)
        self.assertTrue(20 < wc["built_up_pct_of_mapped"] < 45)
        rows = result["construction"]["records"]
        self.assertEqual([r["stage"] for r in rows], ["approved", "officially_started"])
        self.assertEqual(rows[0]["nearest_mapped_tree_cover_in_aoi_m"], 0)
        self.assertGreater(rows[1]["nearest_mapped_tree_cover_in_aoi_m"], 20)

    def test_alerts_cutoff_and_geography(self):
        self.vector("gfw_alerts_geojson",
                    self.fixture(Point(.001,.001), detected_on="2026-11-03", confidence="highest"),
                    self.fixture(Point(.001,.001), detected_on="2026-12-07", confidence="highest"),
                    self.fixture(Point(.001,.001), detected_on="2026-08-01", confidence="low"),
                    self.fixture(Point(.01,.01), detected_on="2026-12-03", confidence="low"),
                    self.fixture(Point(.001,.001), detected_on="bad", confidence="low"))
        layer = collect(self.ctx)["data"]["forest_alerts"]
        self.assertEqual(layer["matched_alert_features"], 1)
        self.assertEqual(layer["latest_detection"], "2026-11-03")
        self.assertEqual(layer["invalid_features"], 1)
        self.assertIsNone(layer["coverage_pct"])

    def test_footprint_union_and_osm_tags(self):
        g = box(-.001, .001, .001, .002)
        self.vector("microsoft_buildings_geojson", self.fixture(g), self.fixture(g),
                    self.fixture(box(-.002, .001, 0, .002)))
        self.vector("osm_buildings_geojson", self.fixture(g, building="construction"), self.fixture(g, building="no"))
        layers = collect(self.ctx)["data"]
        ms, osm = layers["microsoft_buildings"], layers["osm_buildings"]
        self.assertEqual(ms["observed_footprint_features"], 2)
        self.assertEqual(osm["tagged_construction_footprints"], 1)
        self.assertEqual(osm["observed_footprint_features"], 1)
        self.assertEqual(ms["clipped_union_area_m2"], osm["clipped_union_area_m2"])
        self.assertAlmostEqual(ms["clipped_union_area_m2"], 12309, delta=80)

    def test_ring_excludes_bbox_only_geometry(self):
        self.ctx["ring"] = [(0,0),(.004,0),(0,.004)]
        self.vector("microsoft_buildings_geojson", self.fixture(box(.003,.003,.0035,.0035)))
        result = collect(self.ctx)["data"]["microsoft_buildings"]
        self.assertEqual(result["observed_footprint_features"], 0)
        self.assertIsNone(result["coverage_pct"])


if __name__ == "__main__":
    unittest.main()
