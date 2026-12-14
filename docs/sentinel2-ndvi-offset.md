# Sentinel-2 NDVI calibration check

[Issue #1](https://github.com/ravi3594444/earth-in/issues/1) describes two files from an older reporting checkout, `pipeline.py` and `report_v4.py`. Neither is present in the `earth-in` branch histories available for this change. The code here is `area_data.py`, which already decoded Planetary Computer product XML. This fix covers the AWS COG path; it does not modify or regenerate older report files from the unavailable checkout.

## Read the actual encoding

- Planetary Computer and unmodified L2A product bands: digital number 0 is NoData. For processing baseline >= 04.00, use the red/NIR offsets and quantification from the product XML. Do not infer the processing baseline from the acquisition date. Raw post-04.00 samples 2023/3317 with offsets of -1000 give NDVI **0.387425**, not 0.242322.
- Earth Search Collection 1 COGs: use each asset's scale and offset, unless the COG is explicitly marked already shifted. Do not apply an AWS COG flag to a raw JP2.
- Earth Search legacy COGs: a boolean `earthsearch:boa_offset_applied=true` means no further additive adjustment for an actual COG. Reject post-04.00 legacy COGs when their shift is not established. Published metadata for some legacy scenes is [known to disagree with stored pixels](https://github.com/Element84/earth-search/issues/66).
- No full-band download fallback is added. The CLI still reads remote COG windows. When no usable NDVI can be calculated, it reports insufficient data.

## Same-scene live pixel check

Purnea, 12 November 2026, tile 45RWJ, product baseline 05.13. All three catalogs describe the **same ESA SAFE product** `S2B_MSIL2A_20261112T045029_N0513_R076_T45RWJ_20261112T083857.SAFE`. At (longitude, latitude) (87.470, 25.775), (87.475, 25.780) and (87.467, 25.782) the corrected NDVI was 0.685079365, 0.622822002 and 0.216823785 for all three tiers.

| Tier | Catalog item | Flag | Red DN read | NIR DN read | Shift added |
|---|---|---|---|---|---|
| Planetary Computer | `S2B_MSIL2A_20261112T045029_R076_T45RWJ_20261112T083857` | Absent | 1496, 1552, 2080 | 3654, 3375, 2678 | -1000 |
| Earth Search Collection 1 | `S2B_T45RWJ_20261112T045411_L2A` | Absent | 1496, 1552, 2080 | 3654, 3375, 2678 | -1000 |
| Earth Search legacy | `S2B_45RWJ_20261112_0_L2A` | True | 496, 552, 1080 | 2654, 2375, 1678 | 0 |

The published legacy STAC assets had the same `offset=-0.1` as the raw assets even though the legacy COG pixels were already shifted. The pre-fix AWS unit test applied that offset twice and returned **0.965672** instead of **0.387425**. Run `python -m unittest test_sentinel2_offsets`; `python -m unittest discover` runs the full test suite.

Sources: [Copernicus L2A products](https://sentiwiki.copernicus.eu/web/s2-products#Sentinel-2Products-L2AProducts), [Element 84 COG collections](https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md), [NASA HLS S30](https://hls.gsfc.nasa.gov/products-description/s30/).
