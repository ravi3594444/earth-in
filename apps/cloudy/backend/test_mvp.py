import json
import os
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from cloudy.agent import DEFAULT_BBOX, Satellite, bounds, collect_live, reduce_report
from cloudy.browser import START, allowed, bulletin_link, browse_purnea, lookup_in_page, issue_date
from cloudy.cli import run_turn
from cloudy.papers import find
from cloudy.scripted import Scripted

class EvidenceTests(unittest.TestCase):
    def test_keep_coverage_calibration_and_single_date(self):
        d=json.loads(Path("cloudy/fixtures/purnea.json").read_text())
        v=reduce_report(d,"saved_live_fixture")
        self.assertEqual(v["vegetation"]["mean_ndvi"],.313347)
        self.assertEqual(v["vegetation"]["usable_pct"],100.0)
        self.assertIn("unverified",v["vegetation"]["weekly_change"])
        self.assertIsNone(v["surface_water"]["flood_confirmed"])
        self.assertNotEqual(v["modeled_topsoil"]["status"],"ok")

    def test_reject_bad_coverage_and_tampered_source(self):
        d=json.loads(Path("cloudy/fixtures/purnea.json").read_text())
        for k,value in [("valid_ndvi_pct_of_area",101),("item_url","http://localhost/")]:
            bad={**d,"vegetation":{**d["vegetation"],k:value}}
            self.assertEqual(reduce_report(bad,"live")["vegetation"]["status"],"unavailable")

    def test_zero_does_not_replace_missing(self):
        self.assertNotIn("mean_ndvi",reduce_report({},"live")["vegetation"])

    def test_bounds_reject_oversized_invalid_and_non_finite(self):
        for bbox in [(87,25,88,26),(87,25,86,26),(87,float("nan"),87.1,25.1)]:
            with self.assertRaises(ValueError): bounds(bbox)

    def test_earth_in_not_configured(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIsNone(collect_live(DEFAULT_BBOX)[0])

    def test_process_adapter_accepts_partial_json_and_excludes_model_keys(self):
        with TemporaryDirectory() as d, patch.dict(os.environ,{"EARTH_IN_DIR":d,"DEEPSEEK_API_KEY":"test-only"}):
            Path(d,"area_data.py").write_text(
                'import sys,json,os; from pathlib import Path\n'
                'assert "DEEPSEEK_API_KEY" not in os.environ\n'
                'assert "--bbox" in sys.argv and "--satellite-provider" in sys.argv\n'
                'Path(sys.argv[sys.argv.index("--out")+1]).write_text(json.dumps({"vegetation":{"status":"unavailable"}}))\n'
                'raise SystemExit(3)\n'
            )
            data,error=collect_live(DEFAULT_BBOX)
            self.assertIsNone(error)
            self.assertEqual(data["vegetation"]["status"],"unavailable")

    def test_hindi_issue_date_not_first_forecast_date(self):
        doc="िदनांक : 18-12-2026\nजारी करनेका िदन :2026-12-18\n2026-12-19"
        self.assertEqual(issue_date(doc).isoformat(),"2026-12-18")
        self.assertIsNone(issue_date("issued on 2026-12-18\ndate of issue: 2026-12-19"))
        self.assertIsNone(issue_date("forecast 2026-12-19"))

    def test_allowlist_and_district_are_exact(self):
        self.assertTrue(allowed(START))
        for url in ("http://mausam.imd.gov.in/x","https://mausam.imd.gov.in.evil.test/",
                    "https://127.0.0.1","https://evil.test@mausam.imd.gov.in/",
                    "https://mausam.imd.gov.in:444/"):
            self.assertFalse(allowed(url))
        self.assertFalse(bulletin_link("https://imdagrimet.gov.in/Services/DistrictBulletin.php?state=Bihar&district=Patna"))

class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_adk_runner_uses_two_tools(self):
        result=await run_turn("Purnea evidence and advisory",model=Scripted(model="fixture-only"),fixture=True)
        self.assertEqual([x["tool"] for x in result["tool_results"]],
                         ["get_area_evidence","look_up_purnea_advisory"])
        self.assertEqual(result["mode"],"fixture")
        self.assertIn("One scene cannot establish a weekly change",result["answer"])

    async def test_browser_without_credentials_is_unavailable(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual((await browse_purnea())["status"],"unavailable")

    async def test_browser_consumes_observed_public_bulletin_only(self):
        page=MagicMock()
        page.url=START
        page.goto=AsyncMock()
        page.evaluate=AsyncMock(return_value={"links":[["Purnea", "https://imdagrimet.gov.in/Services/DistrictBulletin.php?state=Bihar&district=Purnea"]],"selects":[]})
        with patch("cloudy.browser.extract_bulletin",new_callable=AsyncMock,return_value={"status":"ok"}) as x:
            self.assertEqual((await lookup_in_page(None,"test",page))["status"],"ok")
            x.assert_awaited_once()

    async def test_paper_lookup_cannot_send_free_text(self):
        self.assertEqual((await find("private field name","irrigation"))["status"],"unsupported")
