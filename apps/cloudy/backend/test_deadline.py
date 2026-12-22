"""Regression tests for the live HTTP -> ADK deadline and optional worker."""
import asyncio
import json
import os
import time
import unittest
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

from fastapi.testclient import TestClient
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import PrivateAttr

from cloudy.cli import run_turn
from cloudy.web import app


class WaterModel(BaseLlm):
    _step: int = PrivateAttr(default=0)

    async def generate_content_async(self, llm_request, stream=False):
        self._step += 1
        if self._step <= 2:
            part = types.Part(function_call=types.FunctionCall(
                name=("get_area_evidence", "get_optical_water_index")[self._step - 1], args={}))
        else:
            part = types.Part(text="One observation. New flooding is not confirmed.")
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


class SlowModel(BaseLlm):
    _step: int = PrivateAttr(default=0)

    async def generate_content_async(self, llm_request, stream=False):
        self._step += 1
        if self._step == 1:
            part = types.Part(function_call=types.FunctionCall(name="get_area_evidence", args={}))
            yield LlmResponse(content=types.Content(role="model", parts=[part]))
        else:
            await asyncio.sleep(15)


class DeadlineTests(unittest.TestCase):
    data: ClassVar[dict] = {"area_id": "purnea-public", "question": "What can you say about surface water?"}
    fixture: ClassVar[dict] = json.loads((Path(__file__).parent / "cloudy/fixtures/purnea.json").read_text())
    env: ClassVar[dict] = {"CLOUDY_PREVIEW_MODE": "live", "EARTH_IN_DIR": "fixture-only",
           "GOOGLE_API_KEY": "fixture-only", "CLOUDY_MODELS_HF_TOKEN": "fixture-only",
           "CLOUDY_API_ONLY": "1"}

    def test_slow_primary_preserves_evidence_skips_optional_worker(self):
        slow = False

        def collect(*args, **kwargs):
            nonlocal slow
            slow = True
            return self.fixture, None

        def clock():
            return time.monotonic() + (185 if slow else 0)

        async def run(question, **kwargs):
            return await run_turn(question, model=WaterModel(model="scripted-test"),
                                  allow_browser=False, timeout_seconds=210)

        with patch.dict(os.environ, self.env, clear=True), \
             patch("cloudy.agent.collect_live", side_effect=collect), \
             patch("cloudy.agent.monotonic", side_effect=clock, create=True), \
             patch("cloudy.geospatial.optical.water_for_scene", return_value={"status":"unavailable","reason":"forced worker failure"}) as water, \
             patch("cloudy.web.run_turn", side_effect=run), TestClient(app) as client:
            result = client.post("/api/cloudy/ask", json=self.data)
            self.assertEqual(result.status_code, 200, result.text)
            water.assert_not_called()
            body = result.json()
            self.assertTrue(body["partial"])
            self.assertIn("partial", body["answer"].lower())
            self.assertIn("MNDWI", body["answer"])
            self.assertTrue(any(x["name"] == "Sentinel-2 NDVI" for x in body["evidence"]))
            self.assertFalse(any("MNDWI" in x["name"] for x in body["evidence"]))

    def test_model_deadline_returns_dated_evidence_not_fake_model_answer(self):
        async def run(question, **kwargs):
            return await run_turn(question, model=SlowModel(model="scripted-test"),
                                  allow_browser=False, timeout_seconds=4.0)

        with patch.dict(os.environ, self.env, clear=True), \
             patch("cloudy.agent.FINAL_RESERVE_SECONDS", .25), \
             patch("cloudy.agent.collect_live", return_value=(self.fixture, None)), \
             patch("cloudy.web.run_turn", side_effect=run), TestClient(app) as client:
            start = time.monotonic()
            result = client.post("/api/cloudy/ask", json=self.data)
            self.assertLess(time.monotonic() - start, 8)
            self.assertEqual(result.status_code, 200, result.text)
            body = result.json()
            self.assertTrue(body["partial"])
            self.assertIn("partial", body["answer"].lower())
            self.assertIn("0.313", body["answer"])
            self.assertIn("2026-12-17", body["answer"])
            self.assertTrue(any(x["name"] == "Sentinel-2 NDVI" for x in body["evidence"]))

    def test_no_satellite_before_deadline_does_not_invent_partial(self):
        async def run(question, **kwargs):
            return await run_turn(question, model=SlowModel(model="scripted-test"),
                                  allow_browser=False, timeout_seconds=4.0)
        with patch.dict(os.environ, self.env, clear=True), \
             patch("cloudy.agent.FINAL_RESERVE_SECONDS", .25), \
             patch("cloudy.agent.collect_live", return_value=(None, "forced missing scene")), \
             patch("cloudy.web.run_turn", side_effect=run), TestClient(app) as client:
            result = client.post("/api/cloudy/ask", json=self.data)
            self.assertEqual(result.status_code, 503)
            self.assertNotIn("0.313", result.text)

    def test_failed_optional_worker_returns_partial_without_fake_citation(self):
        async def run(question, **kwargs):
            return await run_turn(question, model=WaterModel(model="scripted-test"), allow_browser=False)
        with patch.dict(os.environ, self.env, clear=True), \
             patch("cloudy.agent.collect_live", return_value=(self.fixture, None)), \
             patch("cloudy.geospatial.optical.water_for_scene", return_value={"status":"unavailable","reason":"forced timeout"}) as worker, \
             patch("cloudy.web.run_turn", side_effect=run), TestClient(app) as client:
            result = client.post("/api/cloudy/ask", json=self.data)
            self.assertEqual(result.status_code, 200, result.text)
            worker.assert_called_once()
            body=result.json()
            self.assertTrue(body["partial"])
            self.assertIn("MNDWI was unavailable", body["answer"])
            self.assertTrue(any(x["name"]=="Sentinel-2 NDVI" for x in body["evidence"]))
            self.assertFalse(any("MNDWI" in x["name"] for x in body["evidence"]))

    def test_cancelled_waiter_cannot_start_second_physical_worker(self):
        from cloudy.agent import (
            _EARTH_WORKER,
            _WATER_WORKER,
            bounded_collect,
            bounded_water,
        )
        _EARTH_WORKER.acquire()
        _WATER_WORKER.acquire()
        try:
            with patch("cloudy.agent.collect_live") as collect, patch("cloudy.geospatial.optical.water_for_scene") as worker:
                self.assertIsNone(bounded_collect((1,1,2,2))[0])
                self.assertEqual(bounded_water("dummy",(1,1,2,2))["status"], "unavailable")
                collect.assert_not_called()
                worker.assert_not_called()
        finally:
            _WATER_WORKER.release()
            _EARTH_WORKER.release()
