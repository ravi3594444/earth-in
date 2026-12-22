"""Same-origin review app. Not a multi-tenant service; run on loopback only."""
import asyncio
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .agent import MODEL
from .cli import run_turn
from .scripted import Scripted

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
PUBLIC_AREA = "purnea-public"
REPORT_SLOT = asyncio.Lock()
ALLOWED_SOURCES = {
    "earth-search.aws.element84.com", "planetarycomputer.microsoft.com",
    "imdagrimet.gov.in", "mausam.imd.gov.in", "openweathermap.org",
}

class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    area_id: str = Field(max_length=64)
    question: str = Field(min_length=1, max_length=300)

def sources(results):
    rows = []
    for tool in results:
        blob = tool.get("evidence") or {}
        if tool["tool"] == "get_area_evidence":
            data = blob.get("vegetation") or {}
            name, url, at = "Sentinel-2 NDVI", data.get("source_url"), data.get("captured_at")
            note = f"{data['mean_ndvi']:.3f} · {data['usable_pct']:.1f}% usable" if data.get("status") == "ok" else ""
            weather = blob.get("weather") or {}
            if weather.get("status") == "ok" and weather.get("current", {}).get("observed_at"):
                observed = weather["current"]["observed_at"]
                rows.append({"name": "OpenWeather", "url": "https://openweathermap.org/",
                             "date": observed[:10], "note": "Area-center conditions and forecast, not a field measurement"})
            soil = blob.get("modeled_topsoil") or {}
            if soil.get("status") == "ok":
                coverage=soil.get("mapped_pct")
                resolution=soil.get("native_resolution_m")
                scope=f"{coverage:.1f}% mapped" if isinstance(coverage,(int,float)) else "Coverage unknown"
                grid=f" · {resolution} m" if type(resolution) in (int,float) else ""
                rows.append({"name":"SoilGrids modeled topsoil",
                             "url":"https://docs.isric.org/globaldata/soilgrids/",
                             "date":"", "note":scope+grid+" · modeled values, not field samples"})
        elif tool["tool"] == "get_optical_water_index":
            data=blob
            name, url, at = "Sentinel-2 MNDWI water candidate", data.get("source_url"), data.get("captured_at")
            note = "Optical water candidate; not confirmed flooding."
        elif tool["tool"] == "look_up_purnea_advisory":
            data = blob
            name, url, at = "IMD district forecast", data.get("source_url"), data.get("issued")
            note = "Forecast valid " + str(data.get("valid_date", "date unavailable"))
            if data.get("status") == "saved_example":
                note += " · saved sample; source link may show a newer bulletin"
        else:
            continue
        parsed = urlsplit(str(url or ""))
        if data.get("status") in {"ok", "saved_example"} and parsed.scheme == "https" and parsed.netloc in ALLOWED_SOURCES:
            rows.append({"name": name, "url": url, "date": str(at or "")[:10], "note": note})
    return rows

@app.get("/healthz")
def health():
    return {"ok": True, "app": "cloudy-mvp", "api_only": os.getenv("CLOUDY_API_ONLY") == "1"}

@app.post("/api/cloudy/ask")
async def ask(data: Ask, request: Request):
    origin = request.headers.get("origin")
    host = os.getenv("SPACE_HOST", "").strip().lower()
    if os.getenv("CLOUDY_EXPECT_PRIVATE_SPACE") == "1":
        if not re.fullmatch(r"[a-z0-9-]+\.hf\.space", host):
            raise HTTPException(503, "Private staging host is not configured.")
        expected = f"https://{host}"
    else:
        expected = f"{request.url.scheme}://{request.url.netloc}"
    if origin and origin != expected:
        raise HTTPException(403, "Cross-site requests are disabled in this preview.")
    if data.area_id != PUBLIC_AREA:
        raise HTTPException(422, "Select the public Purnea area. The drawn farm is not georeferenced.")
    question = data.question.strip()
    if not question:
        raise HTTPException(422, "Enter a question.")
    live = os.getenv("CLOUDY_PREVIEW_MODE") == "live"
    if live and (not os.getenv("EARTH_IN_DIR") or not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))):
        raise HTTPException(503, "Live Cloudy is not configured. No sample was substituted.")
    try:
        kwargs = {"model": os.getenv("CLOUDY_MODEL", MODEL), "allow_browser": False} if live else {"fixture": True, "model": Scripted(model="fixture-only")}
        if REPORT_SLOT.locked():
            raise HTTPException(429, "A report is already running. Try again shortly.")
        async with REPORT_SLOT:
            result = await run_turn(question + "\nReply in concise plain text, with key measurements first. Do not use Markdown tables, raw URLs, or code formatting.", **kwargs)
        if not result["answer"].strip():
            raise RuntimeError("empty answer")
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - mask upstream details at the public boundary
        raise HTTPException(503, "Cloudy did not finish. Try again. No sample was substituted.") from None
    evidence = sources(result["tool_results"])
    if live and not any(row["name"] == "Sentinel-2 NDVI" for row in evidence):
        raise HTTPException(503, "No usable satellite evidence was returned. No sample was substituted.")
    return {"answer": result["answer"], "mode": "live" if live else "saved_demo",
            "scope": "Purnea public area · not a farm parcel",
            "evidence": evidence, "partial": result.get("partial", False)}

if os.getenv("CLOUDY_API_ONLY") == "1":
    app.add_api_route("/", health, methods=["GET"], include_in_schema=False)
else:
    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "dist", html=True, check_dir=False), name="app")
