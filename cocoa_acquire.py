"""Acquire small archival forest windows without sending farm boundary files."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from shutil import rmtree

import rasterio
from rasterio.windows import Window, from_bounds
import requests

HANSEN_BASE = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13"
JRC_BASE = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/FOREST/GFC2020/LATEST/tiles"
MAX_PIXELS = 2_000_000
EPS = 1e-8
NAMES = {"forest": "forest.tif", "loss_year": "loss-year.tif", "data_mask": "data-mask.tif"}


def tile_plan(bounds):
    """Select the one common 10-degree tile enclosing W,S,E,N."""
    w, s, e, n = bounds
    if not all(map(math.isfinite, bounds)) or not (-180 <= w < e <= 180 and -60 <= s < n <= 80):
        raise ValueError("bbox must be numeric W S E N within lon ±180°, lat −60° to 80°, not crossing the antimeridian")
    left = math.floor(w / 10) * 10
    top = math.ceil(n / 10) * 10
    if e > left + 10 or s < top - 10:
        raise ValueError("bbox spans multiple 10° tiles; split into tile-contained runs or supply prebuilt local mosaics")
    ns, ew = ("N" if top >= 0 else "S"), ("E" if left >= 0 else "W")
    ud = f"{abs(top):02}{ns}_{abs(left):03}{ew}"
    jd = f"{ns}{abs(top)}_{ew}{abs(left)}"
    # A first-pass cap even for dry-run; verify native window sizes before reading.
    if math.ceil((e - w) * 12000 + 4) * math.ceil((n - s) * 12000 + 4) > MAX_PIXELS:
        raise ValueError("bbox is too large for a single bounded clip; request a smaller region")
    return {
        "forest": f"{JRC_BASE}/JRC_GFC2020_V4_{jd}.tif",
        "loss_year": f"{HANSEN_BASE}/Hansen_GFC-2025-v1.13_lossyear_{ud}.tif",
        "data_mask": f"{HANSEN_BASE}/Hansen_GFC-2025-v1.13_datamask_{ud}.tif",
    }


def require_ranges(url):
    """Check a public endpoint supports a true byte-range GET, with no redirect."""
    with requests.get(
        url, headers={"Range": "bytes=0-0", "Accept-Encoding": "identity"},
        timeout=(10, 20), allow_redirects=False, stream=True,
    ) as reply:
        cr = reply.headers.get("Content-Range", "")
        if reply.status_code != 206 or not re.fullmatch(r"bytes 0-0/[1-9][0-9]*", cr):
            raise ValueError(f"upstream did not honor byte ranges (HTTP {reply.status_code}): {url}")
        return {k.lower(): reply.headers[k] for k in ("ETag", "Last-Modified") if k in reply.headers}


def source_window(src, bounds):
    if src.crs != rasterio.crs.CRS.from_epsg(4326) or abs(src.transform.b) > EPS or abs(src.transform.d) > EPS:
        raise ValueError("expected an unrotated WGS84 raster")
    if src.transform.a <= 0 or src.transform.e >= 0:
        raise ValueError("expected a north-up raster")
    if src.count != 1 or src.dtypes[0] != "uint8":
        raise ValueError("expected single-band byte source")
    w, s, e, n = bounds
    if w < src.bounds.left - EPS or s < src.bounds.bottom - EPS or e > src.bounds.right + EPS or n > src.bounds.top + EPS:
        raise ValueError("source does not cover the requested bbox")
    q = from_bounds(w, s, e, n, src.transform)
    x0, y0 = max(0, math.floor(q.col_off + EPS) - 1), max(0, math.floor(q.row_off + EPS) - 1)
    x1 = min(src.width, math.ceil(q.col_off + q.width - EPS) + 1)
    y1 = min(src.height, math.ceil(q.row_off + q.height - EPS) + 1)
    cols, rows = x1 - x0, y1 - y0
    if min(cols, rows) <= 0 or cols * rows > MAX_PIXELS:
        raise ValueError("raster window is empty or exceeds pixel safety limit")
    if cols == src.width and rows == src.height:
        raise ValueError("refusing to read a complete source tile")
    return Window(x0, y0, cols, rows)


def write_clip(src, window, destination):
    width, height = int(window.width), int(window.height)
    transform = src.window_transform(window)
    data = src.read(1, window=window, masked=True)
    with rasterio.Env(GDAL_TIFF_INTERNAL_MASK=True), rasterio.open(
        destination, "w", driver="GTiff", dtype="uint8", count=1, width=width,
        height=height, crs=src.crs, nodata=src.nodata, transform=transform, compress="deflate",
    ) as out:
        out.write(data.data, 1)
        if data.mask.any():
            out.write_mask(~data.mask)
    with destination.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {"width": width, "height": height, "sha256": digest}


def acquire(bounds, out):
    """Fetch source windows into a new directory; no full downloads."""
    urls = tile_plan(bounds)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        grid = None
        layers = {}
        with rasterio.Env(
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="25",
            GDAL_HTTP_CONNECTTIMEOUT="10", GDAL_HTTP_UNSAFESSL="NO",
            GDAL_HTTP_MAX_RETRY="1",
        ):
            for role, url in urls.items():
                headers = require_ranges(url)
                with rasterio.open("/vsicurl/" + url) as src:
                    window = source_window(src, bounds)
                    if role != "forest":
                        this_grid = (src.transform, src.shape, window)
                        if grid is not None and grid != this_grid:
                            raise ValueError("Hansen loss-year and data-mask grids differ")
                        grid = this_grid
                    layers[role] = dict(
                        write_clip(src, window, out / NAMES[role]), url=url,
                        filename=NAMES[role], source_headers=headers,
                    )
        manifest = {
            "schema_version": 1,
            "bbox_wgs84": list(bounds), "source_age": {"forest": 2020, "loss_max_year": 2025},
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "source_citations": {
                "forest": "Bourgoin et al. (2026), European Commission Joint Research Centre, Global map of forest cover 2020 v4, doi:10.2905/JRC.3KATEH8",
                "loss_year_and_data_mask": "Hansen/UMD/Google/USGS/NASA, Global Forest Change v1.13; CC BY 4.0",
            },
            "layers": layers,
        }
        with (out / "sources.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
            f.write("\n")
        return manifest
    except BaseException:
        rmtree(out, ignore_errors=True)
        raise


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("W", "S", "E", "N"))
    p.add_argument("--out", type=Path, help="new output directory (required for online acquisition)")
    p.add_argument("--allow-network", action="store_true", help="explicitly request public provider byte ranges")
    args = p.parse_args(argv)
    try:
        if args.allow_network:
            if args.out is None:
                raise ValueError("--out is required with --allow-network")
            data = acquire(args.bbox, args.out)
        else:
            data = {"status": "plan_only", "bbox_wgs84": args.bbox, "sources": tile_plan(args.bbox)}
    except (ValueError, OSError, rasterio.errors.RasterioError, requests.RequestException) as exc:
        p.exit(2, f"cocoa_acquire: {exc}\n")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
