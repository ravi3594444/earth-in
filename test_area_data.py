from argparse import Namespace
import json
import os
import tempfile
import unittest
from datetime import date, datetime, UTC
from pathlib import Path
from unittest.mock import patch

import numpy as np
import area_data as a

class PipelineTests(unittest.TestCase):
    def test_ndvi_masks_cloud_water_nodata_and_applies_offsets(self):
        scl=np.array([[4,5,6,8,0,4,4,4]])
        red=np.array([[2000,3000,9999,2000,2000,0,2000,2000]])
        nir=np.array([[5000,3000,9999,5000,5000,5000,5000,5000]])
        roi=np.array([[True,True,True,True,True,True,True,False]])
        v=a.optical_numbers(scl,red,nir,roi,-1000,-1000,10000,.5)
        self.assertEqual(v,dict(total=7,observed=5,water=1,valid_ndvi=3,observed_land=4,mean=.4,green=2))

    def test_radius_has_a_circle_mask_and_area_is_bounded(self):
        args=Namespace(area=None,bbox=None,center=(25.77,87.47),radius_km=2,label="test")
        info,ring=a.build_area(args,None)
        _,shape,_,mask,res=a.analysis_grid(ring,20)
        self.assertLess(int(mask.sum()),shape[0]*shape[1])
        self.assertAlmostEqual(mask.sum()*res**2/1e6,np.pi*4,delta=.08)
        with self.assertRaises(a.DataError): a.bbox_value([2,20,1,30])
        with self.assertRaises(a.DataError): a.bbox_value([2,float("nan"),3,30])

    def test_cloudy_newer_scene_is_skipped_by_local_coverage(self):
        t=(2,2)
        good=np.array([[4,4],[5,6]])
        cloudy=np.array([[8,8],[5,6]])
        f=[{"id":n,"properties":{"datetime":d,"eo:cloud_cover":c,"s2:processing_baseline":"05.13"},
            "assets":dict(SCL={},B04={},B08={})} for n,d,c in [
            ("current","2026-12-05T00:00:00Z",1),("older","2026-12-04T00:00:00Z",30)]]
        args=Namespace(resolution_m=20,lookback_days=30,as_of=date(2026,12,5),min_coverage=.8,green_threshold=.5)
        def read(self,item,key,grid,dtype,nodata):
            if key=="SCL": return cloudy if item["id"]=="current" else good
            return np.full(t,2000 if key=="B04" else 5000)
        with patch.object(a,"analysis_grid",return_value=(None,t,None,np.ones(t,dtype=bool),20)),              patch.object(a,"stac_items",return_value=f),patch.object(a.SignedAssets,"raster",read),              patch.object(a,"calibration",return_value=(-1000,-1000,10000,"test")):
            veg,water,e=a.satellite(None,{"bbox":[0,0,1,1]},None,args,datetime(2026,12,5,tzinfo=UTC))
        self.assertEqual(veg["scene_id"],"older")
        self.assertEqual(veg["mean_ndvi"],.6)
        self.assertEqual(water["water_pct_of_observed"],25)
        self.assertIsNone(water["flood_confirmed"])
        self.assertIn("below",e["examined_scenes"][0]["decision"])

    def test_named_geocoder_repeats_use_cache(self):
        row={"lat":"25.777","lon":"87.47","boundingbox":["25.6","25.9","87.3","87.6"]}
        with tempfile.TemporaryDirectory() as d,patch.object(a,"get_json",return_value=[row]) as g:
            cache=Path(d)/"cache.db"
            self.assertEqual(a.geocode(None,"Purnea, Bihar",a.OSM,True,cache),(row,False))
            self.assertEqual(a.geocode(None,"Purnea, Bihar",a.OSM,True,cache),(row,True))
            self.assertEqual(g.call_count,1)
            with self.assertRaisesRegex(a.DataError,"opt-in"):
                a.geocode(None,"Purnea, Bihar",a.OSM,False,cache)

    def test_weather_is_optional_and_secret_is_not_serialized(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(a.weather(None,{},False)["status"],"skipped")
        with patch.dict(os.environ,{"OPENWEATHER_API_KEY":"example-only"},clear=True):
            current={"dt":0,"main":{"temp":21.5,"humidity":71},"weather":[{"description":"clear"}]}
            series=[{"dt":i*10800,"main":{"temp_min":20,"temp_max":22},"rain":{"3h":.2}} for i in range(40)]
            with patch.object(a,"get_json",side_effect=[current,{"list":series}]):
                result=a.weather(None,{"center":[25,87]},False)
            self.assertEqual(len(result["forecast_days"]),5)
            self.assertEqual(result["forecast_days"][0]["rain_mm"],1.6)
            self.assertNotIn("example-only",json.dumps(result))

    def test_soil_rest_units_are_not_area_averages(self):
        layers=[]
        for k,v in [("clay",280),("sand",220),("soc",115)]:
            layers.append({"name":k,"unit_measure":{"d_factor":10},"depths":[{"label":"0-5cm","values":{"mean":v}}]})
        with patch.object(a,"get_json",return_value={"properties":{"layers":layers}}):
            w=a.soil_point(None,{"center":[25,87]})
        self.assertEqual(w["properties"]["clay"]["mean"],28)
        self.assertEqual(w["properties"]["soc"]["unit"],"g/kg")
        self.assertIn("not an area mean",w["scope"])

    def test_saved_proof_numbers_match_summary(self):
        path=Path(__file__).with_name("purnea-bihar.json")
        if not path.exists():
            self.skipTest("Live proof not bundled")
        p=json.loads(path.read_text())
        self.assertEqual(p["status"],"ok")
        self.assertEqual(p["summary"],a.make_summary(p["area"],p["vegetation"],p["surface_water"],p["soil"],p["weather"]))
        v,w=p["vegetation"],p["surface_water"]
        self.assertEqual(v["green_pct"],a.ratio(v["green_pixels"],v["ndvi_valid_land_pixels"]))
        self.assertEqual(w["water_pct_of_observed"],a.ratio(w["water_pixels"],w["observed_pixels"]))
        self.assertIsNone(w["flood_confirmed"])
        self.assertGreaterEqual(w["total_area_pixels"],w["observed_pixels"])
        for val in p["soil"]["sources"].values():
            self.assertEqual(len(val["subset_sha256"]),64)

if __name__=="__main__":
    unittest.main()
