# Cloudy private model services
- deerflow: existing TED collector/MCP preserved; GET /v1/geo/health, POST /v1/geo/mndwi, POST /v1/geo/sen2sr; exact C1 scene/bbox endpoints POST /v1/geo/area-mndwi and POST /v1/geo/area-sen2sr. Independent worker process on demand, no collector credentials inherited.
- agent11: private CPU-only Prithvi endpoint GET /v1/geo/health, POST /v1/geo/prithvi, lazily loads the fixed validated checkpoint.
- deer: optional server-only CLOUDY_MODELS_HF_TOKEN must be a read-only HF token with access to both private Spaces. Never expose in frontend, logs, prompts or repo. No token = optional tool omitted; do not use the write credential that deployed the Spaces as a permanent runtime key.
- Input is versioned product and band order, calibrated little-endian float32 reflectance as base64, explicit uint8 validity mask and shape. No remote URLs or arbitrary code. 10 MB request cap, private ingress.
- MNDWI uses calibrated L2A C1 green/SWIR1 at 20 m, not raster zero-fill. -1 unknown; water index alone does not establish new flood. The optional ADK tool asks only after current area evidence, keeps exact item date and source and returns compact numbers rather than base64.
- SEN2SRLite uses 128x128 RGBN L2A at intended 10 m analysis grid, returns a transparent 512x512 preview, not measurement evidence. The deerflow L2A adapter yields a centered 1.28 km tile clipped to the selected area. No use of enhanced pixels in NDVI or flood calculations.
- Prithvi requires 512x512 L1C blue/green/red/narrow NIR/SWIR1/SWIR2 with valid mask. Do not pass L2A/raw DNs; live keyless L1C retrieval/source QA is not wired, so not an automatic ADK path. Public held-out chip network test is not flood ground truth for an arbitrary farm.
- Original worker backups: before-cloudy-light-models-20261222 and before-cloudy-inference-api-20261222.
- Model API clients do not follow redirects, enforce fixed host and verify input hash and response mask/counts.

## Verified staging evidence (22 December 2026)
Both private Space model endpoints responded successfully with known inputs and denied signed-out access. Prithvi API re-evaluated India_900498 on CPU; water IoU 91.9146%, inference 4.693 seconds, total request 11.867 seconds. Validity mask zeroes unknown pixels at input, so this is a near (not bit-exact) reproduction of the earlier 91.9245% test. Deerflow preserved /health collector and tested original SR sample.
Real Purnea exact scene S2C_T45RWJ_20261217T045343_L2A, 17 December 2026, bbox [87.46168,25.75880,87.48142,25.77666]:
- MNDWI: 8 positive cells among 9,690 assessed 20m cells (0.082559% of assessed area; 100% of in-AOI cells assessed). Client wall time 8.979s. This is a surface-water candidate, not a confirmed flood.
- SEN2SRLite: 128x128 input 10m sample (centered 1.28km tile, all valid), 512x512 enhanced preview at 4x grid. Model time 0.526s; client time 21.307s including data retrieval and model loading. Original 10m data remain evidence.
- Agent11 head 34a85409b991aff774e5fd96998bceeaa49eec0c, deerflow head de882bf2ffab5391b55e945ddc99fe683cea0d29.
- Worker source in apps/cloudy/workers. For Space builds, copy backend/cloudy/geospatial/geo_contract.py alongside worker files as geo_contract.py. Each Dockerfile assumes that layout; deerflow retains its existing ted_worker.py and requirements.txt. Deploy only private Spaces. The backend connector is not deployed to deer yet; do not claim a live ADK turn.
