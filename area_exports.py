"""Files for an area request: unscaled provider samples and documented derived products."""
import csv
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import rasterio as rio
from PIL import Image, ImageDraw, ImageFont


class Exports:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        if any(self.directory.iterdir()):
            raise ValueError("The export directory must be new or empty.")
        self.layers = {}

    def record(self, layer, **fields):
        self.layers.setdefault(layer, {}).update(fields)

    def _write(self, layer, filename, writer, **meta):
        path = self.directory / filename
        fd, temp = tempfile.mkstemp(dir=self.directory, suffix=path.suffix)
        os.close(fd)
        try:
            writer(Path(temp))
            os.replace(temp, path)
        finally:
            Path(temp).unlink(missing_ok=True)
        self.layers.setdefault(layer, {}).setdefault("files", []).append(
            dict(name=filename, bytes=path.stat().st_size, **meta))

    def raster(self, layer, name, array, crs, transform, descriptions, nodata):
        array = np.asarray(array)
        if array.ndim == 2:
            array = array[None, :, :]
        def write(p):
            with rio.open(p, "w", driver="GTiff", height=array.shape[1],
                          width=array.shape[2], count=array.shape[0], dtype=array.dtype,
                          crs=crs, transform=transform, nodata=nodata,
                          compress="deflate", tiled=True) as dst:
                dst.write(array)
                dst.descriptions = tuple(descriptions)
        self._write(layer, name, write, format="GeoTIFF", bands=descriptions,
                    width=array.shape[2], height=array.shape[1], crs=str(crs),
                    resolution=[abs(transform.a), abs(transform.e)])

    def png(self, layer, name, rgba, title, detail, lines):
        def write(p):
            map_image = Image.fromarray(rgba)
            map_image.thumbnail((880, 740), Image.Resampling.NEAREST)
            map_image = map_image.resize((map_image.width * 2, map_image.height * 2), Image.Resampling.NEAREST) if max(map_image.size) < 260 else map_image
            canvas = Image.new("RGB", (max(670, map_image.width + 48), 135 + map_image.height + 20 * len(lines)), "#101b25")
            draw = ImageDraw.Draw(canvas)
            draw.text((24, 15), title, font=ImageFont.load_default(size=25), fill="#f0f8ff")
            draw.text((24, 54), detail, font=ImageFont.load_default(size=14), fill="#b8cbdc")
            x = (canvas.width - map_image.width) // 2
            canvas.paste(map_image, (x, 84), map_image)
            for i, line in enumerate(lines):
                draw.text((24, 101 + map_image.height + 20*i), line,
                          font=ImageFont.load_default(size=14), fill="#d1e1ee")
            canvas.save(p, format="PNG")
        self._write(layer, name, write, format="PNG", note="Rendered preview; GeoTIFF holds georeferencing.")

    def json(self, layer, name, obj):
        self._write(layer, name, lambda p: p.write_text(
            json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2)+"\n", encoding="utf-8"), format="JSON")

    def csv(self, layer, name, columns, rows):
        def write(p):
            with p.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, columns, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)
        self._write(layer, name, write, format="CSV", columns=columns)


def rgba(rgb, mask):
    colors = np.broadcast_to(rgb, (*mask.shape, 3)).astype("uint8")
    return np.dstack([colors, mask.astype("uint8") * 255])


def optical_exports(out, source, scl, aoi, grid, ndvi=None, rgb=None, raw_bands=None, green=None):
    crs, _, tr, _, step = grid
    observed = aoi & np.isin(scl, (4, 5, 6))
    detail = f"{source['captured_at'][:10]}  |  {step} m analysis grid  |  {source['area_observed_pct']:.1f}% area assessed"
    credits = f"Contains modified Copernicus Sentinel data via {source.get('provider','Microsoft Planetary Computer')}."
    if ndvi is not None:
        out.record("ndvi", status="ok", source=source, green_threshold=green, units="unitless")
        out.raster("ndvi", "sentinel2-ndvi.tif", ndvi, crs, tr, ["NDVI"], np.nan)
        valid = np.isfinite(ndvi)
        scaled = np.nan_to_num(np.clip(ndvi, 0, 1))
        palette = np.array([[169,104,60],[224,196,109],[127,167,82],[40,122,86],[7,74,61]])
        colors = palette[np.digitize(scaled, [0.2, 0.4, 0.6, 0.8])]
        out.png("ndvi", "sentinel2-ndvi.png", rgba(colors, valid), "Vegetation index (NDVI)", detail,
                ["Brown: low NDVI  |  Dark green: high NDVI  |  Dark background: not assessed",
                 f"Greenness cutoff: {green:.2f}. Not a crop-only assessment.", credits])
    else:
        water = np.where(observed, (scl == 6).astype("uint8"), 255).astype("uint8")
        out.record("surface_water", status="ok", source=source, values={"0":"assessed nonwater","1":"water","255":"not assessed"})
        out.raster("surface_water", "sentinel2-water.tif", water, crs, tr, ["Optical surface water classification"], 255)
        colors = np.where((scl == 6)[..., None], [48, 164, 241], [133, 141, 115])
        out.png("surface_water", "sentinel2-water.png", rgba(colors, observed), "Observed surface water", detail,
                ["Blue: detected water  |  Olive: assessed nonwater  |  Dark: unobserved",
                 "Surface water alone does not confirm flooding.", credits])
        out.record("classification", status="ok", source=source)
        out.raster("classification", "sentinel2-scl.tif", np.where(aoi,scl,0), crs, tr, ["Sentinel-2 scene classification code"], 0)
    if rgb is not None:
        valid = aoi & np.isfinite(rgb).all(axis=0)
        render = np.moveaxis(np.nan_to_num(np.clip(rgb,0,255)), 0, -1)
        out.record("natural_color", status="ok", source=source)
        out.png("natural_color", "sentinel2-rgb.png", rgba(render, valid), "Sentinel-2 natural color", detail,
                ["Provider visual colors. Clouds remain visible if captured.", credits])
    if raw_bands:
        out.record("sentinel2_bands", status="ok", source=source, units="native stored digital numbers, not reflectance")
        bands = np.stack([np.where(aoi, v, np.nan) for v in raw_bands.values()])
        out.raster("sentinel2_bands", "sentinel2-bands.tif", bands, crs, tr, list(raw_bands), np.nan)
