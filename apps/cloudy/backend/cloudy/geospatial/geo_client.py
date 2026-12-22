"""Server-side Cloudy client. Caller supplies calibrated tile and explicit mask."""
import hashlib
import json
import os
import urllib.request
import urllib.error
import base64
import numpy as np
from .geo_contract import SPECS, enc, parse, center, MAX_BODY

HOSTS={"mndwi":"https://ravi8084-deerflow.hf.space","sen2sr":"https://ravi8084-deerflow.hf.space",
       "prithvi":"https://ravi8084-agent11.hf.space"}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None

def payload(method,a,valid,*,tile_center=None):
    product,bands,_=SPECS[method]
    a=np.asarray(a,dtype="<f4");valid=np.asarray(valid)
    if not np.isin(valid,[0,1]).all():raise ValueError("Mask must be binary")
    mask=valid.astype("u1")
    body={"product":product,"bands":bands,"shape":list(mask.shape),"reflectance_f32le":enc(a),"valid_u8":enc(mask)}
    if tile_center is not None:
        if method!="prithvi":raise ValueError("Center supported only by Prithvi")
        body["center_lon_lat"]=list(tile_center)
    raw=json.dumps(body,separators=(",",":"),allow_nan=False).encode()
    parse(raw,method)
    if method=="prithvi":center(raw)
    return raw

def request(method,raw,*,token=None,timeout=180):
    if method not in HOSTS or len(raw)>MAX_BODY:raise ValueError("Invalid model request")
    token=token or os.getenv("CLOUDY_MODELS_HF_TOKEN")
    if not token:raise RuntimeError("Cloudy model Space read token is not configured")
    url=HOSTS[method]+"/v1/geo/"+method
    req=urllib.request.Request(url,data=raw,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=timeout) as res:
        body=res.read(8*1024*1024+1)
    if len(body)>8*1024*1024:raise RuntimeError("Model output exceeded limit")
    result=json.loads(body)
    if result.get("schema")!="cloudy-geo-v1" or result.get("input_sha256")!=hashlib.sha256(raw).hexdigest():raise RuntimeError("Model response provenance mismatch")
    if method=="sen2sr":
        if result.get("preview_only") is not True or result.get("shape")!=[512,512]:raise RuntimeError("Invalid preview response")
        if not base64.b64decode(result["preview_png_base64"],validate=True).startswith(b"\x89PNG\r\n\x1a\n"):raise RuntimeError("Invalid PNG")
    else:
        _,valid,_=parse(raw,method)
        shape=valid.shape
        mask=np.frombuffer(base64.b64decode(result["water_mask_i8"],validate=True),dtype="i1")
        if result.get("shape")!=list(shape) or mask.size!=valid.size or not np.isin(mask,[-1,0,1]).all():raise RuntimeError("Invalid mask response")
        mask=mask.reshape(shape)
        if np.any((mask>=0)&~valid):raise RuntimeError("Model marked unknown pixels as observed")
        if result["total_pixels"]!=mask.size or result["assessed_pixels"]!=int(np.sum(mask>=0)) or result["water_pixels"]!=int(np.sum(mask==1)) or result["flood_confirmed"] is not None:raise RuntimeError("Invalid water evidence")
    return result

def request_area(method,scene,bbox,*,token=None,timeout=180):
    """Send only exact selected public C1 scene and bbox to deerflow."""
    import re
    if method not in {"mndwi","sen2sr"} or not isinstance(scene,str) or not re.fullmatch(r"S2[ABC]_T\d{2}[A-Z]{3}_\d{8}T\d{6}_L2A",scene):
        raise ValueError("Expected exact Sentinel-2 C1 L2A scene")
    w,s,e,n=map(float,bbox)
    if not (-180<=w<e<=180 and -80<=s<n<=84 and max(e-w,n-s)<=.25):
        raise ValueError("Invalid public-area bbox")
    token=token or os.getenv("CLOUDY_MODELS_HF_TOKEN")
    if not token:raise RuntimeError("Cloudy model Space read token is not configured")
    raw=json.dumps({"scene_id":scene,"bbox":[w,s,e,n]},separators=(",",":"),allow_nan=False).encode()
    req=urllib.request.Request(HOSTS[method]+"/v1/geo/area-"+method,data=raw,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=timeout) as res:
        body=res.read(8*1024*1024+1)
    if len(body)>8*1024*1024:raise RuntimeError("Model output exceeded limit")
    result=json.loads(body);source=result.get("source") or {}
    if (result.get("schema")!="cloudy-geo-v1" or result.get("area_request_sha256")!=hashlib.sha256(raw).hexdigest()
        or source.get("scene_id")!=scene or source.get("requested_bbox")!=[w,s,e,n]
        or source.get("source_url")!="https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/"+scene):
        raise RuntimeError("Area response provenance mismatch")
    if method=="sen2sr":
        if result.get("preview_only") is not True or result.get("shape")!=[512,512] or not base64.b64decode(result["preview_png_base64"],validate=True).startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Invalid enhanced preview")
    else:
        mask=np.frombuffer(base64.b64decode(result["water_mask_i8"],validate=True),dtype="i1")
        if (not np.isin(mask,[-1,0,1]).all() or int(result["total_pixels"])!=mask.size
            or int(result["assessed_pixels"])!=int(np.sum(mask>=0)) or int(result["water_pixels"])!=int(np.sum(mask==1))
            or result["flood_confirmed"] is not None or not 0<source["area_cells"]<=mask.size
            or result["assessed_pixels"]>source["area_cells"]):
            raise RuntimeError("Invalid area water evidence")
    return result
