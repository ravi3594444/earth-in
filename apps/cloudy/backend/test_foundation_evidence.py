"""Ticket 1: independent expected values; no LLM oracle."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from cloudy.foundation.evidence import (
    AdmissionContext,
    AdmissionError,
    EvidenceReceipt,
    derive_claim,
)

NOW = datetime(2026, 12, 24, 8, tzinfo=UTC)
DATE = NOW - timedelta(days=2)
TENANT, AREA, RUN = uuid4(), uuid4(), uuid4()
DIGEST = "a" * 64


def context(**changes):
    data = dict(tenant_id=TENANT, run_id=RUN, area_version_id=AREA,
                geometry_sha256=DIGEST, now=NOW, strict_as_of=NOW,
                scope="region", commercial=True)
    return AdmissionContext(**(data | changes))


def receipt(**changes):
    data = dict(
        tenant_id=TENANT, run_id=RUN, area_version_id=AREA, geometry_sha256=DIGEST,
        evidence_id=uuid4(), metric="mean_ndvi", value=0.313, unit="1",
        kind="observation", dataset="sentinel-2-l2a", asset_id="s2-test",
        revision="v1", asset_sha256="b" * 64, license_class="commercial_ok",
        observed_at=DATE, available_at=DATE, retrieved_at=NOW,
        scope="region", quality="usable", calibrated=True,
        native_spacing_m=10, output_spacing_m=10, native_support_verified=False,
        usable_cells=150, total_cells=200,
    )
    return EvidenceReceipt(**(data | changes))


def test_server_derives_exact_value_and_coverage():
    r = receipt()
    claim = derive_claim(context(), r)
    assert claim.value == 0.313
    assert claim.coverage_fraction == 0.75
    assert claim.evidence_id == r.evidence_id
    assert "0.313" in claim.text and "2026-12-22" in claim.text
    assert "region" in claim.text


@pytest.mark.parametrize("changes", [
    {"tenant_id": uuid4()}, {"run_id": uuid4()}, {"area_version_id": uuid4()},
    {"geometry_sha256": "c" * 64}, {"available_at": None},
    {"available_at": NOW + timedelta(seconds=1)},
    {"observed_at": NOW + timedelta(days=1)},
    {"license_class": "research_only"}, {"calibrated": False},
    {"output_spacing_m": 2.5}, {"scope": "field"},
    {"quality": "unknown", "value": None},
])
def test_unsafe_evidence_is_not_publishable(changes):
    with pytest.raises(AdmissionError):
        derive_claim(context(), receipt(**changes))


@pytest.mark.parametrize("changes", [
    {"value": 1.1}, {"value": float("nan")}, {"unit": "%"},
    {"usable_cells": 201}, {"total_cells": 0}, {"usable_cells": 0},
    {"value": None}, {"unknown_model_field": "ignored?"},
    {"dataset": "google-map-preview"}, {"native_support_verified": True},
    {"observed_at": datetime(2026, 12, 22)},
])
def test_inconsistent_contract_rejected(changes):
    with pytest.raises(ValidationError):
        receipt(**changes)


def test_field_claim_needs_independently_verified_native_support():
    c = context(scope="field")
    with pytest.raises(AdmissionError):
        derive_claim(c, receipt(scope="field"))
    r = receipt(scope="field", native_support_verified=True, native_support_proof_sha256="d"*64)
    assert derive_claim(c, r).scope == "field"


def test_noncommercial_request_may_use_research_only():
    r = receipt(license_class="research_only")
    assert derive_claim(context(commercial=False), r).value == .313


def test_candidate_water_not_confirmed_flood():
    r = receipt(metric="water_candidate_fraction", value=.08, unit="1")
    claim = derive_claim(context(), r)
    assert claim.value == .08
    assert "candidate" in claim.text.lower()
    assert "not confirmed flooding" in claim.text


def test_forecast_not_observation():
    future = NOW + timedelta(days=1)
    r = receipt(metric="temperature_c", value=22, unit="degC", kind="forecast", dataset="openweather",
                issued_at=DATE, valid_from=NOW, valid_to=future,
                native_spacing_m=None, output_spacing_m=None,
                usable_cells=None, total_cells=None, calibrated=False)
    assert "forecast" in derive_claim(context(), r).text.lower()
    with pytest.raises(ValidationError):
        receipt(metric="temperature_c", value=22, unit="degC", kind="forecast")


def test_future_observation_never_allowed_even_without_cutoff():
    with pytest.raises(AdmissionError):
        derive_claim(context(strict_as_of=None), receipt(observed_at=NOW + timedelta(days=1)))

def test_one_day_late_availability_cannot_be_repaired_by_retrieval():
    cutoff = NOW - timedelta(days=1)
    r = receipt(available_at=NOW-timedelta(hours=1))
    with pytest.raises(AdmissionError,match="cutoff"):
        derive_claim(context(strict_as_of=cutoff),r)


def test_unknown_license_not_allowed_even_for_noncommercial():
    with pytest.raises(AdmissionError,match="license"):
        derive_claim(context(commercial=False),receipt(license_class="unknown"))


def test_observed_temperature_cannot_be_published_as_field_measurement():
    r = receipt(metric="temperature_c", value=22, unit="degC", dataset="openweather",
                scope="field",native_support_verified=True,native_support_proof_sha256="d"*64)
    with pytest.raises(AdmissionError,match="field measurement"):
        derive_claim(context(scope="field"),r)
