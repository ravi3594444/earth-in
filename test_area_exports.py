from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import rasterio as rio
from rasterio.transform import from_origin
import requests

from area_data import optical_arrays, optical_numbers, stac_items
from area_exports import Exports, optical_exports
from source_layers import fires, power


class TestAreaExports(unittest.TestCase):
    def test_geotiff_matches_summary_and_water_nodata(self):
        scl=np.array([[4,6,8],[5,4,4]],dtype="uint8")
        inside=np.array([[1,1,1],[1,0,1]],dtype=bool)
        red=np.array([[1200,5000,6000],[1800,1100,1200]],dtype="float32")
        nir=np.array([[1800,7100,7400],[1900,5800,1600]],dtype="float32")
        ndvi,*_=optical_arrays(scl,red,nir,inside,-1000,-1000,10000)
        stats=optical_numbers(scl,red,nir,inside,-1000,-1000,10000,.5)
        transform=from_origin(1200,1700,20,20)
        grid=("EPSG:6933",scl.shape,transform,inside,20)
        source={"captured_at":"2026-12-02T04:51:49Z","area_observed_pct":80,
                "scene_id":"test"}
        with TemporaryDirectory() as d:
            out=Exports(d)
            optical_exports(out,source,scl,inside,grid)
            optical_exports(out,source,scl,inside,grid,ndvi,raw_bands={"B04":red,"B08":nir},green=.5)
            with rio.open(Path(d)/"sentinel2-ndvi.tif") as r:
                self.assertEqual(r.transform,transform)
                self.assertEqual(r.crs.to_epsg(),6933)
                data=r.read(1,masked=True)
                self.assertAlmostEqual(float(data.mean(dtype=np.float64)),stats["mean"],places=6)
                self.assertEqual(int((data.compressed()>=.5).sum()),stats["green"])
                self.assertEqual(data.count(),stats["valid_ndvi"])
            with rio.open(Path(d)/"sentinel2-water.tif") as r:
                values=r.read(1,masked=True)
                self.assertEqual(values.count(),stats["observed"])
                self.assertEqual(int(values.sum()),stats["water"])
            with Image.open(Path(d)/"sentinel2-water.png") as img:
                self.assertEqual(img.format,"PNG")
            self.assertEqual(out.layers["ndvi"]["source"]["scene_id"],"test")
            with self.assertRaises(ValueError): Exports(d)

    def test_static_catalog_can_have_null_capture_datetimes(self):
        features=[{"id":str(i),"properties":{"datetime":None,"end_datetime":date}}
                  for i,date in enumerate(("2020-12-31",None,"2021-12-31"))]
        with patch("area_data.get_json",return_value={"features":features}):
            result=stac_items(requests.Session(),[86,24,88,26],None,None,
                              collection="esa-worldcover")
        self.assertEqual([f["id"] for f in result],["2","0","1"])

    def test_firms_keeps_secret_out_of_output(self):
        raw=b"latitude,longitude,acq_date,acq_time,confidence,frp,daynight,bright_ti4\n25,87,2026-12-02,0900,n,10,D,320\n"
        with TemporaryDirectory() as d, patch.dict("os.environ",{"FIRMS_MAP_KEY":"Examplesecret999"}), patch("source_layers.fetch",return_value=raw):
            x=Exports(d)
            fires(requests.Session(),{"bbox":[86,24,88,26],"input":"bbox"},x)
            self.assertEqual(x.layers["fire"]["detection_rows"],1)
            self.assertNotIn("Examplesecret999",json.dumps(x.layers))
            self.assertNotIn("Examplesecret999",(Path(d)/"firms-detections.csv").read_text())

    def test_power_nulls_are_not_reported_as_zero(self):
        keys=["T2M","T2M_MIN","T2M_MAX","PRECTOTCORR","ALLSKY_SFC_SW_DWN","WS2M"]
        result={"properties":{"parameter":{p:{"20261129":0 if p=="T2M" else -999} for p in keys}},
                "header":{"fill_value":-999}}
        with TemporaryDirectory() as d, patch("source_layers.get_json",return_value=result):
            x=Exports(d)
            power(requests.Session(),{"center":[25,87]},x,datetime(2026,12,6,tzinfo=UTC))
            self.assertEqual(x.layers["climate"]["status"],"partial")
            self.assertIn("2026-11-29,0,,,,,",(Path(d)/"nasa-power-daily.csv").read_text())


if __name__=="__main__":
    unittest.main()
