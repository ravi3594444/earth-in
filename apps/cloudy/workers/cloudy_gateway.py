"""Additive routes: preserve TED worker app, MCP mount, and original lifespan."""
import asyncio
import json
import os
from starlette.responses import JSONResponse
from starlette.routing import Route
from ted_worker import app

MAX_BODY=10*1024*1024
SLOT=asyncio.Lock()
ENV_KEYS=("PATH","HOME","LANG","LC_ALL","SSL_CERT_FILE","REQUESTS_CA_BUNDLE","CURL_CA_BUNDLE","HTTPS_PROXY","HTTP_PROXY","ALL_PROXY","NO_PROXY")
def child_env():
    e={k:os.environ[k] for k in ENV_KEYS if k in os.environ}
    e.update(OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",MPLBACKEND="Agg",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",HF_HUB_DISABLE_XET="1")
    return e
async def health(_):
    return JSONResponse({"ok":True,"schema":"cloudy-geo-v1","methods":["mndwi","sen2sr","area-mndwi","area-sen2sr"],"load":"on_demand","collector":"preserved"})
async def run(request):
    if SLOT.locked():
        return JSONResponse({"detail":"Worker busy"},status_code=429)
    if request.headers.get("content-type","").split(";")[0]!="application/json":
        return JSONResponse({"detail":"Expected JSON"},status_code=415)
    async with SLOT:
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>MAX_BODY:
                return JSONResponse({"detail":"Request too large"},status_code=413)
            raw.extend(chunk)
        method=request.url.path.rsplit("/",1)[1]
        proc=None
        try:
            proc=await asyncio.create_subprocess_exec("/opt/cloudy-geo/bin/python","/app/geo_worker.py",method,
              stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,env=child_env())
            stdout,_=await asyncio.wait_for(proc.communicate(bytes(raw)),timeout=150)
            if proc.returncode or len(stdout)>8*1024*1024:
                raise RuntimeError
            r=json.loads(stdout)
            code=422 if r.get("status")=="invalid" else 503 if r.get("status")=="unavailable" else 200
            return JSONResponse(r,status_code=code)
        except (ValueError,RuntimeError,OSError,asyncio.TimeoutError):
            return JSONResponse({"detail":"Geospatial worker unavailable"},status_code=503)
        finally:
            if proc and proc.returncode is None:
                proc.kill();await proc.wait()
# Insert before the existing catch-all MCP mount. Do not replace the app/lifespan.
app.router.routes[0:0]=[Route("/v1/geo/health",health),
                         Route("/v1/geo/mndwi",run,methods=["POST"]),
                         Route("/v1/geo/sen2sr",run,methods=["POST"]),
                         Route("/v1/geo/area-mndwi",run,methods=["POST"]),
                         Route("/v1/geo/area-sen2sr",run,methods=["POST"])]
