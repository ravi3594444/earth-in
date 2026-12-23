"""Geometry-only native-pixel support benchmark; not a crop diagnosis or accuracy test."""

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pyproj
import shapely as sh
from shapely.geometry import box, shape
from shapely.ops import transform

ROOT = Path(__file__).parent


def boundary(level, name):
    data = json.loads((ROOT / f"{level}.geojson").read_text())
    return shape(
        next(
            f["geometry"]
            for f in data["features"]
            if f["properties"]["shapeName"] == name
        )
    )


@lru_cache(maxsize=10)
def projection(zone):
    return pyproj.Transformer.from_crs(4326, 32600 + zone, always_xy=True).transform


def metrics(g, resolution, xoff, yoff):
    x0, y0, x1, y1 = g.bounds
    size = resolution
    xs = (
        np.arange(math.floor((x0 - xoff) / size), math.ceil((x1 - xoff) / size)) * size
        + xoff
    )
    ys = (
        np.arange(math.floor((y0 - yoff) / size), math.ceil((y1 - yoff) / size)) * size
        + yoff
    )
    x, y = np.meshgrid(xs, ys)
    pixels = sh.box(x.ravel(), y.ravel(), x.ravel() + size, y.ravel() + size)
    intersect_area = sh.area(sh.intersection(g, pixels))
    assert abs(intersect_area.sum() - g.area) < 1e-5 * max(1, g.area)
    full = sh.covers(g, pixels)
    # 1.5 m sensitivity example, not a validated point-spread-function or safety threshold.
    inset = g.buffer(-1.5)
    inset_full = sh.covers(inset, pixels)
    return {
        "full": int(full.sum()),
        "partial": int(((intersect_area > 1e-8) & ~full).sum()),
        "full_area_fraction": float(full.sum() * size * size / g.area),
        "inset_full": int(inset_full.sum()),
    }


def aggregate(gs):
    projected = [
        transform(projection(int((p.centroid.x + 180) // 6) + 1), p) for p in gs
    ]
    area = np.array([p.area for p in projected])
    result = {
        "n": len(gs),
        "area_m2_quantiles": dict(
            zip(
                ["min", "p10", "p50", "p90", "max"],
                np.quantile(area, [0, 0.1, 0.5, 0.9, 1]).tolist(),
            )
        ),
        "under_1000m2": int((area < 1000).sum()),
        "native_grids": {},
    }
    for size in [10, 20]:
        rows = [
            [
                metrics(p, size, size * fx, size * fy)
                for fx in (0, 0.25, 0.5, 0.75)
                for fy in (0, 0.25, 0.5, 0.75)
            ]
            for p in projected
        ]
        full = np.array([[x["full"] for x in row] for row in rows])
        inset = np.array([[x["inset_full"] for x in row] for row in rows])
        fraction = np.array([[x["full_area_fraction"] for x in row] for row in rows])
        partial = np.array([[x["partial"] for x in row] for row in rows])
        d = {
            "full_count_standard_quantiles": np.quantile(
                full[:, 0], [0, 0.1, 0.5, 0.9, 1]
            ).tolist(),
            "partial_count_standard_quantiles": np.quantile(
                partial[:, 0], [0, 0.1, 0.5, 0.9, 1]
            ).tolist(),
            "full_area_fraction_standard_quantiles": np.quantile(
                fraction[:, 0], [0, 0.1, 0.5, 0.9, 1]
            ).tolist(),
            "zero_full_all_16_phases": int((full.max(axis=1) == 0).sum()),
            "phase_sensitive_at_one_cell": int(
                ((full.min(axis=1) == 0) & (full.max(axis=1) > 0)).sum()
            ),
            "hypothetical_gates": {},
        }
        for k in (1, 3, 5):
            d["hypothetical_gates"][str(k)] = {
                "area_possible": int((area >= k * size * size).sum()),
                "standard": int((full[:, 0] >= k).sum()),
                "all_16_phases": int((full.min(axis=1) >= k).sum()),
                "any_16_phases": int((full.max(axis=1) >= k).sum()),
                "standard_inset_1_5m": int((inset[:, 0] >= k).sum()),
            }
        result["native_grids"][str(size)] = d
    return result


def main():
    p = pq.read_table(ROOT / "india.parquet")
    g = sh.from_wkb(p["geometry"].to_pylist())
    assert np.all(sh.is_valid(g))
    assert all(~sh.is_empty(g))
    assert len(set(p["id"].to_pylist())) == len(g)
    bihar = boundary("ADM1", "Bihar")
    purnia = boundary("ADM2", "Purnia")
    pilot = box(87.46168, 25.75880, 87.48142, 25.77666)
    cohorts = {
        "Bihar": g[sh.covers(bihar, g)],
        "Purnia district": g[sh.covers(purnia, g)],
    }
    out = {
        "dataset": {
            "source": "https://data.source.coop/kerner-lab/fields-of-the-world-india/boundaries_india_2016.parquet",
            "rows": len(g),
            "unique_id_count": len(set(p["id"].to_pylist())),
            "determination_dates": sorted(
                {str(x) for x in p["determination_datetime"].to_pylist()}
            ),
            "valid_polygons": int(sh.is_valid(g).sum()),
        },
        "hashes": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                ROOT / "india.parquet",
                ROOT / "ADM1.geojson",
                ROOT / "ADM2.geojson",
            ]
        },
        "overlap": {
            "pilot_intersect": int(sh.intersects(pilot, g).sum()),
            "Bihar_intersect": int(sh.intersects(bihar, g).sum()),
            "Purnia_intersect": int(sh.intersects(purnia, g).sum()),
        },
        "cohorts": {name: aggregate(gg) for name, gg in cohorts.items()},
        "limits": "Geometry only. Historical image interpretation sample, not a probability sample of farms. No scene QA, radiometry, cloud, crop measurements or diagnosis. Standard native UTM grid and 16 hypothetical translation phases; no resampling. Gate counts are sensitivity examples, not validated gates.",
    }
    (ROOT / "geometry-support.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
