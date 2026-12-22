"""Exact-scene L2A C1 tile extraction for the light model services. No full scene downloads."""
import json,math,time,os,urllib.request,urllib.parse
import certifi
import numpy as np
import rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import transform,transform_bounds
from rasterio.features import geometry_mask

HOST="e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com"
CATALOG="https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/"
BANDS={"B03":"green","B11":"swir16","B04":"red","B02":"blue","B08":"nir"}
def item(scene):
    import re
    if not isinstance(scene,str) or not re.fullmatch(r"S2[ABC]_T\d{2}[A-Z]{3}_\d{8}T\d{6}_L2A",scene):raise ValueError("Expected C1 scene ID")
    with urllib.request.urlopen(CATALOG+scene,timeout=25) as r:
        item=json.load(r)
    if item.get("id")!=scene or item.get("collection")!="sentinel-2-c1-l2a":raise ValueError("Scene collection mismatch")
    return item

def prepare(scene,bbox,method,timeout_s=70):
    deadline=time.monotonic()+timeout_s
    if method not in ("mndwi","sen2sr"):raise ValueError("Only L2A light services supported")
    w,s,e,n=map(float,bbox)
    if not -180<=w<e<=180 or not -80<=s<n<=84 or max(e-w,n-s)>.25:raise ValueError("Invalid or oversized area bbox")
    x=item(scene);crs="EPSG:6933"
    west,south,east,north=transform_bounds("EPSG:4326",crs,w,s,e,n,densify_pts=21)
    if method=="sen2sr":
        step=10
        cx=(west+east)/2;cy=(south+north)/2
        left=math.floor(cx/step)*step-640;top=math.ceil(cy/step)*step+640
        shape=(128,128);tr=from_origin(left,top,step,step)
        # only assess pixels also inside the requested bbox
    else:
        step=20;left=math.floor(west/step)*step;top=math.ceil(north/step)*step
        shape=(math.ceil((top-south)/step),math.ceil((east-left)/step))
        if any(d>512 for d in shape):raise ValueError("Area exceeds one MNDWI tile; split it")
        tr=from_origin(left,top,step,step)
    lon=[w,e,e,w,w];lat=[s,s,n,n,s];xx,yy=transform("EPSG:4326",crs,lon,lat)
    aoi=geometry_mask([{"type":"Polygon","coordinates":[list(zip(xx,yy))]}],out_shape=shape,transform=tr,invert=True)
    if not aoi.any():raise ValueError("No area cells inside tile")
    receipts={}
    def read(key,spectral=False):
        a=x["assets"][key];url=a["href"];p=urllib.parse.urlsplit(url)
        if p.scheme!="https" or p.netloc!=HOST or p.query or not p.path.endswith(".tif") or not p.path.startswith("/sentinel-2-c1-l2a/"):
            raise ValueError("Unsupported COG origin")
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError("Tile read budget")
        req=urllib.request.Request(url,headers={"Range":"bytes=0-1"})
        with urllib.request.urlopen(req,timeout=min(12,remaining)) as r:
            if r.status!=206 or not r.headers.get("Content-Range","").startswith("bytes 0-1/"):
                raise ValueError("Provider did not honor byte ranges")
            etag=r.headers.get("ETag");r.read(2)
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_TIMEOUT=str(max(1,min(12,int(remaining)))),
                          GDAL_HTTP_MAX_RETRY="0",CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                          GDAL_HTTP_CAINFO=os.getenv("REQUESTS_CA_BUNDLE") or os.getenv("CURL_CA_BUNDLE") or certifi.where()):
            with rasterio.open(url) as ds:
                with WarpedVRT(ds,crs=crs,transform=tr,width=shape[1],height=shape[0],src_nodata=0,nodata=0,
                  resampling=Resampling.nearest) as v:
                    a0=v.read(1).astype("float32")
        record={"url":url,"etag":etag,"read":"COG window after HTTP range verification"}
        receipts[key]=record
        valid=np.isfinite(a0)&(a0!=0)
        if spectral:
            info=a["raster:bands"][0];scale=float(info["scale"]);offset=float(info["offset"])
            if not math.isfinite(scale) or scale<=0 or not math.isfinite(offset):raise ValueError("Missing reflectance calibration")
            a0=a0*scale+offset;record.update(scale=scale,offset=offset)
        return a0,valid
    scl,_=read("scl");valid=aoi&np.isin(scl,[4,5,6])
    if valid.sum()/int(aoi.sum())<.8:raise ValueError("Less than 80% of in-area tile usable")
    requested=("B03","B11") if method=="mndwi" else ("B04","B03","B02","B08")
    arrays=[]
    for b in requested:
        a,mask=read(BANDS[b],True);valid&=mask;arrays.append(a)
    if valid.sum()/int(aoi.sum())<.8:raise ValueError("Less than 80% of in-area tile valid in all bands")
    a=np.stack(arrays);a[:,~valid]=0
    return a,valid,{"scene_id":scene,"date":x["properties"]["datetime"],"source_url":CATALOG+scene,
       "product":"Sentinel-2 L2A C1","crs":crs,"transform":list(tr),"sampling_m":step,"requested_bbox":[w,s,e,n],
       "shape":list(shape),"area_cells":int(aoi.sum()),"valid_cells":int(valid.sum()),"assets":receipts,
       "scope":"centered 1.28 km square clipped to area" if method=="sen2sr" else "area bbox sampled at 20m"}
