from datetime import UTC, datetime
from tempfile import TemporaryDirectory
import os
import json
import unittest
from unittest.mock import patch

import numpy as np
from rasterio.io import MemoryFile
import requests

from area_exports import Exports
from area_data import EarthSearchAssets, DataError, analysis_grid, earth_search_calibration, perimeter
from additional_sources import (SENTINELS, cdse_token, parse_process, process_request, catalog_rows,
                                sentinel, googlemaps, isro, ISRO_COLLECTIONS)

AREA={"center":[25.78,87.47],"bbox":[87.31,25.61,87.63,25.94]}
RING=perimeter(AREA["bbox"])
END=datetime(2026,12,3,tzinfo=UTC)
START=datetime(2026,12,2,tzinfo=UTC)


class SourceTests(unittest.TestCase):
    def test_aws_reflectance_uses_catalog_scaling(self):
        host="https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/"
        item={"collection":"sentinel-2-c1-l2a","properties":{"s2:processing_baseline":"05.13"},
              "assets":{b:{"href":host+b+".tif","raster:bands":[{"scale":.0001,"offset":-.1}]}
                        for b in ("red","nir")}}
        r,n,q,_=earth_search_calibration(item)
        self.assertEqual((r,n,q),(-1000,-1000,10000))
        reader=EarthSearchAssets(requests.Session())
        self.assertTrue(reader.url(item,"B04").endswith("red.tif"))
        item["assets"]["red"]["href"]="https://elsewhere.example/red.tif"
        with self.assertRaises(DataError): reader.url(item,"B04")

    def test_tropomi_request_sets_min_qa_and_retains_negative_and_zero(self):
        spec=SENTINELS["sentinel5p"]
        grid=analysis_grid(RING,7000,"EPSG:32645")
        crs,shape,tr,aoi,_=grid
        data=np.full((2,*shape),0,dtype="float32")
        data[1,aoi]=1
        yy,xx=np.argwhere(aoi)[0]
        data[0,yy,xx]=-.00001
        with MemoryFile() as m:
            with m.open(driver="GTiff",width=shape[1],height=shape[0],count=2,dtype="float32",transform=tr,crs=crs) as f:
                f.write(data)
            got,valid=parse_process(m.read(),grid,spec)
        self.assertEqual(int(valid.sum()),int(aoi.sum()))
        self.assertLess(got[0,yy,xx],0)
        self.assertTrue((got[0][aoi]==0).any())
        self.assertTrue(np.isnan(got[0][~aoi]).all())
        req=process_request(grid,spec,START,END)
        self.assertEqual(req["input"]["data"][0]["processing"]["minQa"],75)
        self.assertTrue(req["input"]["bounds"]["properties"]["crs"].endswith("/32645"))

    def test_catalog_only_is_not_a_raster_success_and_strips_asset_urls(self):
        items=[{"id":"test-item","properties":{"datetime":"2026-12-02T01:02:03Z"},
                "assets":{"a":{"href":"https://example.test/?salt=secret"}}}]
        rows=catalog_rows(items,"Copernicus")
        self.assertNotIn("secret",json.dumps(rows))
        with TemporaryDirectory() as d, patch("additional_sources.sentinel_catalog",return_value=rows), patch.dict(os.environ,{},clear=True):
            out=Exports(d)
            sentinel(requests.Session(),AREA,RING,type("Args",(),{"lookback_days":10})(),out,END,"sentinel3",{})
            self.assertEqual(out.layers["sentinel3"]["status"],"catalog_only")
            self.assertEqual([f["format"] for f in out.layers["sentinel3"]["files"]],["JSON"])

    def test_isro_bearer_is_not_written(self):
        item={"id":"scene","collection":ISRO_COLLECTIONS[0],"properties":{}}
        with TemporaryDirectory() as d, patch.dict(os.environ,{"BHOONIDHI_ACCESS_TOKEN":"test-token"}), patch(
                "additional_sources.bounded_request",return_value=json.dumps({"features":[item]}).encode()) as request:
            out=Exports(d)
            isro(requests.Session(),AREA,RING,type("Args",(),{"lookback_days":10})(),out,END)
            self.assertEqual(out.layers["isro"]["status"],"catalog_only")
            self.assertNotIn("test-token",json.dumps(out.layers))
            self.assertEqual(request.call_args.kwargs["headers"]["Authorization"],"Bearer test-token")

    def test_google_maps_is_only_a_link(self):
        with TemporaryDirectory() as d:
            out=Exports(d)
            googlemaps(AREA,out)
            self.assertEqual(out.layers["googlemaps"]["status"],"reference_only")
            self.assertIn("basemap=satellite",out.layers["googlemaps"]["url"])
            self.assertEqual(list(out.directory.iterdir()),[])

    def test_cdse_credentials_exchange_is_reused(self):
        with patch.dict(os.environ,{"CDSE_CLIENT_ID":"account","CDSE_CLIENT_SECRET":"test-password"}), patch(
                "additional_sources.bounded_request",return_value=b'{"access_token":"fictional-token"}') as req:
            state={}
            self.assertEqual(cdse_token(requests.Session(),state),"fictional-token")
            self.assertEqual(cdse_token(requests.Session(),state),"fictional-token")
            self.assertEqual(req.call_count,1)

if __name__=="__main__":
    unittest.main()
