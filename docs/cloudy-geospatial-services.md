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
