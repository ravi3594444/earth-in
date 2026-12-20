import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from cloudy.cutoff import StampedEvidence, allowed_in_replay
from cloudy.web import app

class CutoffTests(unittest.TestCase):
    cutoff = "2022-09-16T23:59:59Z"

    def test_nasa_and_dwr_retrospectives_are_blocked(self):
        for when in ["2022-10-03T00:00:00Z","2022-10-22T00:00:00Z"]:
            self.assertFalse(allowed_in_replay(StampedEvidence("document",when), self.cutoff))

    def test_old_observation_released_later_is_blocked(self):
        self.assertFalse(allowed_in_replay(StampedEvidence("observation",
            "2022-10-03T00:00:00Z","2022-09-16T17:00:00Z"), self.cutoff))

    def test_unknown_or_unversioned_document_dates_are_blocked(self):
        for when in [None,"2022-09-01","not a date"]:
            self.assertFalse(allowed_in_replay(StampedEvidence("document",when), self.cutoff))

    def test_contemporary_record_passes_and_forecast_uses_issue_time(self):
        ts="2022-09-15T12:00:00Z"
        self.assertTrue(allowed_in_replay(StampedEvidence("document",ts), self.cutoff))
        self.assertTrue(allowed_in_replay(StampedEvidence("forecast",ts,issued_at=ts), self.cutoff))
        self.assertFalse(allowed_in_replay(StampedEvidence("forecast",ts), self.cutoff))

class WebTests(unittest.TestCase):
    data={"question":"What changed?","area_id":"purnea-public"}

    def test_same_origin_app_calls_real_adk_fixture_and_has_evidence(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/").status_code, 200)
            result=client.post("/api/cloudy/ask",json=self.data).json()
        self.assertEqual(result["mode"],"saved_demo")
        self.assertIn("0.313",result["answer"])
        self.assertIn("cannot establish a weekly change",result["answer"])
        self.assertEqual(result["evidence"][0]["date"],"2026-12-17")

    def test_farm_polygon_and_historical_requests_not_silently_accepted(self):
        with TestClient(app) as client:
            for data in [{**self.data,"area_id":"my-farm"},{**self.data,"as_of":"2022-09-16"}]:
                self.assertEqual(client.post("/api/cloudy/ask",json=data).status_code,422)

    def test_cross_site_rejected(self):
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/cloudy/ask",json=self.data,
                headers={"Origin":"https://other.example"}).status_code,403)

    def test_live_without_config_does_not_substitute_saved_report(self):
        with patch.dict(os.environ,{"CLOUDY_PREVIEW_MODE":"live"},clear=True), TestClient(app) as client:
            r=client.post("/api/cloudy/ask",json=self.data)
        self.assertEqual(r.status_code,503)
        self.assertNotIn("0.313",r.text)

class LiveDataMappingTests(unittest.TestCase):
    def test_forecast_days_from_earth_in_are_forwarded(self):
        from cloudy.agent import reduce_report
        forecast_days=[{"day":1,"samples":8,"rain_mm":0.0}]
        data={"weather":{"status":"ok","current":{"temperature_c":20},"forecast_days":forecast_days}}
        self.assertEqual(reduce_report(data,"live")["weather"]["forecast"],forecast_days)
