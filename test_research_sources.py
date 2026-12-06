from datetime import UTC, date, datetime
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import rasterio as rio
from rasterio.io import MemoryFile
import requests

from area_data import RESEARCH_LABEL, DataError, analysis_grid, perimeter
from area_exports import Exports
from research_sources import daily_series, earthengine, openmeteo, planet, tile_geometry
from source_layers import add_layers

AREA={"center":[25.78,87.47],"bbox":[87.31,25.61,87.63,25.94]}
RING=perimeter(AREA["bbox"])
END=datetime(2026,12,6,tzinfo=UTC)
ARGS=SimpleNamespace(as_of=None,lookback_days=12,resolution_m=90)


class ResearchSourcesTests(unittest.TestCase):
    def test_selecting_research_provider_without_opt_in_fails_before_network(self):
        result=subprocess.run([sys.executable,"area_data.py","--center","25","87","--radius-km","2",
                               "--extra-layers","openmeteo"],capture_output=True,text=True)
        self.assertEqual(result.returncode,2)
        self.assertIn("require --research-mode",result.stderr)

    def test_default_all_does_not_contact_research_services(self):
        args=SimpleNamespace(as_of=None,extra_layers=["all"],research_mode=False)
        with TemporaryDirectory() as d, patch("source_layers.raster_layer"), patch("source_layers.power"), patch(
                "source_layers.fires"), patch("additional_sources.sentinel"), patch("additional_sources.viirs"), patch(
                "additional_sources.modis"), patch("additional_sources.isro"), patch("additional_sources.googlemaps"), patch(
                "research_sources.openmeteo") as meteo, patch("research_sources.earthengine") as ee, patch("research_sources.planet") as planet_mock:
            add_layers(requests.Session(),AREA,RING,args,END,Exports(d))
            self.assertFalse(meteo.called or ee.called or planet_mock.called)

    def test_weather_historical_request_does_not_masquerade_as_forecast(self):
        payload={"daily":{"time":["2026-11-18","2026-11-19"],"temperature_2m_min":[0.0,None]},
                 "daily_units":{"temperature_2m_min":"°C"}}
        with TemporaryDirectory() as d, patch("research_sources.get_json",return_value=payload) as fetch:
            out=Exports(d)
            args=SimpleNamespace(as_of=date(2026,11,19),lookback_days=2)
            openmeteo(requests.Session(),AREA,RING,args,out,datetime(2026,11,20,tzinfo=UTC),END)
            self.assertEqual(out.layers["openmeteo"]["usage"],RESEARCH_LABEL)
            self.assertEqual(out.layers["openmeteo"]["products"]["forecast"]["status"],"skipped")
            self.assertEqual(fetch.call_count,1)
            self.assertIn("2026-11-18,0.0", (Path(d)/"openmeteo-history-daily.csv").read_text())

    def test_mismatched_weather_lengths_refused(self):
        with self.assertRaises(DataError):
            daily_series({"daily":{"time":["a","b"],"wind_speed":[1]}},"daily")

    def test_ground_area_capped_to_planet_browse_tile_limit(self):
        z,span,coords,(x0,y0,x1,y1)=tile_geometry(AREA["bbox"])
        self.assertLessEqual((x1-x0+1)*(y1-y0+1),9)
        self.assertLessEqual(z,15)

    def test_planet_ignores_provider_links_and_leaves_only_entitled_scene_metadata(self):
        item={"id":"ABC_123", "properties":{"acquired":"2026-12-01T01:02:03Z","cloud_cover":.03},
              "_links":{"assets":"https://example.invalid/?api_key=do-not-copy"}}
        with TemporaryDirectory() as d, patch.dict(os.environ,{"PLANET_API_KEY":"example-planet-key"}):
            out=Exports(d)
            def fake_network(session,method,url,label,cap,**kwargs):
                if method=="POST":
                    self.assertEqual(kwargs["auth"],("example-planet-key",""))
                    self.assertEqual(kwargs["json"]["filter"]["config"][-1]["config"],["assets:download"])
                    return json.dumps({"features":[item]}).encode()
                self.assertTrue(url.startswith("https://tiles1.planet.com/"))
                img=Image.new("RGBA",(256,256),(120,177,125,255))
                buf=io.BytesIO()
                img.save(buf,format="PNG")
                return buf.getvalue()
            with patch("research_sources.bounded_request",side_effect=fake_network) as req:
                planet(requests.Session(),AREA,RING,ARGS,out,END,END)
            self.assertEqual(out.layers["planet"]["status"],"ok")
            self.assertLessEqual(req.call_count,10)
            self.assertNotIn("example-planet-key",json.dumps(out.layers))
            self.assertNotIn("do-not-copy",(Path(d)/"planet-scene-catalog.json").read_text())

    def test_earthengine_masks_outside_and_keeps_valid_zero(self):
        grid=analysis_grid(RING,ARGS.resolution_m)
        crs,shape,affine,aoi,_=grid
        data=np.zeros((4,*shape),dtype="int16")
        y,x=np.argwhere(aoi)[0]
        data[:,y,x]=-9999
        with MemoryFile() as m:
            with m.open(driver="GTiff",count=4,dtype="int16",crs=crs,
                        transform=affine,height=shape[0],width=shape[1],nodata=-9999) as r:
                r.write(data)
            data_bytes=m.read()
        calls=[]
        mock_expr=SimpleNamespace()
        mock_expr.select=lambda _:mock_expr
        mock_expr.unmask=lambda _:mock_expr
        mock_expr.toInt16=lambda :mock_expr
        def compute(params):
            calls.append(params)
            return data_bytes
        fake=SimpleNamespace(Initialize=lambda **kw:None,Image=lambda _:mock_expr,data=SimpleNamespace(computePixels=compute))
        fake_google=SimpleNamespace(Credentials=lambda **kwargs:None)
        with TemporaryDirectory() as d, patch.dict(sys.modules,{"ee":fake,"google.oauth2.credentials":fake_google}), patch.dict(
                os.environ,{"EE_PROJECT":"research-example"},clear=True):
            out=Exports(d)
            earthengine(requests.Session(),AREA,RING,ARGS,out,END,END)
            self.assertEqual(calls[0]["fileFormat"],"GEO_TIFF")
            self.assertEqual(out.layers["earthengine"]["source_years"],[1984,2021])
            with rio.open(Path(d)/"earthengine-jrc-water-history.tif") as f:
                v=f.read(1,masked=True)
                self.assertEqual(v.count(),int(aoi.sum())-1)
                self.assertTrue((v.compressed()==0).all())

if __name__=="__main__":
    unittest.main()
