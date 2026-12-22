import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
from cloudy.agent import make_agent
from cloudy.scripted import Scripted
from cloudy.web import sources
from cloudy.geospatial.optical import water_for_scene

class GeoTool(unittest.IsolatedAsyncioTestCase):
    def test_fixture_has_no_live_worker(self):
        with patch.dict(os.environ,{"CLOUDY_MODELS_HF_TOKEN":"fixture-only"}):
            a=make_agent(model=Scripted(model="fixture-only"),fixture=True)
            self.assertNotIn("get_optical_water_index",[t.__name__ for t in a.tools])
    def test_no_token_no_model_tool(self):
        with patch.dict(os.environ,{},clear=True):
            a=make_agent(model=Scripted(model="fixture-only"))
            self.assertNotIn("get_optical_water_index",[t.__name__ for t in a.tools])
    async def test_live_cache_and_no_fake_data(self):
        with patch.dict(os.environ,{"CLOUDY_MODELS_HF_TOKEN":"fixture-only"}):
            a=make_agent(model=Scripted(model="fixture-only"))
            t=next(t for t in a.tools if t.__name__=="get_optical_water_index")
            c=SimpleNamespace(state={})
            self.assertEqual((await t(c))["status"],"unavailable")
            c.state["temp:earth_result"]={"mode":"live","vegetation":{"status":"ok","scene_id":"S2C_T45RWJ_20261217T045343_L2A"}}
            data={"status":"ok","water_pixels":12,"flood_confirmed":None}
            with patch("cloudy.geospatial.optical.water_for_scene",return_value=data) as w:
                self.assertEqual(await t(c),data);self.assertEqual(await t(c),data);w.assert_called_once()
    def test_citation(self):
        d={"status":"ok","source_url":"https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/a","captured_at":"2026-12-17T00:00:00Z"}
        r=sources([{"tool":"get_optical_water_index","evidence":d}])
        self.assertEqual(r[0]["date"],"2026-12-17")
        self.assertIn("not confirmed flooding",r[0]["note"])
    def test_area_worker_failure_is_unavailable(self):
        with patch.dict(os.environ,{"CLOUDY_MODELS_HF_TOKEN":"fixture-only"}),patch("cloudy.geospatial.optical.request_area",side_effect=RuntimeError):
            r=water_for_scene("dummy",(1,1,2,2));self.assertEqual(r["status"],"unavailable")
if __name__=="__main__":unittest.main()
