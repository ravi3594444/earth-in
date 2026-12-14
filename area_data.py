#!/usr/bin/env python3
"""On-demand area observations from Planetary Computer, ISRIC and OpenWeather."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit

import numpy as np
from pyproj import CRS, Geod, Transformer
import rasterio as rio
from rasterio.features import geometry_mask
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
import requests

from area_exports import Exports, optical_exports

PC = "https://planetarycomputer.microsoft.com"
OSM = "https://nominatim.openstreetmap.org"
OSM_POLICY = "https://operations.osmfoundation.org/policies/nominatim/"
S2 = "sentinel-2-l2a"
EARTH_SEARCH = "https://earth-search.aws.element84.com/v1"
EARTH_SEARCH_S2 = "sentinel-2-c1-l2a"
EARTH_SEARCH_LEGACY_S2 = "sentinel-2-l2a"
RESEARCH_SOURCES = frozenset({"earthengine","planet","openmeteo"})
RESEARCH_LABEL = "NONCOMMERCIAL RESEARCH ONLY"
AWS_ASSET_HOST = "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com"
AWS_COG_HOSTS = {
    EARTH_SEARCH_S2: AWS_ASSET_HOST,
    EARTH_SEARCH_LEGACY_S2: "sentinel-cogs.s3.us-west-2.amazonaws.com",
}
AWS_BANDS = dict(SCL="scl", B01="coastal", B02="blue", B03="green", B04="red",
                 B05="rededge1", B06="rededge2", B07="rededge3", B08="nir",
                 B8A="nir08", B09="nir09", B11="swir16", B12="swir22")
SOIL_CRS = CRS.from_proj4("+proj=igh +datum=WGS84 +units=m +no_defs")
WCS_CRS = "http://www.opengis.net/def/crs/EPSG/0/152160"
SOIL = {"clay": "percent", "sand": "percent", "soc": "g/kg"}
S2_OPTIONS = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=1,
                  GDAL_HTTP_CONNECTTIMEOUT=12, GDAL_HTTP_TIMEOUT=25,
                  CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tiff", GDAL_PAM_ENABLED="NO",
                  GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES")
ATTRIBUTION = {
    "satellite": "Contains modified Copernicus Sentinel data, processed via Microsoft Planetary Computer.",
    "soil": "ISRIC – World Soil Information, SoilGrids 2.0 (CC BY 4.0).",
    "weather": "Weather data by OpenWeather; retain required attribution when returned.",
}

class DataError(Exception):
    """Safe diagnostic that does not contain headers, secrets or signed URLs."""

def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")

def fetch(session, url, params=None, limit=4_000_000, service="source", headers=None):
    try:
        with session.get(url, params=params, headers=headers, stream=True, timeout=(12, 35)) as response:
            if not response.ok:
                raise DataError(f"{service}: HTTP {response.status_code}")
            buf = bytearray()
            for chunk in response.iter_content(65536):
                buf.extend(chunk)
                if len(buf) > limit:
                    raise DataError(f"{service}: response exceeded the configured size limit")
            return bytes(buf)
    except requests.RequestException as exc:
        raise DataError(f"{service}: {type(exc).__name__}") from None

def get_json(session, url, params=None, service="source"):
    try:
        return json.loads(fetch(session, url, params, service=service))
    except (UnicodeError, ValueError):
        raise DataError(f"{service}: provider did not return valid JSON") from None

def bbox_value(values):
    w, s, e, n = map(float, values)
    if not all(map(math.isfinite, (w, s, e, n))) or not (-180 <= w < e <= 180 and -80 <= s < n <= 84):
        raise DataError("Expected west south east north, latitudes -80…84, without crossing the antimeridian.")
    return [w, s, e, n]

def perimeter(bbox, segments=64):
    w, s, e, n = bbox
    return [*[(v,s) for v in np.linspace(w,e,segments,endpoint=False)],
            *[(e,v) for v in np.linspace(s,n,segments,endpoint=False)],
            *[(v,n) for v in np.linspace(e,w,segments,endpoint=False)],
            *[(w,v) for v in np.linspace(n,s,segments,endpoint=False)], (w,s)]

def geocode(session, query, base, public, cache):
    base = base.rstrip("/")
    if urlsplit(base).scheme != "https" or not urlsplit(base).hostname:
        raise DataError("Use an HTTPS Nominatim endpoint.")
    is_public = urlsplit(base).hostname == "nominatim.openstreetmap.org"
    if is_public and not public:
        raise DataError(f"Public Nominatim is opt-in for deliberate, low-volume, user-triggered lookups. Review {OSM_POLICY}; use --public-nominatim or configure your own provider.")
    if not (1 <= len(query) <= 200):
        raise DataError("Enter a public place name up to 200 characters; do not submit private addresses.")
    cache.parent.mkdir(parents=True, exist_ok=True)
    key = base + "|" + " ".join(query.casefold().split())
    with closing(sqlite3.connect(cache, timeout=60)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS hits (k TEXT PRIMARY KEY, v TEXT, ts REAL)")
        db.execute("CREATE TABLE IF NOT EXISTS paced (base TEXT PRIMARY KEY, ts REAL)")
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        saved = db.execute("SELECT v FROM hits WHERE k=? AND ts>?", (key,time.time()-30*86400)).fetchone()
        if saved:
            return json.loads(saved[0]), True
        marker = db.execute("SELECT ts FROM paced WHERE base=?", (base,)).fetchone()
        if marker:
            time.sleep(min(1.1, max(0, 1.1-(time.time()-marker[0]))))
        try:
            found = get_json(session, base+"/search", {"q":query,"format":"jsonv2","limit":5}, "Nominatim")
            if not isinstance(found, list) or not found:
                raise DataError("No place matched. Try city plus state/country, or supply --bbox.")
            result = found[0]
            db.execute("INSERT OR REPLACE INTO hits VALUES (?,?,?)", (key,json.dumps(result),time.time()))
        finally:
            db.execute("INSERT OR REPLACE INTO paced VALUES (?,?)", (base,time.time()))
            db.commit()
        return result, False

def build_area(args, session):
    if args.area:
        if args.radius_km is not None:
            raise DataError("--radius-km is only used with --center.")
        base = args.nominatim_url or (OSM if args.public_nominatim else "")
        if not base:
            raise DataError(f"Set NOMINATIM_URL for your provider, or for an eligible manual lookup read {OSM_POLICY} and add --public-nominatim.")
        found, cached = geocode(session,args.area,base,args.public_nominatim,args.cache)
        s,n,w,e = found["boundingbox"]
        lat,lon = float(found["lat"]),float(found["lon"])
        bbox = bbox_value((w,s,e,n))
        return dict(input="place",query=args.area,label=found["display_name"],place_type=found.get("addresstype"),
                    geometry_description="Geocoder bounding box, not an administrative boundary",
                    bbox=bbox,center=[lat,lon],geocoder={"source":"Nominatim","endpoint":base,
                    "osm_type":found.get("osm_type"),"osm_id":found.get("osm_id"),"cache_hit":cached,
                    "attribution":"© OpenStreetMap contributors (ODbL)","attribution_url":"https://www.openstreetmap.org/copyright"}), perimeter(bbox)
    if args.bbox:
        if args.radius_km is not None:
            raise DataError("--radius-km is only used with --center.")
        w,s,e,n = bbox_value(args.bbox)
        b = [w,s,e,n]
        return dict(input="bbox",label=args.label or "Provided area",bbox=b,center=[(s+n)/2,(w+e)/2]), perimeter(b)
    lat,lon = args.center
    rad = args.radius_km
    if rad is None or not 0 < rad <= 100 or not -80 < lat < 84 or not -180 < lon < 180:
        raise DataError("--center LAT LON requires --radius-km greater than 0 and at most 100.")
    ring = [Geod(ellps="WGS84").fwd(lon,lat,az,rad*1000)[:2] for az in range(0,360,2)]
    ring.append(ring[0])
    xs,ys = zip(*ring)
    bbox = bbox_value([min(xs),min(ys),max(xs),max(ys)])
    if bbox[2]-bbox[0] > 180:
        raise DataError("Radius crossing the antimeridian is not supported.")
    return dict(input="radius", label=args.label or "Provided radius",bbox=bbox,center=[lat,lon],
                radius_km=rad,geometry_description="Geodesic circle in WGS84"), ring

def project_ring(ring, crs):
    t = Transformer.from_crs(4326, crs, always_xy=True)
    x,y=t.transform(*zip(*ring))
    return list(zip(x,y))

def bounds(ring):
    x,y=zip(*ring)
    return min(x),min(y),max(x),max(y)

def polygon_mask(ring, shape, transform):
    return geometry_mask([{"type":"Polygon","coordinates":[ring]}],out_shape=shape,transform=transform,invert=True)

def analysis_grid(ring, resolution, crs="EPSG:6933"):
    projected = project_ring(ring,crs)
    w,s,e,n = bounds(projected)
    if (e-w)*(n-s)>100_000*10**6:
        raise DataError("Area exceeds 100,000 km². Split the request into smaller areas.")
    # Keep the operation bounded in memory and select a 10 m multiple if it must be coarsened.
    step=max(resolution, 10*math.ceil(math.sqrt((e-w)*(n-s)/1_950_000)/10))
    while True:
        w0=math.floor(w/step)*step
        n0=math.ceil(n/step)*step
        shape=(math.ceil((n0-s)/step),math.ceil((e-w0)/step))
        if math.prod(shape)<=2_000_000: break
        step+=10
    transform=from_origin(w0,n0,step,step)
    aoi=polygon_mask(projected,shape,transform)
    if not np.any(aoi):
        raise DataError("Area is too small for the selected satellite sampling grid; use a larger area.")
    return crs,shape,transform,aoi,step

def stac_items(session, bbox, start, end, limit=36, collection=S2, *, catalog=None):
    catalog=catalog or PC+"/api/stac/v1"
    query={"collections":collection,"bbox":",".join(map(str,bbox)),
           "sortby":"-properties.datetime","limit":min(limit,24)}
    if start is not None and end is not None:
        query["datetime"]=f"{utc(start)}/{utc(end)}"
    url=catalog+"/search"
    result=[]
    seen=set()
    for _ in range(3):
        data=get_json(session,url,query,"Satellite STAC catalog")
        result.extend(f for f in data.get("features",[]) if f.get("id") not in seen and not seen.add(f.get("id")))
        if len(result)>=limit: break
        links=[link["href"] for link in data.get("links",[]) if link.get("rel")=="next" and link.get("method","GET")=="GET"]
        if not links or urlsplit(links[0]).scheme!="https" or urlsplit(links[0]).netloc!=urlsplit(catalog).netloc: break
        url,query=links[0],None
    return sorted(result,key=lambda f:(f["properties"].get("datetime") or f["properties"].get("end_datetime") or ""),reverse=True)[:limit]

class SignedAssets:
    def __init__(self, session):
        self.session=session
        self.tokens={}
    def url(self,item,key):
        asset=item["assets"][key]["href"]
        p=urlsplit(asset)
        if p.scheme!="https" or not p.hostname or not p.hostname.endswith(".blob.core.windows.net"):
            raise DataError("Unexpected asset host in the Planetary Computer catalog")
        account=p.hostname.split(".")[0]
        container=p.path.split("/")[1]
        k=(account,container)
        if k not in self.tokens:
            token=get_json(self.session,f"{PC}/api/sas/v1/token/{account}/{container}",service="Planetary Computer asset signing")
            self.tokens[k]=token["token"].lstrip("?")
        return asset+("&" if p.query else "?")+self.tokens[k]
    def raster(self,item,key,grid,dtype,nodata,*,src_nodata=0,bands=1):
        signed=self.url(item,key)
        try:
            # Refuse endpoints that don't honor byte ranges: do not fall back to whole-scene downloads.
            with self.session.get(signed, headers={"Range":"bytes=0-1"},stream=True,timeout=(12,20)) as resp:
                if resp.status_code!=206 or not resp.headers.get("Content-Range","").startswith("bytes 0-1/"):
                    raise DataError(f"{key} COG byte ranges unavailable (HTTP {resp.status_code})")
        except requests.RequestException as exc:
            raise DataError(f"{key} COG range probe: {type(exc).__name__}") from None
        crs,(height,width),transform,_,_=grid
        try:
            kwargs=dict(S2_OPTIONS)
            if os.getenv("GDAL_HTTP_UNSAFESSL","").upper()=="YES":
                kwargs["GDAL_HTTP_UNSAFESSL"]="YES"
            elif ca:=(os.getenv("REQUESTS_CA_BUNDLE") or os.getenv("CURL_CA_BUNDLE") or requests.certs.where()):
                kwargs["GDAL_HTTP_CAINFO"]=ca
            with rio.Env(**kwargs), rio.open(signed) as src, WarpedVRT(
                src,crs=crs,transform=transform,width=width,height=height,dtype=dtype,
                src_nodata=src_nodata,nodata=nodata,resampling=Resampling.nearest
            ) as vrt:
                return vrt.read(bands)
        except (rio.errors.RasterioError,OSError,ValueError):
            raise DataError(f"{key}: GDAL could not read the requested COG window") from None

class EarthSearchAssets(SignedAssets):
    def url(self,item,key):
        url=item["assets"][AWS_BANDS.get(key,key)]["href"]
        p=urlsplit(url)
        host=AWS_COG_HOSTS.get(item.get("collection"))
        if not host or p.scheme!="https" or p.netloc!=host or p.query or p.fragment or not p.path.endswith(".tif"):
            raise DataError("Earth Search asset is not an allowed public COG.")
        return url

def processing_baseline(item):
    value=item["properties"].get("s2:processing_baseline")
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,2}\.[0-9]{1,2}",value):
        raise DataError("Sentinel-2 processing baseline is missing or invalid")
    return tuple(map(int,value.split(".")))

def earth_search_calibration(item):
    reads=EarthSearchAssets(None)
    for key in ("B04","B08"):
        reads.url(item,key)  # The COG flag does not describe original JP2 assets.
    baseline=processing_baseline(item)
    vals=[item["assets"][key]["raster:bands"][0] for key in ("red","nir")]
    scales=[float(v["scale"]) for v in vals]
    if not (scales[0]==scales[1] and math.isfinite(scales[0]) and scales[0]>0 and math.isfinite(1/scales[0])):
        raise DataError("Earth Search returned unsupported reflectance scaling.")
    quant=1/scales[0]
    if baseline<(4,0):
        return 0.0,0.0,quant,"pre-04.00 Earth Search COG"
    flag=item["properties"].get("earthsearch:boa_offset_applied")
    if flag is not None and type(flag) is not bool:
        raise DataError("Earth Search offset-applied flag is not a boolean.")
    if flag is True:
        # Live legacy AWS COGs can retain the raw JP2's -0.1 STAC offset
        # even though the converter already shifted the stored samples.
        return 0.0,0.0,quant,"Earth Search COG: BOA offset already applied"
    if item.get("collection")==EARTH_SEARCH_LEGACY_S2:
        # Some legacy AWS items with a false flag and -0.1 already have
        # shifted pixels. Do not guess; use Collection 1 or the raw product.
        raise DataError("Legacy Earth Search COG calibration is ambiguous; use Planetary Computer or Collection 1.")
    offsets=[float(v["offset"]) for v in vals]
    if not all(math.isfinite(o) and o<=0 and math.isfinite(o/scales[0]) for o in offsets):
        raise DataError("Earth Search returned unsupported reflectance offsets.")
    if flag is False and any(o==0 for o in offsets):
        raise DataError("Earth Search reports an unapplied offset but omits a band correction.")
    return offsets[0]/scales[0],offsets[1]/scales[0],quant,"Earth Search COG: per-band STAC scaling"

def calibration(assets,item):
    if processing_baseline(item)<(4,0):
        return (0.0,0.0,10000.0,"pre-04.00 product")
    raw=fetch(assets.session,assets.url(item,"product-metadata"),limit=1_500_000,
              service="Sentinel-2 product calibration")
    root=ET.fromstring(raw)
    offsets={v.get("band_id"):float(v.text) for v in root.iter() if v.tag.rsplit("}",1)[-1]=="BOA_ADD_OFFSET"}
    quant=next((float(v.text) for v in root.iter() if v.tag.rsplit("}",1)[-1]=="BOA_QUANTIFICATION_VALUE"),None)
    if ("3" not in offsets or "7" not in offsets or quant is None or not math.isfinite(quant)
            or quant<=0 or not all(math.isfinite(offsets[k]) for k in ("3","7"))):
        raise DataError("Sentinel-2 product XML lacked B04/B08 reflectance calibration")
    return offsets["3"],offsets["7"],quant,"Sentinel-2 product XML"

def ratio(n,d):
    return round(100*n/d,4) if d else None

def optical_arrays(scl,red,nir,aoi,radd,nadd,quant):
    observed = aoi & np.isin(scl,(4,5,6))
    water = observed & (scl==6)
    land = observed & np.isin(scl,(4,5))
    physical_red=(red+radd)/quant
    physical_nir=(nir+nadd)/quant
    denominator=physical_nir+physical_red
    valid=land & np.isfinite(denominator) & (red>0) & (nir>0) & (denominator>0)
    ndvi=np.full(aoi.shape,np.nan,dtype="float32")
    np.divide(physical_nir-physical_red, denominator, where=valid, out=ndvi)
    ndvi[~np.isfinite(ndvi)|(ndvi < -1)|(ndvi > 1)]=np.nan
    return ndvi, observed, water, land

def optical_numbers(scl,red,nir,aoi,radd,nadd,quant,green):
    ndvi,observed,water,land=optical_arrays(scl,red,nir,aoi,radd,nadd,quant)
    values=ndvi[np.isfinite(ndvi)]
    return dict(total=int(aoi.sum()),observed=int(observed.sum()),water=int(water.sum()),
                valid_ndvi=int(values.size),observed_land=int(land.sum()),
                mean=round(float(values.mean(dtype=np.float64)),6) if values.size else None,
                green=int(np.sum(values>=green)))

def satellite(session,area,ring,args,now,out=None):
    grid=analysis_grid(ring,args.resolution_m)
    _,_,_,aoi,step=grid
    total=int(aoi.sum())
    end=min(now,datetime.combine(args.as_of+timedelta(days=1),datetime.min.time(),tzinfo=UTC)) if args.as_of else now
    start=end-timedelta(days=args.lookback_days)
    use_aws=getattr(args,"satellite_provider","planetary")=="aws"
    provider="Element 84 Earth Search (AWS)" if use_aws else "Microsoft Planetary Computer"
    catalog=EARTH_SEARCH if use_aws else PC+"/api/stac/v1"
    collection=EARTH_SEARCH_S2 if use_aws else S2
    items=(stac_items(session,area["bbox"],start,end,collection=collection,catalog=catalog)
           if use_aws else stac_items(session,area["bbox"],start,end))
    if use_aws and not items:
        collection=EARTH_SEARCH_LEGACY_S2
        items=stac_items(session,area["bbox"],start,end,collection=collection,catalog=catalog)
    receipts=[]
    best=None
    best_water=None
    signed=EarthSearchAssets(session) if use_aws else SignedAssets(session)
    scan_deadline=time.monotonic()+180
    for f in items:
        if time.monotonic()>=scan_deadline: break
        date_iso=f["properties"].get("datetime")
        cloud=f["properties"].get("eo:cloud_cover")
        row={"id":f["id"],"captured_at":date_iso,"tile_cloud_pct":cloud}
        receipts.append(row)
        try:
            if not set(("scl","red","nir") if use_aws else ("SCL","B04","B08")).issubset(f.get("assets",{})):
                raise DataError("required optical bands missing")
            scl=signed.raster(f,"SCL",grid,"uint8",0)
            observed=aoi & np.isin(scl,(4,5,6))
            usable=int(observed.sum())
            row["area_usable_pct"]=ratio(usable,total)
            if usable/total < args.min_coverage:
                row["decision"]="below area coverage threshold"
                continue
            source={"provider":provider,"collection":collection,"scene_id":f["id"],
                    "captured_at":date_iso,"tile_cloud_pct":cloud,"area_observed_pct":ratio(usable,total),
                    "item_url":f"{catalog}/collections/{collection}/items/{f['id']}",
                    "processing_baseline":f["properties"].get("s2:processing_baseline"),
                    "sampling_resolution_m":step,"grid_crs":"EPSG:6933"}
            if best_water is None:
                wf=int((observed & (scl==6)).sum())
                best_water=dict(status="ok",**source,method="Sentinel-2 L2A SCL class 6",
                    present=wf>0,flood_confirmed=None,water_pixels=wf,observed_pixels=usable,total_area_pixels=total,
                    water_pct_of_observed=ratio(wf,usable),water_area_ha=round(wf*step**2/10000,4),
                    unobserved_pct=ratio(total-usable,total),
                    limitation="Optical surface water only. Cannot distinguish permanent water from flooding; clouds and unknown cells are not counted as clear.")
                if out:
                    optical_exports(out,source,scl,aoi,grid)
            radd,nadd,quant,cm=earth_search_calibration(f) if use_aws else calibration(signed,f)
            red=signed.raster(f,"B04",grid,"float32",float("nan"))
            nir=signed.raster(f,"B08",grid,"float32",float("nan"))
            z=optical_numbers(scl,red,nir,aoi,radd,nadd,quant,args.green_threshold)
            if not z["observed_land"] or z["valid_ndvi"]/z["observed_land"]<args.min_coverage:
                row["decision"]="insufficient valid NDVI on observed land"
                continue
            best=dict(status="ok",**source,mean_ndvi=z["mean"],green_pct=ratio(z["green"],z["valid_ndvi"]),
                      green_threshold_ndvi=args.green_threshold,ndvi_valid_land_pixels=z["valid_ndvi"],
                      green_pixels=z["green"],observed_land_pixels=z["observed_land"],total_area_pixels=total,
                      valid_ndvi_pct_of_area=ratio(z["valid_ndvi"],total),
                      calibration={"source":cm,"B04_add_offset_dn":radd,"B08_add_offset_dn":nadd,"quantification":quant},
                      limitation="Greenness is measured over usable land, not a crop-only mask or a plant health diagnosis.")
            if out:
                ndvi,_,_,_=optical_arrays(scl,red,nir,aoi,radd,nadd,quant)
                rgb=None
                try:
                    visual=signed.raster(f,"visual",grid,"float32",float("nan"),bands=[1,2,3])
                    rgb=visual
                except (DataError,KeyError):
                    out.record("natural_color",status="unavailable",reason="Could not read the selected scene's visual COG.")
                raw={"B04":red,"B08":nir}
                missing=[]
                if args.all_sentinel2_bands:
                    for band in ("B01","B02","B03","B05","B06","B07","B8A","B09","B11","B12"):
                        try: raw[band]=signed.raster(f,band,grid,"float32",float("nan"))
                        except (DataError,KeyError): missing.append(band)
                optical_exports(out,source,scl,aoi,grid,ndvi,rgb,raw,args.green_threshold)
                if missing: out.record("sentinel2_bands",status="partial",unavailable_bands=missing)
                out.record("sentinel2_bands",calibration_B04_B08=best["calibration"],
                           note="L2A BOA source bands; B10 is not included. Only B04/B08 calibration is decoded in this report.")
            row["decision"]="selected for NDVI"
            break
        except (DataError,KeyError,ValueError,ET.ParseError) as exc:
            row["decision"]=str(exc) if isinstance(exc,DataError) else f"invalid asset metadata ({type(exc).__name__})"
    evidence=dict(from_utc=utc(start),through_utc=utc(end),minimum_observed_pct=100*args.min_coverage,provider=provider,
                  examined_scenes=receipts,search_limit=36,scan_time_budget_s=180,
                  selection="Newest retrieved acquisition first; low-cloud criterion uses observed AOI pixels, not the tile-wide cloud statistic.")
    return (best or {"status":"insufficient_data","reason":"No inspected scene had enough assessable land and valid NDVI."},
            best_water or {"status":"insufficient_data","reason":"No inspected optical scene met the local coverage threshold; radar not implemented.",
                          "present":None,"flood_confirmed":None}, evidence)

def soil_point(session, area):
    lat,lon=area["center"]
    url="https://rest.isric.org/soilgrids/v2.0/properties/query"
    params=[("lat",lat),("lon",lon),*(("property",k) for k in SOIL),("depth","0-5cm"),("value","mean")]
    payload=get_json(session,url,params,"SoilGrids REST")
    result={}
    for layer in payload.get("properties",{}).get("layers",[]):
        k=layer.get("name")
        if k not in SOIL: continue
        depth=next((d for d in layer["depths"] if d["label"]=="0-5cm"),None)
        value=depth["values"]["mean"] if depth else None
        factor=layer["unit_measure"]["d_factor"]
        if value is not None and factor and value>=0:
            result[k]={"mean":round(float(value)/factor,4),"unit":SOIL[k],"raw_value":value,"conversion_divisor":factor}
    if set(result)!=set(SOIL):
        raise DataError("SoilGrids REST returned incomplete center-point values")
    return dict(status="ok",scope="Center point only; not an area mean",endpoint=url,coordinates=[lat,lon],properties=result)

def soil_area(session, ring, out=None):
    native=project_ring(ring,SOIL_CRS)
    w,s,e,n=bounds(native)
    if not all(map(math.isfinite,(w,s,e,n))) or (e-w)*(n-s)>100_000*10**6:
        raise DataError("SoilGrids subset is too large or spans a projection interruption")
    w,s,e,n=(math.floor(w/250)*250-250,math.floor(s/250)*250-250,
             math.ceil(e/250)*250+250,math.ceil(n/250)*250+250)
    layers={}
    grid=None
    native_crs=None
    refs={}
    for key in SOIL:
        cid=f"{key}_0-5cm_mean"
        url=f"https://maps.isric.org/mapserv/{key}"
        params=[("SERVICE","WCS"),("VERSION","2.0.1"),("REQUEST","GetCoverage"),("COVERAGEID",cid),
                ("FORMAT","GEOTIFF_INT16"),("SUBSET",f"X({w},{e})"),("SUBSET",f"Y({s},{n})"),
                ("SUBSETTINGCRS",WCS_CRS),("OUTPUTCRS",WCS_CRS)]
        payload=fetch(session,url,params,limit=16_000_000,service=f"SoilGrids WCS {key}")
        if payload[:4] not in (b"II*\x00",b"MM\x00*"):
            raise DataError(f"SoilGrids WCS {key} did not return a GeoTIFF subset")
        with MemoryFile(payload) as f, f.open() as src:
            if src.width*src.height>2_000_000:
                raise DataError("SoilGrids requested subset exceeds the cell limit")
            if src.crs is None or not CRS.from_wkt(src.crs.to_wkt()).equals(SOIL_CRS,ignore_axis_order=True):
                # Older GDAL identifies the same ISRIC definition via its PROJ operation.
                if src.crs is None or src.crs.to_dict().get("proj")!="igh":
                    raise DataError("SoilGrids WCS returned an unexpected coordinate system")
            g=(src.shape,src.transform)
            if grid is not None and grid!=g:
                raise DataError("SoilGrids layers did not share the same pixel grid")
            grid=g
            native_crs=src.crs
            m=src.read(1,masked=True)
            vals=m.data.astype("float64")
            layers[key]=(vals,~np.ma.getmaskarray(m)&np.isfinite(vals)&(vals>=0)&(vals<=(10000 if key=="soc" else 1000)))
        refs[key]={"coverage_id":cid,"endpoint":url,"subset_sha256":hashlib.sha256(payload).hexdigest()}
    inside=polygon_mask(native,*grid)
    total=int(inside.sum())
    mapped=inside & np.logical_and.reduce([layers[k][1] for k in SOIL])
    # The WCS can serve its masked cells as an untagged zero simultaneously in all layers.
    likely_fill=np.logical_and.reduce([layers[k][0]==0 for k in SOIL])
    mapped &= ~likely_fill
    count=int(mapped.sum())
    if count==0:
        raise DataError("No SoilGrids cells were mapped inside this area; use a larger area or a nearby soil location")
    means={k:{"mean":round(float(layers[k][0][mapped].mean())/10,4),"unit":u} for k,u in SOIL.items()}
    if out:
        out.record("soilgrids",status="ok",source="ISRIC SoilGrids 2.0 CC BY 4.0",
                   depth_cm=[0,5],coverage_pct=ratio(count,total),references=refs,
                   units=[SOIL[k] for k in SOIL])
        soil_stack=np.stack([np.where(mapped,layers[k][0]/10,np.nan).astype("float32") for k in SOIL])
        out.raster("soilgrids","soilgrids-0-5cm.tif",soil_stack,native_crs,grid[1],
                   [f"{k} ({SOIL[k]})" for k in SOIL],np.nan)
    return dict(status="ok",method="SoilGrids WCS 2.0.1 area subset",depth_cm=[0,5],native_resolution_m=250,
                mapped_pixels=count,total_area_pixels=total,mapped_pct=ratio(count,total),
                excluded_joint_zero_pixels=int((inside & likely_fill).sum()),properties=means,
                wcs_subset_bounds_m=[w,s,e,n],sources=refs,scope="Mean of jointly mapped pixels whose centers fall in the requested area")

def soil_data(session,area,ring,point_check,out=None):
    try:
        record=soil_area(session,ring,out)
    except (DataError,ValueError,KeyError,rio.errors.RasterioError) as exc:
        reason=str(exc) if isinstance(exc,DataError) else f"Invalid SoilGrids response ({type(exc).__name__})"
        record={"status":"insufficient_data","reason":reason}
    if point_check or record["status"]!="ok":
        try: record["center_point_rest"]=soil_point(session,area)
        except (DataError,KeyError,ValueError,TypeError) as exc:
            record["center_point_rest"]={"status":"unavailable","reason":str(exc) if isinstance(exc,DataError) else "Invalid SoilGrids REST response"}
    return record

def weather(session, area, skip, out=None):
    if skip: return {"status":"skipped","reason":"Weather was disabled for this run."}
    key=os.getenv("OPENWEATHER_API_KEY") or os.getenv("OPENWEATHERMAP_API_KEY")
    if not key: return {"status":"skipped","reason":"OPENWEATHER_API_KEY is not set."}
    lat,lon=area["center"]
    params={"lat":lat,"lon":lon,"appid":key,"units":"metric"}
    base="https://api.openweathermap.org/data/2.5/"
    try:
        current=get_json(session,base+"weather",params,"OpenWeather current")
        forecast=get_json(session,base+"forecast",params,"OpenWeather forecast")
        observations=sorted(forecast["list"],key=lambda x:x["dt"])[:40]
        if len(observations)!=40 or any(b["dt"]-a["dt"]!=10800 for a,b in zip(observations,observations[1:])):
            raise DataError("OpenWeather forecast was missing one or more of the 40 three-hour intervals")
        days=[]
        for i in range(5):
            series=observations[8*i:8*i+8]
            days.append(dict(day=i+1, first_sample_utc=utc(datetime.fromtimestamp(series[0]["dt"],UTC)),
                last_sample_utc=utc(datetime.fromtimestamp(series[-1]["dt"],UTC)),samples=8,
                low_c=min(x["main"]["temp_min"] for x in series),
                high_c=max(x["main"]["temp_max"] for x in series),
                rain_mm=round(sum(x.get("rain",{}).get("3h",0) for x in series),3)))
        if out:
            out.record("openweather",status="ok",scope="Area center; current conditions and original forecast observations.")
            out.json("openweather","openweather-current.json",current)
            out.json("openweather","openweather-forecast.json",forecast)
        return dict(status="ok",source="OpenWeather",scope="Current conditions and five batches of eight forecast samples at the area center; not an area mean.",
                    current={"observed_at":utc(datetime.fromtimestamp(current["dt"],UTC)),
                             "temperature_c":current["main"]["temp"],"humidity_pct":current["main"]["humidity"],
                             "description":current["weather"][0]["description"]},forecast_days=days)
    except (DataError,KeyError,ValueError,IndexError,TypeError) as exc:
        return {"status":"unavailable","reason":str(exc) if isinstance(exc,DataError) else "Invalid OpenWeather response"}

def make_summary(area,veg,water,soil,w):
    bits=[f"{area['label']} ({'geocoder box' if area['input']=='place' else area['input']})"]
    if veg["status"]=="ok":
        bits.append(f"On {veg['captured_at'][:10]}, mean NDVI was {veg['mean_ndvi']:.3f}; "
                    f"{veg['green_pct']:.1f}% of usable land met the green threshold ({veg['green_threshold_ndvi']:.2f})")
    else: bits.append("NDVI insufficient")
    if water["status"]=="ok":
        phrase=(f"surface water covered {water['water_pct_of_observed']:.2f}% of the observed area"
                if water["present"] else "no surface water was detected in observed cells")
        bits.append(f"On {water['captured_at'][:10]}, {phrase} ({water['area_observed_pct']:.1f}% assessed); flooding not determined")
    else: bits.append("surface water insufficient; flooding not determined")
    if soil["status"]=="ok":
        p=soil["properties"]
        bits.append(f"Modeled topsoil: clay {p['clay']['mean']:.1f}%, sand {p['sand']['mean']:.1f}%, organic carbon {p['soc']['mean']:.1f} g/kg")
    else: bits.append("area topsoil unavailable")
    bits.append("Weather: "+ (f"{w['current']['temperature_c']:.1f}°C at the area center; five-day forecast included"
                             if w["status"]=="ok" else w["reason"].rstrip(".")))
    return ". ".join(bits)+"."

def parse_arguments():
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--area",help="Public place name")
    g.add_argument("--bbox",nargs=4,type=float,metavar=("WEST","SOUTH","EAST","NORTH"))
    g.add_argument("--center",nargs=2,type=float,metavar=("LAT","LON"))
    parser.add_argument("--radius-km",type=float)
    parser.add_argument("--label",help="Area label for bounding box or radius inputs")
    parser.add_argument("--public-nominatim",action="store_true",help="Opt in for a user-triggered lookup; review Nominatim policy first")
    parser.add_argument("--nominatim-url",default=os.getenv("NOMINATIM_URL"))
    parser.add_argument("--cache",type=Path,default=Path(os.getenv("XDG_CACHE_HOME",Path.home()/".cache"))/"area-data"/"nominatim.sqlite3")
    parser.add_argument("--as-of",type=date.fromisoformat,help="Search through the end of this UTC date (weather remains live)")
    parser.add_argument("--lookback-days",type=int,default=60)
    parser.add_argument("--min-coverage",type=float,default=.80)
    parser.add_argument("--green-threshold",type=float,default=.50)
    parser.add_argument("--resolution-m",type=int,default=20)
    parser.add_argument("--soil-point-check",action="store_true",help="Also query ISRIC REST for the centroid or geocoder point")
    parser.add_argument("--skip-weather",action="store_true")
    parser.add_argument("--satellite-provider",choices=("planetary","aws"),default="planetary",
                        help="Sentinel-2 backend: Planetary Computer default or public AWS Earth Search")
    parser.add_argument("--research-mode",action="store_true",
                        help="Explicit noncommercial run; enables restricted research API adapters.")
    parser.add_argument("--sources-only",action="store_true",
                        help="Run only the named extra layers; omit standard Sentinel-2, soil and forecast queries.")

    parser.add_argument("--out",type=Path,help="Write JSON atomically. With --out, stdout is the plain summary; without it, stdout is JSON.")
    parser.add_argument("--export-dir",type=Path,help="New or empty directory for GeoTIFF, PNG and optional CSV exports")
    parser.add_argument("--all-sentinel2-bands",action="store_true",help="Read all 12 available Sentinel-2 L2A spectral bands instead of just red and NIR")
    parser.add_argument("--extra-layers",nargs="+",choices=("all","radar","landsat","elevation","landcover","fire","climate","modis","viirs","sentinel3","sentinel5p","isro","googlemaps",*sorted(RESEARCH_SOURCES)),
                        help="Fetch selected additional source data into --export-dir")
    a=parser.parse_args()
    if not a.research_mode and RESEARCH_SOURCES.intersection(a.extra_layers or ()):
        parser.error("Earth Engine, Planet and Open-Meteo require --research-mode.")
    if a.research_mode and (not a.export_dir or not a.extra_layers):
        parser.error("--research-mode requires --export-dir and --extra-layers.")
    if a.sources_only and (not a.extra_layers or a.all_sentinel2_bands or a.satellite_provider!="planetary"):
        parser.error("--sources-only requires --extra-layers and cannot use Sentinel-2 options.")
    if (a.all_sentinel2_bands or a.extra_layers) and not a.export_dir:
        parser.error("Extra layers and bands require --export-dir.")
    if a.out and a.export_dir and a.out.resolve().is_relative_to(a.export_dir.resolve()):
        parser.error("--out must be outside --export-dir to avoid overwriting a data file.")
    if not 1<=a.lookback_days<=365 or not .5<=a.min_coverage<=1 or not 0<=a.green_threshold<=1 or not 10<=a.resolution_m<=1000:
        parser.error("Use lookback 1–365 days, coverage 0.5–1, green threshold 0–1 and resolution 10–1000 m.")
    if a.as_of and a.as_of>datetime.now(UTC).date():
        parser.error("--as-of must not be in the future.")
    return a

def run(args):
    now=datetime.now(UTC)
    out=Exports(args.export_dir) if args.export_dir else None
    research=getattr(args,"research_mode",False)
    if out and research:
        (out.directory/"RESEARCH_ONLY.txt").write_text(
            RESEARCH_LABEL+"\nDo not publish or redistribute without checking provider terms.\n",encoding="utf-8")
    with requests.Session() as session:
        session.headers["User-Agent"]=os.getenv("AREA_DATA_USER_AGENT") or "SatelliteAreaReports/1.0 (user-triggered area observations)"
        area,ring=build_area(args,session)
        if getattr(args,"sources_only",False):
            from source_layers import add_layers
            add_layers(session,area,ring,args,now,out)
            failures={"partial","unavailable","insufficient_data","needs_credentials"}
            usable={"ok","partial","catalog_only","reference_only"}
            good=out.layers and all(layer["status"] not in failures and not (name in {"sentinel3","sentinel5p","planet"} and layer["status"]=="catalog_only") for name,layer in out.layers.items()) and any(layer["status"] in usable for layer in out.layers.values())
            result=dict(schema_version="1.0",status="ok" if good else "partial",generated_at=utc(now),
                        area=area,summary="; ".join(f"{k}: {v['status']}" for k,v in out.layers.items())+".")
            return add_manifest(result,out,area,now,research)
        try:
            veg,water,evidence=satellite(session,area,ring,args,now,out)
        except (DataError,KeyError,ValueError,rio.errors.RasterioError) as exc:
            msg=str(exc) if isinstance(exc,DataError) else f"Invalid satellite response ({type(exc).__name__})"
            veg={"status":"insufficient_data","reason":msg}
            water={"status":"insufficient_data","present":None,"flood_confirmed":None,"reason":msg}
            evidence={}
        soil=soil_data(session,area,ring,args.soil_point_check,out)
        w=weather(session,area,args.skip_weather,out)
        if out:
            from source_layers import add_layers
            stable={"ndvi":veg,"surface_water":water,"soilgrids":soil,"openweather":w}
            for layer,record in stable.items():
                if layer not in out.layers:
                    out.record(layer,status=record["status"],reason=record.get("reason","Export not available"))
            add_layers(session,area,ring,args,now,out)
    ok=all(d["status"]=="ok" for d in (veg,water,soil)) and w["status"] in {"ok","skipped"}
    attrib={k:v for k,v in ATTRIBUTION.items() if k!="weather" or w["status"]=="ok"}
    if getattr(args,"satellite_provider","planetary")=="aws":
        attrib["satellite"]="Contains modified Copernicus Sentinel data via Element 84 Earth Search on AWS."
    result=dict(schema_version="1.0",status="ok" if ok else "partial",generated_at=utc(now),area=area,
                vegetation=veg,surface_water=water,soil=soil,weather=w,satellite_evidence=evidence,
                attribution=attrib,summary=make_summary(area,veg,water,soil,w))
    if out:
        if any(layer["status"] in {"unavailable","insufficient_data","partial","needs_credentials"} or
               (name in {"sentinel3","sentinel5p","planet"} and layer["status"]=="catalog_only") for name,layer in out.layers.items()):
            result["status"]="partial"
        return add_manifest(result,out,area,now,research)
    return result

def add_manifest(result,out,area,now,research=False):
    manifest={"version":"1.0","area":area,"generated_at":utc(now),"layers":out.layers}
    if research:
        manifest["usage"]=result["usage"]=RESEARCH_LABEL
    out.json("_manifest","manifest.json",manifest)
    out.layers.pop("_manifest",None)
    result["exports"]={"manifest":"manifest.json","layers":out.layers}
    return result


def main():
    args=parse_arguments()
    try:
        result=run(args)
        encoded=json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+"\n"
        if args.out:
            args.out.parent.mkdir(parents=True,exist_ok=True)
            temp=None
            try:
                with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=args.out.parent,delete=False) as f:
                    temp=Path(f.name)
                    f.write(encoded)
                os.replace(temp,args.out)
            finally:
                if temp and temp.exists(): temp.unlink()
            print(result["summary"])
        else: print(encoded,end="")
        return 0 if result["status"]=="ok" else 3
    except (DataError,OSError,sqlite3.Error,KeyError,ValueError) as exc:
        print(f"area-data: {exc if isinstance(exc,DataError) else type(exc).__name__}",file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
