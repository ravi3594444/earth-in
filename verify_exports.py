"""Independently recompute the report's numbers from exported raster files."""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("report",type=Path)
p.add_argument("directory",type=Path)
a=p.parse_args()
report=json.loads(a.report.read_text(encoding="utf-8"))
d=a.directory
with rasterio.open(d/"sentinel2-ndvi.tif") as f:
    v=f.read(1,masked=True).compressed()
    veg=report["vegetation"]
    assert len(v)==veg["ndvi_valid_land_pixels"]
    assert round(float(v.mean(dtype=np.float64)),6)==veg["mean_ndvi"]
    assert int((v>=veg["green_threshold_ndvi"]).sum())==veg["green_pixels"]
with rasterio.open(d/"sentinel2-water.tif") as f:
    w=f.read(1,masked=True).compressed()
    water=report["surface_water"]
    assert len(w)==water["observed_pixels"]
    assert int(w.sum())==water["water_pixels"]
with rasterio.open(d/"soilgrids-0-5cm.tif") as f:
    for i,key in enumerate(("clay","sand","soc"),1):
        v=f.read(i,masked=True).compressed()
        assert len(v)==report["soil"]["mapped_pixels"]
        assert np.isclose(float(v.mean(dtype=np.float64)),report["soil"]["properties"][key]["mean"],rtol=0,atol=.00005)
m=json.loads((d/"manifest.json").read_text(encoding="utf-8"))
assert m["layers"]==report["exports"]["layers"]
for layer in m["layers"].values():
    for file in layer.get("files",[]):
        assert (d/file["name"]).stat().st_size==file["bytes"]
print("Verified exported pixels against NDVI, optical water and soil report values.")
for key,layer in sorted(m["layers"].items()):
    print(f"{key}: {layer['status']} ({len(layer.get('files',[]))} files)")
