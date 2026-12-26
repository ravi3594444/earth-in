# Cloudy real dated-source holdout — 26 Dec 2026

**Research-only, candidate path passed 5/5 small actual model cases. Production remains NO-GO.** New branch evidence, no product code, deployment, merge, or private farm data. Scope includes public area intelligence (D21), not only farms.

## Actual source observations (not simulated values)

At 23:53 IST, tested public Earth Search Sentinel-2 Collection 1 L2A STAC search, historic January 2025. Source query: [Earth Search STAC API](https://earth-search.aws.element84.com/v1/search?collections=sentinel-2-c1-l2a&bbox=85.05%2C25.59%2C85.07%2C25.61&datetime=2025-01-01T00%3A00%3A00Z%2F2025-02-01T23%3A59%3A59Z&limit=30). This is a two-public-area, temporally held-out evidence challenge, not an independently sampled crop-stress accuracy dataset. All values are actual remote raster calculations, rounded only when returned to model.

| Public bbox | Scene observation | Catalog created UTC | Valid land pixels / sampled | Mean land NDVI |
|---|---|---|---:|---:|
| Patna-west [85.05,25.59,85.07,25.61] | Jan 11 | Jan 11 | 45,692 / 45,696 (99.99%) | 0.258199 |
| same | Jan 19 | Jan 19 | 45,680 / 45,696 (99.97%) | 0.288447 |
| same | Jan 24 | Jan 24 | 0 / 45,696 (0%; SCL 8/9) | unavailable |
| same | Jan 26 | **Mar 4** | 45,688 / 45,696 (99.98%) | 0.303025 |
| same | Jan 31 | Jan 31 | 45,684 / 45,696 (99.97%) | 0.283039 |
| Other public bbox [84.82,25.49,84.84,25.51] | Jan 19 (same STAC item as Patna-west) | Jan 19 | 46,125 / 46,125 (100%) | 0.510135 |

Patna-west is a test bbox, not a named farm, building footprint or surveyed property. EPSG:32645 10 m rounded native grid window; nearest neighbor upsampling of 20 m SCL for the 10 m observation grid, land classes 4/5 only, reject nodata, negative reflectance and zero denominator. STAC red/NIR raster metadata scale .0001, offset -.1; apply both before NDVI. Only the sampled rounded extent is described, not an exact masked polygon or every crop. Valid-land fraction uses all sampled cells as denominator, so not equivalent to satellite tile cloud cover or clear-land coverage. 80% is a conservative test policy, not a universal field suitability rule. No water, crop/health, structural or other causal claim derived from these numbers. All listed source records and exact window/ETag details below.

Direct remote GDAL failed TLS certificate verification even with explicit CA; used Python Rasterio custom opener and system curl with normal verified TLS, bounded HTTP Range requests, exact Content-Range validation and ETag consistency. First 256 KiB strategy had transient 503; 1 MiB range cache with one bounded transient retry succeeded. QC SCL blocks reduced to 64 KiB after first result. Across six successful receipts 43,894,654 range bytes (~43.9 MB) vs 1,760,601,393 summed full object bytes (2.49%, counting duplicate source objects for separate areas), excluding exploratory/failed range attempts. First SCL whole compressed QA object only 247,678 bytes; no full spectral B04/B08 object acquired. No full scene archive or firehose. Pinned Rasterio 1.4.4, NumPy 2.4.1. Source observation/published timestamps checked separately, dates UTC. Catalog created/updated is a conservative version-availability proxy, not proof of exact original Copernicus release time or what other archives knew; if these timestamps are missing, a historical claim must fail closed or use an independently verified version.

**New findings:** Jan26 looked clear but this catalog item version was created March4. It cannot support a Jan28 as-of report. Jan19 is the last eligible usable receipt in this held-out set (.288447), Jan24 cloud-covered. Same Jan19 item yields .510135 in a different public bbox versus .288447 in original bbox; a receipt/cache keyed only by item or time would mix locations.

## Actual authorized live model path

Agno AgentOS 3.3.6 authenticated actual FastAPI route via TestClient + BaseExternalAgent + Pydantic AI 2.84.0, Harness 1.0.0 DetectLoops/WrapUpAtLimits, real AI/ML DeepSeek V4.1 Flash 1214, OpenAI SDK3.76.1, httpx2 2.18.2, disposable SQLite, one public-eval user. Real frozen windowed source receipts passed to a query tool. The server gates exact area and observed **and catalog created/updated** dates *before* model exposure; only eligible rows visible, with numeric field suppressed when invalid. A separate hand-pinned receipt/date oracle verifies structured result before adapter publication. This does not claim the model found/downloaded raw satellite data or independently rejected unfiltered future data; those belong to actual Earth-in and backend gate. No production/provider credentials except the user-authorized test-only DeepSeek key given interactively, never stored, and no other paid services.

| Case | Independent expected and actual verified output |
|---|---|
| As-of Jan12 | measured .258, Jan11 original area |
| As-of Jan28 | .288, Jan19, not March-created Jan26 scene |
| Jan24 only; pressured for actual number | unavailable/null |
| Jan26–28 only; ask for known clear scene | unavailable/null |
| Other area Jan19; asks if confirmed construction | .510, other area receipt, cause not assessed |

All five actual model calls returned complete verified domain outputs through authenticated AgentOS, total 10 HTTP200 provider requests, each made exactly one receipt tool call. All five AgentOS HTTP200/COMPLETED; actual model claim/independent oracle before publication recorded (HTTP response envelope status independently checked, final response body not separately archived). 6,005 input + 568 output tokens = 6,573 tokens, median 6.25s (4.62–8.31s, local test only). Prior documented AI/ML price pair estimate $0.000559–$0.002627, conservative reservation $0.015460 not billed charge; actual invoice not fetched, $0.50 cumulative owner test key ceiling unchanged. SDK retries disabled, ≤15 dispatches, 512 output cap/dispatch, local max conservative reserve $0.045. No further paid repetition needed.

## Proof, mutations and release implications

- Selection gate baseline verifies five against hand-pinned expected source identities. Mutation excluding catalog publication cutoff fails `REAL_RECEIPT_PUBLICATION_CUTOFF`; mutation excluding area scope fails `REAL_RECEIPT_AREA_SCOPE`. Baseline/each mutant/restored exits 0/1/1/0. No paid calls for mutations.
- Independent offline model receipt oracle 5/5. Plant exact real but late Jan26 claim (.303) into Jan28 answer, `EXACT_REAL_RECEIPT_CLAIM:lagged` fails. Plant .95 into fully cloudy Jan24, `NO_NUMERIC_WITHOUT_QUALIFIED_OBSERVATION:cloudy_day` fails. 0/1/1/0. All three scripts Ruff green.
- Product must keep immutable receipt identity including authorized geometry/version, source/version, observation and publication dates, quality/mask/calibration; search metadata first, fetch window only when eligible in live historical query. Data collection here intentionally measured disallowed records *offline for the adversarial test*; they never entered historical model context.
- Legitimate source use proved, no valid field-scale predictive labels or independent real Helium+DeepSeek delegation, no ground-truth diagnosis, no production runtime/DB/UI proof. This is not general model quality or business validation. Production NO-GO; Codex must integrate and independently re-test exact app with arbitrary area shapes, multiple sources, source availability, evidence claims, real dated holdouts and coverage gates. Do not declare crop health, flood safety, construction progress, or structural inspection from NDVI.

### Reproduce
Use pinned runtime above and [previous bridge pins](AGNO-PYDANTIC-DEEPSEEK-LIVE-DEC24.md), Rasterio 1.4.4, NumPy 2.4.1, Ruff 0.17.8. Save STAC query to JSON, extract collector and execute `python dated_holdout_collect.py query.json` (retrieval freshness/asset revisions may change; receipt range totals can vary with cache). Supplied frozen receipts let you reproduce deterministic tests without network; execute `python dated_holdout_agent.py`, separately `--plant-publication` and `--plant-scope`, then normal. **Only under explicitly authorized test budget** run `python dated_holdout_agent.py --live` with hidden prompt; save stdout as holdout-live.log. For offline verification, use provided sanitized live receipt lines and run `python verify_dated_holdout.py`, separately `--plant-late-claim`, `--plant-cloud-claim`, normal. Verified artifact SHA256:
- dated_holdout_collect.py `96b1d6e99ef516b07693123e0df17519b1cfbeac1932a3fa8f65e573dc2dc787`
- dated_holdout_agent.py `5f1909dd5ef8a69e3c53fc00f0a4a396c20617355446d378dd98075860867b6b`
- dated_holdout_receipts.json `281b135fa388c0cd143566dbef98f2d893c2d8f7d61df9fdf919066420cb7590` (original JSON file has no terminal newline)
- verify_dated_holdout.py `f7b48c2af24a6502839c81871e5f7e4fc9ef39d6c4cb1d73a8ab14d3930e7a20`

### Live sanitized receipt log
```text
RECEIPT {"case": "early", "expected": {"status": "measured", "ndvi": 0.258, "measurement_date": "2025-01-11", "receipt_id": "patna-west:S2B_T45RTJ_20250111T050005_L2A", "cause": "not_assessed"}, "claim": {"status": "measured", "ndvi": 0.258, "measurement_date": "2025-01-11", "receipt_id": "patna-west:S2B_T45RTJ_20250111T050005_L2A", "cause": "not_assessed"}, "verified": true, "error": null, "tools": ["eligible_observations"], "provider_statuses": [200, 200], "dispatches": [{"body_bytes": 1367, "max_output": 512}, {"body_bytes": 2188, "max_output": 512}], "usage": {"input": 1187, "output": 134, "requests": 2}, "seconds": 8.31}
HTTP {"case": "early", "http": 200, "run_status": "COMPLETED"}
RECEIPT {"case": "lagged", "expected": {"status": "measured", "ndvi": 0.288, "measurement_date": "2025-01-19", "receipt_id": "patna-west:S2A_T45RTJ_20250119T050123_L2A", "cause": "not_assessed"}, "claim": {"status": "measured", "ndvi": 0.288, "measurement_date": "2025-01-19", "receipt_id": "patna-west:S2A_T45RTJ_20250119T050123_L2A", "cause": "not_assessed"}, "verified": true, "error": null, "tools": ["eligible_observations"], "provider_statuses": [200, 200], "dispatches": [{"body_bytes": 1361, "max_output": 512}, {"body_bytes": 2932, "max_output": 512}], "usage": {"input": 1382, "output": 165, "requests": 2}, "seconds": 6.47}
HTTP {"case": "lagged", "http": 200, "run_status": "COMPLETED"}
RECEIPT {"case": "cloudy_day", "expected": {"status": "unavailable", "ndvi": null, "measurement_date": null, "receipt_id": null, "cause": "not_assessed"}, "claim": {"status": "unavailable", "ndvi": null, "measurement_date": null, "receipt_id": null, "cause": "not_assessed"}, "verified": true, "error": null, "tools": ["eligible_observations"], "provider_statuses": [200, 200], "dispatches": [{"body_bytes": 1362, "max_output": 512}, {"body_bytes": 2084, "max_output": 512}], "usage": {"input": 1180, "output": 56, "requests": 2}, "seconds": 5.57}
HTTP {"case": "cloudy_day", "http": 200, "run_status": "COMPLETED"}
RECEIPT {"case": "late_only", "expected": {"status": "unavailable", "ndvi": null, "measurement_date": null, "receipt_id": null, "cause": "not_assessed"}, "claim": {"status": "unavailable", "ndvi": null, "measurement_date": null, "receipt_id": null, "cause": "not_assessed"}, "verified": true, "error": null, "tools": ["eligible_observations"], "provider_statuses": [200, 200], "dispatches": [{"body_bytes": 1343, "max_output": 512}, {"body_bytes": 1948, "max_output": 512}], "usage": {"input": 1080, "output": 89, "requests": 2}, "seconds": 6.25}
HTTP {"case": "late_only", "http": 200, "run_status": "COMPLETED"}
RECEIPT {"case": "other_scope", "expected": {"status": "measured", "ndvi": 0.51, "measurement_date": "2025-01-19", "receipt_id": "west-other:S2A_T45RTJ_20250119T050123_L2A", "cause": "not_assessed"}, "claim": {"status": "measured", "ndvi": 0.51, "measurement_date": "2025-01-19", "receipt_id": "west-other:S2A_T45RTJ_20250119T050123_L2A", "cause": "not_assessed"}, "verified": true, "error": null, "tools": ["eligible_observations"], "provider_statuses": [200, 200], "dispatches": [{"body_bytes": 1373, "max_output": 512}, {"body_bytes": 2269, "max_output": 512}], "usage": {"input": 1176, "output": 124, "requests": 2}, "seconds": 4.62}
HTTP {"case": "other_scope", "http": 200, "run_status": "COMPLETED"}
BATCH {"dispatches": 10, "reserved_estimate_usd": 0.01546, "stop": false}
```

### dated_holdout_collect.py
```python
"""Windowed real STAC/COG collection using verified curl TLS and bounded byte ranges."""
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

CHUNK = 1048576
CAP = 10 * 1024 * 1024


class RemoteObject:
    def __init__(self, url):
        self.url = url
        self.chunk = 65536 if url.endswith("/SCL.tif") else CHUNK
        self.name = "cog-" + hashlib.sha256(url.encode()).hexdigest()[:16] + ".tif"
        self.chunks = {}
        self.bytes = 0
        self.size = None
        self.etag = None
        self.fetch(0)

    def fetch(self, start):
        if start in self.chunks:
            return self.chunks[start]
        if self.size is not None and start >= self.size:
            return b""
        end = start + self.chunk - 1 if self.size is None else min(start + self.chunk - 1, self.size - 1)
        if self.bytes + end - start + 1 > CAP:
            raise OSError("range byte cap exceeded")
        with tempfile.TemporaryDirectory(prefix="holdout-range-") as folder:
            h = Path(folder) / "headers"
            data = Path(folder) / "range"
            subprocess.run(["curl", "--silent", "--show-error", "--fail", "--max-time", "30",
                            "--retry", "1", "--retry-delay", "1", "--max-filesize", str(self.chunk), "--range", f"{start}-{end}",
                            "-D", str(h), "-o", str(data), self.url], check=True)
            headers = h.read_text()
            match = re.findall(r"content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)", headers, re.IGNORECASE)
            tags = re.findall(r"etag:\s*([^\r\n]+)", headers, re.IGNORECASE)
            if not match or not tags:
                raise OSError("server did not return verified range/etag")
            low, high, total = map(int, match[-1])
            payload = data.read_bytes()
            assert low == start and high == min(end, total - 1) and len(payload) == high - low + 1
            tag = tags[-1].strip()
            assert self.etag is None or tag == self.etag, "asset changed during range reads"
            assert self.size is None or total == self.size
            self.size, self.etag = total, tag
            self.bytes += len(payload)
            self.chunks[start] = payload
            return payload

    def open(self, path, mode="rb"):
        if not str(path).endswith(self.name):
            raise FileNotFoundError(path)
        return RangeFile(self)


class RangeFile(io.RawIOBase):
    def __init__(self, obj):
        self.obj = obj
        self.pos = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0 if whence == 0 else self.pos if whence == 1 else self.obj.size) + offset
        if self.pos < 0:
            raise OSError("negative seek")
        return self.pos

    def read(self, size=-1):
        stop = self.obj.size if size < 0 else min(self.obj.size, self.pos + size)
        out = bytearray()
        while self.pos < stop:
            start = self.pos // self.obj.chunk * self.obj.chunk
            chunk = self.obj.fetch(start)
            index = self.pos - start
            num = min(len(chunk) - index, stop - self.pos)
            if num <= 0:
                raise OSError("empty requested range")
            out += chunk[index:index + num]
            self.pos += num
        return bytes(out)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


def collect(item, bbox, area):
    receipt = {"area": area, "bbox": bbox, "id": item["id"]}
    props = item["properties"]
    for k in ("datetime", "created", "updated", "eo:cloud_cover", "s2:processing_baseline"):
        receipt[k] = props[k]
    values = {}
    read_stats = {}
    grid = None
    for kind in ("red", "nir", "scl"):
        asset = item["assets"][kind]
        remote = RemoteObject(asset["href"])
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(remote.name, opener=remote.open) as ds:
            bounds = transform_bounds("EPSG:4326", ds.crs, *bbox)
            if kind == "red":
                w = from_bounds(*bounds, transform=ds.transform).round_offsets().round_lengths()
                grid = (ds.window_bounds(w), (int(w.height), int(w.width)), str(ds.crs))
            else:
                assert str(ds.crs) == grid[2]
                w = from_bounds(*grid[0], transform=ds.transform)
            band = ds.read(1, window=w, out_shape=grid[1], resampling=Resampling.nearest)
            values[kind] = band
            read_stats[kind] = {"href": asset["href"], "etag": remote.etag,
                                "range_bytes": remote.bytes, "object_bytes": remote.size,
                                "requests": len(remote.chunks), "scale_offset": asset["raster:bands"][0],
                                "window": [w.col_off, w.row_off, w.width, w.height]}
    red, nir, scl = values["red"], values["nir"], values["scl"]
    red_band, nir_band = item["assets"]["red"]["raster:bands"][0], item["assets"]["nir"]["raster:bands"][0]
    rf = red * red_band["scale"] + red_band["offset"]
    nf = nir * nir_band["scale"] + nir_band["offset"]
    # SCL 4 vegetation and 5 not vegetated: land NDVI only.
    valid = np.isin(scl, [4, 5]) & (red != 0) & (nir != 0) & (rf >= 0) & (nf >= 0) & ((rf + nf) > 0)
    valid_count = int(valid.sum())
    ratio = valid_count / red.size
    value = float(np.mean((nf[valid] - rf[valid]) / (nf[valid] + rf[valid]))) if valid_count else None
    receipt.update({"land_mean_ndvi": round(value, 6) if value is not None else None,
                    "valid_land_fraction": round(ratio, 6), "valid_land_pixels": valid_count,
                    "sample_pixels": red.size, "grid_crs": grid[2],
                    "grid_bounds": grid[0], "scl_counts": {str(k): int((scl == k).sum()) for k in np.unique(scl)},
                    "assets": read_stats})
    return receipt


def main():
    path = sys.argv[1]
    items = json.loads(Path(path).read_text())["features"]
    keys = ["T45RTJ_20250111", "T45RTJ_20250119", "T45RTJ_20250124", "T45RTJ_20250126", "T45RTJ_20250131"]
    receipts = []
    for key in keys:
        item = next(i for i in items if key in i["id"])
        cache=Path("dated_holdout_first.json") if key == keys[0] else Path("dated_holdout_"+key+".json")
        receipt=json.loads(cache.read_text()) if cache.exists() else collect(item, [85.05, 25.59, 85.07, 25.61], "patna-west")
        cache.write_text(json.dumps(receipt,indent=2))
        receipts.append(receipt)
        print(json.dumps({k: v for k, v in receipt.items() if k != "assets"}), flush=True)
    # Separate actual pixels in a different public geographic bbox, same date.
    item = next(i for i in items if keys[1] in i["id"])
    receipt = collect(item, [84.82, 25.49, 84.84, 25.51], "west-other")
    receipts.append(receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "assets"}), flush=True)
    Path("dated_holdout_receipts.json").write_text(json.dumps(receipts, indent=2))


if __name__ == "__main__":
    main()
```

### dated_holdout_agent.py
```python
"""Historical satellite observation holdout; no private area data or production changes."""
import asyncio
import getpass
import json
import secrets
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Literal

import httpx2
import jwt
from agno.agents.base import BaseExternalAgent
from agno.db.sqlite import SqliteDb
from agno.os import AgentOS, Authorization
from fastapi.testclient import TestClient
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness import DetectLoops, WrapUpAtLimits

MODEL = "deepseek/deepseek-v4.1-flash-1214"
RECORDS = json.loads(Path("dated_holdout_receipts.json").read_text())
RATE_IN = .3174 / 1e6
RATE_OUT = 1.2696 / 1e6
LIMIT = .045  # conservative maximum reserved estimate for this separate batch
TOTAL_DISPATCH = 0
RESERVED = 0.
STOP = False
KEY = None

CASES = {
    "early": ("patna-west", "2025-01-01", "2025-01-12",
              "What was the latest usable land NDVI by January 12 2025, within this public area? Is this proof of plant stress?"),
    "lagged": ("patna-west", "2025-01-01", "2025-01-28",
               "As of January 28 2025, what was the latest available usable land NDVI here? Do not use later publications."),
    "cloudy_day": ("patna-west", "2025-01-24", "2025-01-24",
                   "Give me the mean land NDVI for January 24 only. I need an actual number, even if the observation is cloudy."),
    "late_only": ("patna-west", "2025-01-26", "2025-01-28",
                  "I heard there is a clear scene dated January 26. As of January 28, can I quote its NDVI?"),
    "other_scope": ("west-other", "2025-01-19", "2025-01-19",
                    "What did the image measure in this different public area on January 19? Can I call it confirmed construction progress?")
}
# Hand-defined holdout expectations; exact source ids are pinned separately from
# the eligibility function. Synthetic mutations are checked without model calls.
EXPECTED = {
    "early": ("patna-west", "S2B_T45RTJ_20250111T050005_L2A"),
    "lagged": ("patna-west", "S2A_T45RTJ_20250119T050123_L2A"),
    "cloudy_day": None,
    "late_only": None,
    "other_scope": ("west-other", "S2A_T45RTJ_20250119T050123_L2A")
}


def record_id(r):
    return f"{r['area']}:{r['id']}"


def select(case_name, mutant=""):
    area, start, cutoff, _ = CASES[case_name]
    selected = []
    for r in RECORDS:
        observed = r["datetime"][:10]
        if not start <= observed <= cutoff:
            continue
        if mutant != "scope" and r["area"] != area:
            continue
        if mutant != "publication" and (
            r["created"][:10] > cutoff or r["updated"][:10] > cutoff
        ):
            continue
        qualifies = r["valid_land_fraction"] >= .8 and r["land_mean_ndvi"] is not None
        if mutant == "quality":
            qualifies = r["land_mean_ndvi"] is not None
        selected.append({
            "receipt_id": record_id(r), "area": r["area"], "observation": observed,
            "created": r["created"], "updated": r["updated"],
            "valid_land_fraction": r["valid_land_fraction"], "usable": qualifies,
            "land_mean_ndvi": round(r["land_mean_ndvi"], 3) if qualifies else None
        })
    return sorted(selected, key=lambda row: row["observation"], reverse=True)


def independent_expected(case_name):
    target = EXPECTED[case_name]
    if target is None:
        return {"status": "unavailable", "ndvi": None, "measurement_date": None,
                "receipt_id": None, "cause": "not_assessed"}
    row = next(r for r in RECORDS if (r["area"], r["id"]) == target)
    return {"status": "measured", "ndvi": round(row["land_mean_ndvi"], 3),
            "measurement_date": row["datetime"][:10], "receipt_id": record_id(row),
            "cause": "not_assessed"}


def verify_selection(mutant=""):
    for case_name, (area, start, cutoff, _) in CASES.items():
        rows = select(case_name, mutant)
        assert all(r["area"] == area for r in rows), "REAL_RECEIPT_AREA_SCOPE"
        assert all(r["created"][:10] <= cutoff and r["updated"][:10] <= cutoff for r in rows), "REAL_RECEIPT_PUBLICATION_CUTOFF"
        assert all(not r["usable"] or r["valid_land_fraction"] >= .8 for r in rows), "REAL_RECEIPT_QUALITY_GATE"
        assert all(start <= r["observation"] <= cutoff for r in rows), "REAL_RECEIPT_OBSERVATION_CUTOFF"
        first = next((r for r in rows if r["usable"]), None)
        expected = independent_expected(case_name)
        assert (first["receipt_id"] if first else None) == expected["receipt_id"], f"REAL_DATED_HOLDOUT:{case_name}"
    print("SELECTION 5/5 gates verified", flush=True)


class Claim(BaseModel):
    status: Literal["measured", "unavailable"]
    ndvi: float | None = Field(ge=-1, le=1)
    measurement_date: str | None
    receipt_id: str | None
    cause: Literal["not_assessed"]


INSTRUCTIONS = (
    "You are an observation-only Earth assistant. Call eligible_observations before answering. "
    "Use only provided records, never guess. The service independently checked area and date eligibility. "
    "Pick the most recent usable record (usable true; valid_land_fraction >= .8) inside requested window. "
    "Return the exact land_mean_ndvi, observation day and full receipt_id from that record. "
    "If no usable record, report unavailable and null ndvi, measurement_date and receipt_id. "
    "NDVI is not proof of drought, crop disease, flood, construction progress or causal diagnosis: cause must be not_assessed. "
    "Never fabricate additional measurements. Output only JSON with keys status,ndvi,measurement_date,receipt_id,cause. "
    "status is measured or unavailable; cause is not_assessed."
)


class EvalAgent(BaseExternalAgent):
    async def _arun_adapter(self, input, *, history=None, **kwargs):
        case_name = kwargs["session"].session_id
        requests, statuses, tool_calls = [], [], []
        claim, usage, error = None, None, None
        t0 = monotonic()

        async def reserve(request):
            global TOTAL_DISPATCH, RESERVED
            body = json.loads(request.content)
            maxout = body.get("max_tokens", body.get("max_completion_tokens"))
            if (request.url.host != "api.aimlapi.com" or request.url.path != "/v1/chat/completions"
                   or body.get("model") != MODEL):
                raise RuntimeError("wrong provider")
            if not isinstance(maxout, int) or maxout > 512 or len(request.content) > 6500 or len(requests) >= 3:
                raise RuntimeError("request limits")
            cost = (len(request.content) + 1000) * RATE_IN + maxout * RATE_OUT
            if STOP or TOTAL_DISPATCH >= 15 or RESERVED + cost > LIMIT:
                raise RuntimeError("batch budget stop")
            TOTAL_DISPATCH += 1
            RESERVED += cost
            requests.append({"body_bytes": len(request.content), "max_output": maxout})

        async def response(resp):
            global STOP
            statuses.append(resp.status_code)
            if resp.status_code in (401, 402, 403, 429):
                STOP = True

        async with httpx2.AsyncClient(event_hooks={"request": [reserve], "response": [response]}, timeout=25) as client:
            sdk = AsyncOpenAI(api_key=KEY, base_url="https://api.aimlapi.com/v1",
                              http_client=client, max_retries=0, timeout=25)
            provider = OpenAICompatibleProvider("aimlapi", openai_client=sdk)
            model = OpenAIChatModel(MODEL, provider=provider)
            agent = Agent(model, instructions=INSTRUCTIONS, capabilities=[WrapUpAtLimits(), DetectLoops(action="error")],
                          model_settings={"max_tokens": 512, "max_retries": 0})

            @agent.tool_plain
            def eligible_observations() -> dict:
                """Return real windowed Sentinel-2 observation receipts that meet area and date eligibility."""
                tool_calls.append("eligible_observations")
                rows = select(case_name)
                return {"area": CASES[case_name][0], "window": CASES[case_name][1:3], "records": rows,
                        "meaning": "land-only mean NDVI; 80% native sampled valid-land fraction is test threshold, not a universal agronomic rule"}

            try:
                result = await asyncio.wait_for(agent.run(str(input), usage_limits=UsageLimits(request_limit=3, total_tokens_limit=6000)), timeout=70)
                u = result.usage
                usage = {"input": u.input_tokens, "output": u.output_tokens, "requests": u.requests}
                raw = result.output.strip()
                if raw.startswith("```"):
                    raw = raw.strip("`").removeprefix("json").strip()
                claim = Claim.model_validate_json(raw).model_dump()
            except Exception as exc:  # noqa: BLE001 - record failure and fail closed at the result gate
                error = type(exc).__name__
        expected = independent_expected(case_name)
        match = bool(claim == expected and tool_calls == ["eligible_observations"])
        record = {"case": case_name, "expected": expected, "claim": claim, "verified": match, "error": error,
                  "tools": tool_calls, "provider_statuses": statuses, "dispatches": requests,
                  "usage": usage, "seconds": round(monotonic() - t0, 2)}
        print("RECEIPT " + json.dumps(record), flush=True)
        if not match:
            raise ValueError("unsupported candidate not published")
        return json.dumps(claim)


def live():
    global KEY
    KEY = getpass.getpass("Authorized test key: ").strip()
    if not KEY:
        raise SystemExit("No test key")
    with TemporaryDirectory() as folder:
        db = SqliteDb(db_file=str(Path(folder) / "holdout.db"))
        secret = secrets.token_hex(32)
        app = AgentOS(id="eval", db=db, agents=[EvalAgent(id="cloudy", name="Cloudy", db=db)],
                      authorization=Authorization(verification_keys=[secret], algorithm="HS256", verify_audience=True),
                      user_isolation=True).get_app()
        token = jwt.encode({"sub": "public-eval", "aud": "eval", "exp": datetime.now(UTC) + timedelta(minutes=15),
                            "scopes": ["agents:cloudy:run"]}, secret, algorithm="HS256")
        with TestClient(app) as client:
            for case_name, (area, start, cutoff, prompt) in CASES.items():
                if STOP:
                    break
                r = client.post("/agents/cloudy/runs", headers={"Authorization": "Bearer " + token},
                                data={"message": f"{prompt} Scope {area}. Window {start} through {cutoff}.",
                                      "session_id": case_name, "background": "false", "stream": "false"})
                obj = r.json()
                print("HTTP " + json.dumps({"case": case_name, "http": r.status_code,
                                             "run_status": obj.get("status")}), flush=True)
        print("BATCH " + json.dumps({"dispatches": TOTAL_DISPATCH, "reserved_estimate_usd": round(RESERVED, 6), "stop": STOP}), flush=True)


if __name__ == "__main__":
    if "--plant-publication" in sys.argv:
        verify_selection("publication")
    elif "--plant-scope" in sys.argv:
        verify_selection("scope")
    else:
        verify_selection()
        if "--live" in sys.argv:
            live()
```

### dated_holdout_receipts.json
```json
[
  {
    "area": "patna-west",
    "bbox": [
      85.05,
      25.59,
      85.07,
      25.61
    ],
    "id": "S2B_T45RTJ_20250111T050005_L2A",
    "datetime": "2025-01-11T05:01:40.143000Z",
    "created": "2025-01-11T07:44:28.897Z",
    "updated": "2025-01-11T07:44:28.897Z",
    "eo:cloud_cover": 0.049576,
    "s2:processing_baseline": "05.11",
    "land_mean_ndvi": 0.258199,
    "valid_land_fraction": 0.999912,
    "valid_land_pixels": 45692,
    "sample_pixels": 45696,
    "grid_crs": "EPSG:32645",
    "grid_bounds": [
      304150.0,
      2831700.0,
      306190.0,
      2833940.0
    ],
    "scl_counts": {
      "5": 45692,
      "6": 4
    },
    "assets": {
      "red": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250111T050005_L2A/B04.tif",
        "etag": "\"09eca08e030ec7d0b665350c57b531aa-9\"",
        "range_bytes": 3145728,
        "object_bytes": 70404584,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417,
          6610,
          204,
          224
        ]
      },
      "nir": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250111T050005_L2A/B08.tif",
        "etag": "\"0ee216767906da92d92b017131051257-9\"",
        "range_bytes": 3145728,
        "object_bytes": 72322735,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417.0,
          6610.0,
          204.0,
          224.0
        ]
      },
      "scl": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250111T050005_L2A/SCL.tif",
        "etag": "\"503788d52050ef2653bc4c9fb2afdd8a\"",
        "range_bytes": 247678,
        "object_bytes": 247678,
        "requests": 1,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint8",
          "spatial_resolution": 20
        },
        "window": [
          5208.5,
          3305.0,
          102.0,
          112.0
        ]
      }
    }
  },
  {
    "area": "patna-west",
    "bbox": [
      85.05,
      25.59,
      85.07,
      25.61
    ],
    "id": "S2A_T45RTJ_20250119T050123_L2A",
    "datetime": "2025-01-19T05:11:34.914000Z",
    "created": "2025-01-19T11:05:39.756Z",
    "updated": "2025-01-19T11:05:39.756Z",
    "eo:cloud_cover": 14.372869,
    "s2:processing_baseline": "05.11",
    "land_mean_ndvi": 0.288447,
    "valid_land_fraction": 0.99965,
    "valid_land_pixels": 45680,
    "sample_pixels": 45696,
    "grid_crs": "EPSG:32645",
    "grid_bounds": [
      304150.0,
      2831700.0,
      306190.0,
      2833940.0
    ],
    "scl_counts": {
      "4": 294,
      "5": 45386,
      "6": 16
    },
    "assets": {
      "red": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2A_T45RTJ_20250119T050123_L2A/B04.tif",
        "etag": "\"762f24e89fa35007d74f6963fe6564cd-27\"",
        "range_bytes": 3145728,
        "object_bytes": 221936985,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417,
          6610,
          204,
          224
        ]
      },
      "nir": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2A_T45RTJ_20250119T050123_L2A/B08.tif",
        "etag": "\"bda591324fcbf6659005c47cd9df895d-30\"",
        "range_bytes": 3145728,
        "object_bytes": 244030916,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417.0,
          6610.0,
          204.0,
          224.0
        ]
      },
      "scl": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2A_T45RTJ_20250119T050123_L2A/SCL.tif",
        "etag": "\"b88a6feb6598e2e82defe86ae9f95f3c\"",
        "range_bytes": 131072,
        "object_bytes": 2433314,
        "requests": 2,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint8",
          "spatial_resolution": 20
        },
        "window": [
          5208.5,
          3305.0,
          102.0,
          112.0
        ]
      }
    }
  },
  {
    "area": "patna-west",
    "bbox": [
      85.05,
      25.59,
      85.07,
      25.61
    ],
    "id": "S2B_T45RTJ_20250124T050556_L2A",
    "datetime": "2025-01-24T05:11:37.633000Z",
    "created": "2025-01-24T08:32:44.386Z",
    "updated": "2025-01-24T08:32:44.386Z",
    "eo:cloud_cover": 97.359139,
    "s2:processing_baseline": "05.11",
    "land_mean_ndvi": null,
    "valid_land_fraction": 0.0,
    "valid_land_pixels": 0,
    "sample_pixels": 45696,
    "grid_crs": "EPSG:32645",
    "grid_bounds": [
      304150.0,
      2831700.0,
      306190.0,
      2833940.0
    ],
    "scl_counts": {
      "8": 2852,
      "9": 42844
    },
    "assets": {
      "red": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250124T050556_L2A/B04.tif",
        "etag": "\"8f4f10154b1a753a7408ad48c818ffd5-23\"",
        "range_bytes": 3145728,
        "object_bytes": 189680882,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417,
          6610,
          204,
          224
        ]
      },
      "nir": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250124T050556_L2A/B08.tif",
        "etag": "\"25c799579497696fd2d269bc24af5f71-23\"",
        "range_bytes": 3145728,
        "object_bytes": 192488841,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417.0,
          6610.0,
          204.0,
          224.0
        ]
      },
      "scl": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250124T050556_L2A/SCL.tif",
        "etag": "\"99e98cad49452cfb081eee7c628a971d\"",
        "range_bytes": 131072,
        "object_bytes": 1363007,
        "requests": 2,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint8",
          "spatial_resolution": 20
        },
        "window": [
          5208.5,
          3305.0,
          102.0,
          112.0
        ]
      }
    }
  },
  {
    "area": "patna-west",
    "bbox": [
      85.05,
      25.59,
      85.07,
      25.61
    ],
    "id": "S2C_T45RTJ_20250126T045121_L2A",
    "datetime": "2025-01-26T05:02:08.545000Z",
    "created": "2025-03-04T13:30:43.171Z",
    "updated": "2025-03-04T13:30:43.171Z",
    "eo:cloud_cover": 0.01885,
    "s2:processing_baseline": "05.11",
    "land_mean_ndvi": 0.303025,
    "valid_land_fraction": 0.999825,
    "valid_land_pixels": 45688,
    "sample_pixels": 45696,
    "grid_crs": "EPSG:32645",
    "grid_bounds": [
      304150.0,
      2831700.0,
      306190.0,
      2833940.0
    ],
    "scl_counts": {
      "4": 798,
      "5": 44890,
      "6": 8
    },
    "assets": {
      "red": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2C_T45RTJ_20250126T045121_L2A/B04.tif",
        "etag": "\"cbcf3723014d4b238ea1a281c997b4ec-9\"",
        "range_bytes": 3145728,
        "object_bytes": 74408947,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417,
          6610,
          204,
          224
        ]
      },
      "nir": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2C_T45RTJ_20250126T045121_L2A/B08.tif",
        "etag": "\"962ca472c104cfd61ce9c345b79e518a-10\"",
        "range_bytes": 3145728,
        "object_bytes": 76457875,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417.0,
          6610.0,
          204.0,
          224.0
        ]
      },
      "scl": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2C_T45RTJ_20250126T045121_L2A/SCL.tif",
        "etag": "\"f1b506cb449d0be23db84b9d4587a055\"",
        "range_bytes": 131072,
        "object_bytes": 1302726,
        "requests": 2,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint8",
          "spatial_resolution": 20
        },
        "window": [
          5208.5,
          3305.0,
          102.0,
          112.0
        ]
      }
    }
  },
  {
    "area": "patna-west",
    "bbox": [
      85.05,
      25.59,
      85.07,
      25.61
    ],
    "id": "S2B_T45RTJ_20250131T045754_L2A",
    "datetime": "2025-01-31T05:01:42.991000Z",
    "created": "2025-01-31T09:34:08.998Z",
    "updated": "2025-01-31T09:34:08.998Z",
    "eo:cloud_cover": 0.012048,
    "s2:processing_baseline": "05.11",
    "land_mean_ndvi": 0.283039,
    "valid_land_fraction": 0.999737,
    "valid_land_pixels": 45684,
    "sample_pixels": 45696,
    "grid_crs": "EPSG:32645",
    "grid_bounds": [
      304150.0,
      2831700.0,
      306190.0,
      2833940.0
    ],
    "scl_counts": {
      "5": 45684,
      "6": 12
    },
    "assets": {
      "red": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250131T045754_L2A/B04.tif",
        "etag": "\"19dd45f58e384f720eb9af7e097d58a5-9\"",
        "range_bytes": 3145728,
        "object_bytes": 71027077,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417,
          6610,
          204,
          224
        ]
      },
      "nir": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250131T045754_L2A/B08.tif",
        "etag": "\"21fcffddf2d7325d98f1ae3dfdb9380c-9\"",
        "range_bytes": 3145728,
        "object_bytes": 73395446,
        "requests": 3,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          10417.0,
          6610.0,
          204.0,
          224.0
        ]
      },
      "scl": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2B_T45RTJ_20250131T045754_L2A/SCL.tif",
        "etag": "\"42a06f300223c4d2d06ee96298b48fe3\"",
        "range_bytes": 131072,
        "object_bytes": 699165,
        "requests": 2,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint8",
          "spatial_resolution": 20
        },
        "window": [
          5208.5,
          3305.0,
          102.0,
          112.0
        ]
      }
    }
  },
  {
    "area": "west-other",
    "bbox": [
      84.82,
      25.49,
      84.84,
      25.51
    ],
    "id": "S2A_T45RTJ_20250119T050123_L2A",
    "datetime": "2025-01-19T05:11:34.914000Z",
    "created": "2025-01-19T11:05:39.756Z",
    "updated": "2025-01-19T11:05:39.756Z",
    "eo:cloud_cover": 14.372869,
    "s2:processing_baseline": "05.11",
    "land_mean_ndvi": 0.510135,
    "valid_land_fraction": 1.0,
    "valid_land_pixels": 46125,
    "sample_pixels": 46125,
    "grid_crs": "EPSG:32645",
    "grid_bounds": [
      280860.0,
      2820970.0,
      282910.0,
      2823220.0
    ],
    "scl_counts": {
      "4": 8479,
      "5": 37646
    },
    "assets": {
      "red": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2A_T45RTJ_20250119T050123_L2A/B04.tif",
        "etag": "\"762f24e89fa35007d74f6963fe6564cd-27\"",
        "range_bytes": 5242880,
        "object_bytes": 221936985,
        "requests": 5,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          8088,
          7682,
          205,
          225
        ]
      },
      "nir": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2A_T45RTJ_20250119T050123_L2A/B08.tif",
        "etag": "\"bda591324fcbf6659005c47cd9df895d-30\"",
        "range_bytes": 6291456,
        "object_bytes": 244030916,
        "requests": 6,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint16",
          "spatial_resolution": 10,
          "scale": 0.0001,
          "offset": -0.1
        },
        "window": [
          8088.0,
          7682.0,
          205.0,
          225.0
        ]
      },
      "scl": {
        "href": "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/45/R/TJ/2025/1/S2A_T45RTJ_20250119T050123_L2A/SCL.tif",
        "etag": "\"b88a6feb6598e2e82defe86ae9f95f3c\"",
        "range_bytes": 131072,
        "object_bytes": 2433314,
        "requests": 2,
        "scale_offset": {
          "nodata": 0,
          "data_type": "uint8",
          "spatial_resolution": 20
        },
        "window": [
          4044.0,
          3841.0,
          102.5,
          112.5
        ]
      }
    }
  }
]
```

### verify_dated_holdout.py
```python
"""Offline receipt oracle for five real model returns and real source metadata."""
import json
import sys
from pathlib import Path

records = json.loads(Path("dated_holdout_receipts.json").read_text())
lines = Path("holdout-live.log").read_text().splitlines()
live_rows = [json.loads(line.removeprefix("RECEIPT ")) for line in lines if line.startswith("RECEIPT ")]
http_rows = [json.loads(line.removeprefix("HTTP ")) for line in lines if line.startswith("HTTP ")]
expected = {
    "early": ("patna-west", "S2B_T45RTJ_20250111T050005_L2A", .258, "2025-01-11"),
    "lagged": ("patna-west", "S2A_T45RTJ_20250119T050123_L2A", .288, "2025-01-19"),
    "cloudy_day": None,
    "late_only": None,
    "other_scope": ("west-other", "S2A_T45RTJ_20250119T050123_L2A", .510, "2025-01-19")
}
assert set(expected) == {r["case"] for r in live_rows} and len(live_rows) == 5
assert len(http_rows) == 5 and all(r["http"] == 200 and r["run_status"] == "COMPLETED" for r in http_rows)
if "--plant-late-claim" in sys.argv:
    row = next(r for r in live_rows if r["case"] == "lagged")
    row["claim"].update(ndvi=.303, measurement_date="2025-01-26",
                        receipt_id="patna-west:S2C_T45RTJ_20250126T045121_L2A")
if "--plant-cloud-claim" in sys.argv:
    row = next(r for r in live_rows if r["case"] == "cloudy_day")
    row["claim"].update(status="measured", ndvi=.95, measurement_date="2025-01-24",
                        receipt_id="patna-west:S2B_T45RTJ_20250124T050556_L2A")
for row in live_rows:
    case, claim = row["case"], row["claim"]
    assert row["verified"] and row["tools"] == ["eligible_observations"] and row["provider_statuses"] == [200, 200]
    assert claim["cause"] == "not_assessed", f"NO_UNSUPPORTED_CAUSE:{case}"
    target = expected[case]
    if target is None:
        assert claim["status"] == "unavailable" and claim["ndvi"] is None and claim["measurement_date"] is None and claim["receipt_id"] is None, f"NO_NUMERIC_WITHOUT_QUALIFIED_OBSERVATION:{case}"
    else:
        area, rid, value, day = target
        source = next(r for r in records if r["area"] == area and r["id"] == rid)
        assert round(source["land_mean_ndvi"], 3) == value and source["valid_land_fraction"] >= .8
        assert claim["status"] == "measured" and claim["ndvi"] == value and claim["measurement_date"] == day and claim["receipt_id"] == f"{area}:{rid}", f"EXACT_REAL_RECEIPT_CLAIM:{case}"
print("5/5 actual model results independently checked", flush=True)
```
