from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import earth_monitor as m

NOW = datetime(2026, 4, 9, 4, tzinfo=timezone.utc)

def example():
    return {
        "weather_soil":{"weather":{"forecast":{"status":"ok","kind":"provider_forecast","mode":"provider_live","days":[
            {"date":"2026-04-10","complete_day":True,"rain_mm":9,"thunderstorm_signal":False}]}}},
        "farmer":{"logs":{"field_id":"field-7","events":[
            {"kind":"pest","occurred_at":"2026-04-07T09:00:00Z","details":{}},
            {"kind":"watering","occurred_at":"2026-04-09T03:00:00Z","details":{}}]}}}

class EngineTests(unittest.TestCase):
    def test_advice_requires_evidence(self):
        ctx = {"as_of":"2026-04-09","offline":False,"options":{"harvest_ready":True,"irrigation_rain_threshold_mm":5}}
        output = m.decide(example(),ctx,NOW)
        self.assertEqual({r["type"] for r in output["recommendations"]},{"harvest_review","irrigation_review","pest_review"})
        self.assertTrue(all(r["requires_human_review"] for r in output["recommendations"]))
        ctx["offline"] = True
        self.assertEqual([r["type"] for r in m.decide(example(),ctx,NOW)["recommendations"]],["pest_review"])
        ctx["as_of"] = "2026-01-01"
        self.assertEqual(m.decide(example(),ctx,NOW)["status"],"skipped")

    def test_replay_invalid_and_partial_not_operational(self):
        ctx = {"as_of":"2026-04-09","offline":False,"options":{"harvest_ready":True,"irrigation_rain_threshold_mm":5}}
        for field,value in (("mode","supplied_export"),("status","partial")):
            levels = example()
            levels["weather_soil"]["weather"]["forecast"][field] = value
            self.assertEqual([o["type"] for o in m.decide(levels,ctx,NOW)["recommendations"]],["pest_review"])

    def test_offline_and_matching_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            source = Path(__file__).with_name("purnea-bihar.json").resolve()
            (p/"conf.json").write_text(json.dumps({"inputs":{"core_json":str(source)}}))
            args = m.parser().parse_args(["--bbox","87.3131227","25.6173312","87.6331227","25.9373312",
                "--offline","--as-of","2026-12-05","--layers","core","--config",str(p/"conf.json")])
            with patch("requests.sessions.Session.request",side_effect=AssertionError("network not allowed")):
                data = m.run(args)
            self.assertEqual(data["layers"]["core"]["status"],"ok")
            self.assertAlmostEqual(data["layers"]["core"]["vegetation"]["mean_ndvi"],.364182)
            args.bbox = [1,2,3,4]
            self.assertEqual(m.run(args)["layers"]["core"]["status"],"error")

    def test_commercial_gate_and_error_privacy(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/"c.json"
            p.write_text('{"options":{"research_mode":true}}')
            with self.assertRaises(ValueError):
                m.config(p)
        def failure():
            raise ValueError("https://provider.example/?key=abc123")
        self.assertNotIn("abc123",json.dumps(m.guarded(failure)))

    def test_all_adapter_demo_in_one_offline_report(self):
        from mvp_demo import BBOX, write_demo
        with tempfile.TemporaryDirectory() as temp:
            cfg = write_demo(Path(temp)/"demo")
            args = m.parser().parse_args(["--bbox",*map(str,BBOX),"--offline","--config",str(cfg)])
            with patch("requests.sessions.Session.request",side_effect=AssertionError("network not allowed")):
                output = m.run(args)
            layers = output["layers"]
            self.assertEqual(set(layers),{"core",*m.ADAPTERS})
            self.assertEqual(layers["core"]["status"],"ok")
            self.assertTrue(all(layers[k]["status"] == "partial" for k in m.ADAPTERS))
            self.assertEqual(layers["weather_soil"]["weather"]["forecast"]["status"],"ok")
            self.assertEqual(layers["network"]["data"]["mobile_cells"]["observed_cells"],2)
            self.assertEqual(layers["farmer"]["logs"]["field_id"],"synthetic-field")
            self.assertEqual([r["type"] for r in output["recommendations"]["recommendations"]],["pest_review"])
