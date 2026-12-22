"""Optional live area MNDWI evidence; bounded output, no raw masks to the LLM."""
import os
from .geo_client import request_area

def water_for_scene(scene, bbox):
    if not os.getenv("CLOUDY_MODELS_HF_TOKEN"):
        return {"status":"unavailable","reason":"Private model worker read token not configured"}
    try:
        result=request_area("mndwi",scene,bbox,timeout=45)
        source=result["source"]
        return {"status":"ok","source_url":source["source_url"],"captured_at":source["date"],
                "method":"MNDWI > 0, Sentinel-2 L2A C1 surface water candidate",
                "sampling_m":source["sampling_m"],"observed_pixels":result["assessed_pixels"],
                "aoi_pixels":source["area_cells"],"water_pixels":result["water_pixels"],
                "observed_pct":round(100*result["assessed_pixels"]/source["area_cells"],4),
                "water_pct_of_assessed":result["water_pct_of_assessed"],"flood_confirmed":None,
                "note":"Optical index estimates candidate surface water. No new flooding claim without baseline and radar evidence.",
                "input_sha256":result["input_sha256"]}
    except Exception:
        return {"status":"unavailable","reason":"No eligible calibrated L2A tile or private worker unavailable"}
