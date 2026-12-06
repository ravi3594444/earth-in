import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window

import cocoa_acquire as a
import cocoa_screen


BOUNDS = (-6.64, 6.261, -6.637, 6.264)


class AcquisitionTests(unittest.TestCase):
    def test_fixed_tile_names(self):
        urls = a.tile_plan(BOUNDS)
        self.assertTrue(urls["forest"].endswith("JRC_GFC2020_V4_N10_W10.tif"))
        self.assertTrue(urls["loss_year"].endswith("lossyear_10N_010W.tif"))
        self.assertTrue(urls["data_mask"].endswith("datamask_10N_010W.tif"))

    def test_rejects_boundary_nonfinite_and_large(self):
        for bounds in [(-.02, 6, .02, 6.01), (1, -61, 1.01, -60.99), (1, 4, 2, 5), (1, 2, float("nan"), 3)]:
            with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                a.tile_plan(bounds)

    def test_plan_does_not_access_network_or_write(self):
        with tempfile.TemporaryDirectory() as root, patch.object(a, "require_ranges") as fetch:
            dest = Path(root) / "no-output"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                a.main(["--bbox", *map(str, BOUNDS), "--out", str(dest)])
            self.assertEqual(json.loads(output.getvalue())["status"], "plan_only")
            self.assertFalse(dest.exists())
            fetch.assert_not_called()

    def test_range_get_refuses_full_response_and_redirect(self):
        for status in [200, 302, 404]:
            response = Mock(status_code=status, headers={})
            with patch.object(a.requests, "get", return_value=contextlib.nullcontext(response)) as get:
                with self.assertRaisesRegex(ValueError, "byte ranges"):
                    a.require_ranges("https://example.org/test.tif")
                self.assertEqual(get.call_args.kwargs["headers"]["Range"], "bytes=0-0")
                self.assertTrue(get.call_args.kwargs["stream"])
        response = Mock(status_code=206, headers={"Content-Range": "bytes 0-0/123", "ETag": "abc"})
        with patch.object(a.requests, "get", return_value=contextlib.nullcontext(response)):
            self.assertEqual(a.require_ranges("https://example.org/test.tif"), {"etag": "abc"})

    def test_windows_and_screen_integration(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            raster_open = rasterio.open
            source_files = {}
            for role in a.NAMES:
                source = root / (role + ".tif")
                source_files[a.tile_plan(BOUNDS)[role]] = source
                pix = .0001 if role == "forest" else .001
                side = 100 if role == "forest" else 10
                with raster_open(source, "w", driver="GTiff", count=1, dtype="uint8",
                                 crs="EPSG:4326", transform=from_origin(-6.641, 6.269, pix, pix),
                                 width=side, height=side) as ds:
                    ds.write(np.full((side, side), 23 if role == "loss_year" else 1, dtype="uint8"), 1)
            def open_clip(filename, *args, **kwargs):
                if isinstance(filename, str) and filename.startswith("/vsicurl/"):
                    filename = source_files[filename[len("/vsicurl/"):]]
                return raster_open(filename, *args, **kwargs)
            out = root / "clips"
            with patch.object(a, "require_ranges", return_value={"etag": "test"}), patch.object(a.rasterio, "open", side_effect=open_clip):
                summary = a.acquire(BOUNDS, out)
            self.assertEqual(summary["layers"]["forest"]["width"], 32)
            self.assertEqual(summary["layers"]["loss_year"]["width"], 5)
            self.assertEqual(summary["layers"]["data_mask"]["height"], 5)
            self.assertEqual(len(summary["layers"]["forest"]["sha256"]), 64)
            self.assertEqual(len(list(out.iterdir())), 4)
            loss_path = out / a.NAMES["loss_year"]
            with raster_open(loss_path) as loss, raster_open(out / a.NAMES["data_mask"]) as mask:
                self.assertEqual(loss.transform, mask.transform)
                self.assertEqual(loss.shape, (5, 5))
                w, s, e, n = BOUNDS
                from rasterio.vrt import WarpedVRT
                with raster_open(out / a.NAMES["forest"]) as forest, WarpedVRT(
                    forest, crs=loss.crs, transform=loss.transform,
                    width=loss.width, height=loss.height, nodata=255,
                ) as vrt:
                    result = cocoa_screen.screen("demo", {"type": "Polygon", "coordinates":
                        [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}, loss, mask, vrt)
            self.assertEqual(result["status"], cocoa_screen.FLAGGED)
            self.assertEqual(result["loss_pixels_by_year"], {"2023": 9})

    def test_failure_cleanup_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "clips"
            with patch.object(a, "require_ranges", side_effect=ValueError("unavailable")):
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    a.acquire(BOUNDS, out)
            self.assertFalse(out.exists())
            out.mkdir()
            sentinel = out / "keep.txt"
            sentinel.write_text("untouched")
            with self.assertRaises(FileExistsError):
                a.acquire(BOUNDS, out)
            self.assertEqual(sentinel.read_text(), "untouched")


if __name__ == "__main__":
    unittest.main()
