"""Admission and deterministic publication of trusted adapter receipts.

This module is not an endpoint. Only a server-side registry adapter may create
receipts; request/model bodies must never be treated as trusted receipts.
"""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    model_validator,
)

Scope = Literal["field", "region", "point"]
Metric = Literal["mean_ndvi", "water_candidate_fraction", "temperature_c",
                 "soil_clay_pct", "soil_sand_pct", "soil_soc_g_kg"]
Kind = Literal["observation", "forecast", "modeled"]
Digest = str

# A conservative initial allowlist; adding sources requires qualified adapters.
POLICY = {
    "mean_ndvi": ("1", -1, 1, {"sentinel-2-l2a", "hls"}, {"observation"}),
    "water_candidate_fraction": ("1", 0, 1, {"sentinel-2-l2a", "sentinel-1-rtc"}, {"observation"}),
    "temperature_c": ("degC", -100, 100, {"openweather"}, {"observation", "forecast"}),
    "soil_clay_pct": ("%", 0, 100, {"soilgrids"}, {"modeled"}),
    "soil_sand_pct": ("%", 0, 100, {"soilgrids"}, {"modeled"}),
    "soil_soc_g_kg": ("g/kg", 0, 1000, {"soilgrids"}, {"modeled"}),
}
OPTICAL = {"mean_ndvi", "water_candidate_fraction"}


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AdmissionContext(Contract):
    tenant_id: UUID
    run_id: UUID
    area_version_id: UUID
    geometry_sha256: Digest = Field(pattern=r"^[0-9a-f]{64}$")
    scope: Scope
    now: AwareDatetime
    strict_as_of: AwareDatetime | None = None
    commercial: bool = True

    @model_validator(mode="after")
    def check_cutoff(self):
        if self.strict_as_of is not None and self.strict_as_of > self.now:
            raise ValueError("cutoff is in the future")
        return self


class EvidenceReceipt(Contract):
    version: Literal["earth-evidence.v1"] = "earth-evidence.v1"
    evidence_id: UUID
    tenant_id: UUID
    run_id: UUID
    area_version_id: UUID
    geometry_sha256: Digest = Field(pattern=r"^[0-9a-f]{64}$")
    metric: Metric
    kind: Kind
    value: FiniteFloat | None
    unit: str
    dataset: str = Field(min_length=1, max_length=100)
    asset_id: str = Field(min_length=1, max_length=256)
    revision: str = Field(min_length=1, max_length=128)
    asset_sha256: Digest = Field(pattern=r"^[0-9a-f]{64}$")
    license_class: Literal["commercial_ok", "research_only", "unknown"]
    observed_at: AwareDatetime | None = None
    available_at: AwareDatetime | None = None
    retrieved_at: AwareDatetime
    issued_at: AwareDatetime | None = None
    valid_from: AwareDatetime | None = None
    valid_to: AwareDatetime | None = None
    scope: Scope
    quality: Literal["usable", "unknown"]
    calibrated: bool
    native_spacing_m: FiniteFloat | None = Field(default=None, gt=0)
    output_spacing_m: FiniteFloat | None = Field(default=None, gt=0)
    # A trusted, versioned adapter must prove physical support, not use a
    # blanket minimum pixel count. Otherwise no field-level claim.
    native_support_verified: bool = False
    native_support_proof_sha256: Digest | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    usable_cells: int | None = Field(default=None, ge=0, strict=True)
    total_cells: int | None = Field(default=None, gt=0, strict=True)

    @model_validator(mode="after")
    def check_consistency(self):
        unit, low, high, datasets, kinds = POLICY[self.metric]
        if self.unit != unit or self.dataset not in datasets or self.kind not in kinds:
            raise ValueError("metric, source, unit or kind mismatch")
        if (self.value is not None) != (self.quality == "usable"):
            raise ValueError("unknown data must have null value")
        if self.value is not None and not low <= self.value <= high:
            raise ValueError("measurement outside admitted range")
        if (self.usable_cells is None) != (self.total_cells is None):
            raise ValueError("coverage requires both counts")
        if self.total_cells is not None:
            if self.usable_cells > self.total_cells:
                raise ValueError("usable count exceeds total")
            if self.quality == "usable" and self.usable_cells == 0:
                raise ValueError("no usable cells")
        if self.metric in OPTICAL and self.quality == "usable":
            if self.native_spacing_m is None or self.output_spacing_m is None:
                raise ValueError("missing optical grid")
            if self.total_cells is None:
                raise ValueError("missing optical coverage")
        if self.native_support_verified != (self.native_support_proof_sha256 is not None):
            raise ValueError("native support proof digest required")
        if self.kind == "forecast":
            if not self.issued_at or not self.valid_from or not self.valid_to:
                raise ValueError("forecast interval required")
            if not self.issued_at <= self.valid_from < self.valid_to:
                raise ValueError("invalid forecast interval")
        elif self.observed_at is None or any(
            x is not None for x in (self.issued_at, self.valid_from, self.valid_to)
        ):
            raise ValueError("observation date required; forecast fields forbidden")
        return self


class AdmissionError(ValueError):
    """A receipt cannot support the requested claim."""


class Claim(Contract):
    version: Literal["earth-claim.v1"] = "earth-claim.v1"
    evidence_id: UUID
    metric: Metric
    kind: Kind
    scope: Scope
    value: FiniteFloat
    unit: str
    coverage_fraction: FiniteFloat | None
    date: AwareDatetime
    text: str


def derive_claim(ctx: AdmissionContext, receipt: EvidenceReceipt) -> Claim:
    """Return canonical values and deterministic text, never model-invented values."""
    if (
        receipt.tenant_id != ctx.tenant_id
        or receipt.run_id != ctx.run_id
        or receipt.area_version_id != ctx.area_version_id
        or receipt.geometry_sha256 != ctx.geometry_sha256
        or receipt.scope != ctx.scope
    ):
        raise AdmissionError("scope mismatch")
    if receipt.license_class == "unknown" or (
        ctx.commercial and receipt.license_class != "commercial_ok"
    ):
        raise AdmissionError("source license not eligible")
    if receipt.quality != "usable" or receipt.value is None:
        raise AdmissionError("insufficient evidence")
    if receipt.retrieved_at > ctx.now:
        raise AdmissionError("future retrieval")
    date: datetime = receipt.issued_at if receipt.kind == "forecast" else receipt.observed_at
    cutoff = ctx.strict_as_of or ctx.now
    if date > cutoff:
        raise AdmissionError("future observation or issue")
    if receipt.available_at is not None and not date <= receipt.available_at <= receipt.retrieved_at:
        raise AdmissionError("invalid availability chronology")
    if ctx.strict_as_of is not None and (
        receipt.available_at is None or receipt.available_at > cutoff
    ):
        raise AdmissionError("source revision not available at cutoff")
    if receipt.kind == "forecast" and receipt.valid_to <= cutoff:
        raise AdmissionError("expired forecast")
    if receipt.metric in OPTICAL:
        if not receipt.calibrated or receipt.output_spacing_m < receipt.native_spacing_m:
            raise AdmissionError("uncalibrated or enhanced imagery")
    if ctx.scope == "field" and not receipt.native_support_verified:
        raise AdmissionError("no verified native field support")
    # SoilGrids models and weather center readings are not parcel measurements.
    if ctx.scope == "field" and receipt.metric not in OPTICAL:
        raise AdmissionError("regional/model source cannot establish field measurement")
    coverage = (
        receipt.usable_cells / receipt.total_cells if receipt.total_cells is not None else None
    )
    label = {
        "mean_ndvi": "Mean NDVI",
        "water_candidate_fraction": "Surface water candidate fraction (not confirmed flooding)",
        "temperature_c": "Temperature forecast" if receipt.kind == "forecast" else "Dated temperature",
        "soil_clay_pct": "Modeled soil clay",
        "soil_sand_pct": "Modeled soil sand",
        "soil_soc_g_kg": "Modeled soil organic carbon",
    }[receipt.metric]
    text = f"{label}: {receipt.value:.6g} {receipt.unit} ({receipt.scope}; {date.date().isoformat()})"
    if receipt.kind == "forecast":
        text += f"; valid {receipt.valid_from.isoformat()} to {receipt.valid_to.isoformat()}"
    if coverage is not None:
        text += f"; {receipt.usable_cells}/{receipt.total_cells} cells usable"
    return Claim(
        evidence_id=receipt.evidence_id, metric=receipt.metric, kind=receipt.kind,
        scope=receipt.scope, value=receipt.value, unit=receipt.unit,
        coverage_fraction=coverage, date=date, text=text,
    )
