"""Regressions for the two radiometric encodings of Sentinel-2."""
import unittest
from unittest.mock import patch

import numpy as np

import area_data as a


def _mean(red, nir, calibration):
    return a.optical_numbers(np.array([[4]]), np.array([[red]]), np.array([[nir]]),
                             np.array([[True]]), *calibration[:3], .4)["mean"]


def _earth_item(*, flag, baseline="05.13", offset=-.1, collection="sentinel-2-l2a"):
    props = {"s2:processing_baseline": baseline}
    if flag is not None:
        props["earthsearch:boa_offset_applied"] = flag
    host = ("sentinel-cogs.s3.us-west-2.amazonaws.com" if collection == "sentinel-2-l2a"
            else a.AWS_ASSET_HOST)
    return {"collection": collection, "properties": props, "assets": {
        k: {"href": f"https://{host}/tile/{k}.tif",
            "raster:bands": [{"scale": .0001, "offset": offset}]}
        for k in ("red", "nir")
    }}


class Sentinel2OffsetTests(unittest.TestCase):
    def test_raw_planetary_computer_pixel_uses_product_offset(self):
        xml = b"""<root>
          <BOA_QUANTIFICATION_VALUE>10000</BOA_QUANTIFICATION_VALUE>
          <BOA_ADD_OFFSET band_id="3">-1000</BOA_ADD_OFFSET>
          <BOA_ADD_OFFSET band_id="7">-1000</BOA_ADD_OFFSET>
        </root>"""
        item = {"properties": {"s2:processing_baseline": "05.13"},
                "assets": {"product-metadata": {"href": "https://x.blob.core.windows.net/c/p.xml"}}}
        reader = a.SignedAssets(None)
        with patch.object(reader, "url", return_value="signed"), patch.object(a, "fetch", return_value=xml):
            self.assertAlmostEqual(_mean(2023, 3317, a.calibration(reader, item)), .387425, places=6)
        self.assertAlmostEqual(_mean(2023, 3317, (0, 0, 10000)), .242322, places=6)


    def test_raw_aws_collection_1_pixel_uses_asset_offset(self):
        item = _earth_item(flag=None, collection="sentinel-2-c1-l2a")
        self.assertAlmostEqual(_mean(2023, 3317, a.earth_search_calibration(item)), .387425, places=6)


    def test_shifted_aws_cog_pixel_does_not_double_subtract_stale_metadata(self):
        # Actual published Purnea v1 metadata has flag=true AND offset=-0.1.
        item = _earth_item(flag=True)
        self.assertAlmostEqual(_mean(1023, 2317, a.earth_search_calibration(item)), .387425, places=6)

    def test_unknown_legacy_shift_is_not_guessed(self):
        for flag in (None, False):
            with self.subTest(flag=flag), self.assertRaisesRegex(a.DataError, "ambiguous"):
                a.earth_search_calibration(_earth_item(flag=flag))

    def test_same_metadata_is_not_used_for_raw_jp2(self):
        item = _earth_item(flag=True)
        item["assets"]["red"]["href"] = "s3://sentinel-s2-l2a/tile/B04.jp2"
        with self.assertRaisesRegex(a.DataError, "allowed public COG"):
            a.earth_search_calibration(item)

    def test_before_processing_baseline_4_no_adjustment(self):
        with patch.object(a, "fetch") as fetch:
            self.assertEqual(a.calibration(None, {"properties": {"s2:processing_baseline": "03.01"}})[:3],
                             (0, 0, 10000))
            fetch.assert_not_called()
        self.assertEqual(a.earth_search_calibration(_earth_item(flag=False, baseline="03.01"))[:3],
                         (0, 0, 10000))

    def test_satellite_legacy_fallback_calibrates_the_actual_read_tier(self):
        from argparse import Namespace
        from datetime import UTC, datetime

        item = _earth_item(flag=True)
        item["id"] = "realistic-legacy-scene"
        item["properties"]["datetime"] = "2026-11-12T04:50:29Z"
        item["assets"]["scl"] = {}
        args = Namespace(satellite_provider="aws", resolution_m=10, as_of=None, lookback_days=10,
                         min_coverage=.8, green_threshold=.4)
        grid = (None, (1, 1), None, np.array([[True]]), 10)
        arrays = {k: np.array([[v]]) for k, v in {"SCL":4, "B04":1023, "B08":2317}.items()}
        with (patch.object(a, "analysis_grid", return_value=grid),
              patch.object(a, "stac_items", side_effect=[[], [item]]) as search,
              patch.object(a.EarthSearchAssets, "raster", side_effect=lambda i,k,*other: arrays[k])):
            veg, _, _ = a.satellite(None, {"bbox": [0, 0, 1, 1]}, None, args,
                                     datetime(2026, 11, 13, tzinfo=UTC))
        self.assertEqual([c.kwargs["collection"] for c in search.call_args_list],
                         [a.EARTH_SEARCH_S2, a.EARTH_SEARCH_LEGACY_S2])
        self.assertEqual(veg["collection"], a.EARTH_SEARCH_LEGACY_S2)
        self.assertEqual(veg["calibration"]["B04_add_offset_dn"], 0)
        self.assertAlmostEqual(veg["mean_ndvi"], .387425, places=6)
