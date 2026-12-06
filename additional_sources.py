"""Additional area sources, with bounded clips and distinct evidence types."""
import io
import json
import math
import os
from datetime import datetime, timedelta
from urllib.parse import urlencode

import numpy as np
from PIL import Image
import rasterio as rio
from rasterio.io import MemoryFile
from rasterio.transform import array_bounds, from_bounds
import requests

from area_data import (PC, DataError, SignedAssets, analysis_grid, fetch, polygon_mask,
                       ratio, stac_items, utc)
from area_exports import rgba


def modis(session, area, ring, args, out, end):
    coll="modis-13Q1-061"
    prefix="250m_16_days_"
    keys=("NDVI","EVI","VI_Quality","pixel_reliability")
    # Seasonal products are archived composites; a short optical search can miss them.
    items=stac_items(session,area["bbox"],end-timedelta(days=max(90,args.lookback_days)),
                     end,limit=12,collection=coll)
    signer=SignedAssets(session)
    grid=analysis_grid(ring,max(250,args.resolution_m))
    crs,_,tr,aoi,step=grid
    for item in items[:6]:
        if not all(prefix+k in item["assets"] for k in keys): continue
        try:
            raw={k:signer.raster(item,prefix+k,grid,"float32",np.nan,src_nodata=None) for k in keys}
        except DataError:
            continue
        # Reliability 0=good,1=marginal,2=snow/ice,3=cloud,-1=fill. Keep QA separate.
        quality=raw["pixel_reliability"]
        mapped=aoi & np.isin(quality,(0,1,2,3))
        if not mapped.any(): continue
        valid=mapped & (quality<=1)
        arrays=[np.where(valid & (raw[k]>=-2000) & (raw[k]<=10000),raw[k]*.0001,np.nan)
                for k in keys[:2]]
        available=np.isfinite(arrays[0])
        if not available.any(): continue
        cov=ratio(int(available.sum()),int(aoi.sum()))
        date=item["properties"].get("datetime") or item["properties"].get("start_datetime")
        out.record("modis", status="ok" if cov==100 else "partial",
                   source="NASA MODIS MOD13Q1/MYD13Q1 Collection 6.1 via Microsoft Planetary Computer",
                   item_id=item["id"],composite_date_utc=date,composite_days=16,
                   resolution_m=step,coverage_pct=cov,
                   attribution="NASA LP DAAC, MODIS Terra/Aqua Vegetation Indices v061.",
                   note="250 m-class vegetation composite, not current field health. NDVI/EVI only at good or marginal reliability; QA and reliability exported separately.")
        arrays += [np.where(mapped & (raw["VI_Quality"]!=65535),raw["VI_Quality"],np.nan),
                   np.where(mapped,quality,np.nan)]
        out.raster("modis","modis-vegetation.tif",np.stack(arrays).astype("float32"),crs,tr,
                   ["NDVI (unitless)","EVI (unitless)","VI quality (bit flags)","Pixel reliability (rank)"],np.nan)
        curves=np.nan_to_num(np.clip(arrays[0],0,1))[...,None]
        colors=np.array([168,122,77])+curves*np.array([-144,25,11])
        out.png("modis","modis-ndvi.png",rgba(colors,available),"MODIS vegetation composite",
                f"{(date or 'Unknown date')[:10]}  |  16-day composite  |  {step} m output grid",
                [f"{cov:.1f}% with usable NDVI. NASA MODIS Collection 6.1 via Planetary Computer."])
        return
    out.record("modis",status="insufficient_data",reason="No readable MODIS composite with usable vegetation data in the bounded search.")


GIBS="https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
VIIRS_LAYERS={
    "truecolor": ("VIIRS_NOAA20_CorrectedReflectance_TrueColor",375,"True-color browse image"),
    "night": ("VIIRS_Black_Marble",500,"Black Marble annual nighttime composite"),
}


def viirs(session,area,ring,args,out,end):
    w,s,e,n=area["bbox"]
    results={}
    # Subtract one second so historical --as-of ending at midnight is not shifted a day.
    day=(end-timedelta(seconds=1)).date()
    for role,(layer,res,label) in VIIRS_LAYERS.items():
        _,(h,k),_,_,step=analysis_grid(ring,max(res,args.resolution_m))
        # Regional browse rasters only, never inflate a small source footprint.
        factor=min(1,768/max(h,k)); height=max(1,int(h*factor)); width=max(1,int(k*factor))
        tr=from_bounds(w,s,e,n,width,height)
        aoi=polygon_mask(ring,(height,width),tr)
        if not aoi.any():
            results[role]={"status":"insufficient_data","reason":"Area is smaller than the browse grid."}
            continue
        reason="No dated imagery with opaque pixels in the area."
        days=([str(y)+"-01-01" for y in (2016,2012) if y<=day.year] if role=="night" else
              [(day-timedelta(days=delta)).isoformat() for delta in range(min(5,args.lookback_days))])
        for date in days:
            params={"SERVICE":"WMS","REQUEST":"GetMap","VERSION":"1.1.1","LAYERS":layer,
                    "STYLES":"","SRS":"EPSG:4326","BBOX":",".join(map(str,(w,s,e,n))),"WIDTH":width,
                    "HEIGHT":height,"FORMAT":"image/png","TRANSPARENT":"TRUE","TIME":date}
            try:
                payload=fetch(session,GIBS,params,limit=6_000_000,service="NASA GIBS WMS")
                with Image.open(io.BytesIO(payload),formats=["PNG"]) as im:
                    if im.size!=(width,height): raise DataError("NASA GIBS returned unexpected image dimensions.")
                    arr=np.asarray(im.convert("RGBA"))
            except (DataError,OSError) as exc:
                reason=str(exc) if isinstance(exc,DataError) else "NASA GIBS did not return a PNG."
                continue
            mask=aoi & (arr[...,3]>0)
            if not mask.any(): continue
            cov=ratio(int(mask.sum()),int(aoi.sum()))
            out.png("viirs",f"viirs-{role}.png",rgba(arr[...,:3],mask),f"VIIRS {label}",
                    f"{date[:4]+' annual composite' if role=='night' else date+' UTC'}  |  {cov:.1f}% area with imagery",
                    ["NASA Worldview / GIBS. Rendered colors only, not quantitative measurements.",
                     "Coverage means image pixels exist; it does not indicate clear sky."])
            results[role]=dict(status="ok",requested_utc_day=date,layer=layer,browse_coverage_pct=cov,
                               data_type="display PNG",nominal_product_resolution_m=res,
                               time_scope="annual historical composite" if role=="night" else "dated browse image")
            break
        else:
            results[role]=dict(status="insufficient_data",reason=reason)
    count=sum(r["status"]=="ok" for r in results.values())
    out.record("viirs",status=("ok" if count==len(results) else "partial" if count else "insufficient_data"),
               source="NASA Worldview / GIBS",products=results,
               attribution="NASA Worldview, NASA Earth Science Data and Information System (ESDIS).",
               note="PNG browse imagery; no calibrated VIIRS radiance is exported.")


CDSE_TOKEN="https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CDSE_PROCESS="https://sh.dataspace.copernicus.eu/process/v1"
CDSE_STAC="https://stac.dataspace.copernicus.eu/v1"
SENTINELS={
    "sentinel3": dict(catalogs=("sentinel-3-sl-2-lst-ntc","sentinel-3-sl-2-lst-nrt"),
                      fallback="sentinel-3-slstr-lst-l2-netcdf", product="sentinel-3-slstr-l2",
                      bands=["LST","LST_uncertainty","CLOUD","CONFIDENCE","dataMask"],
                      units=["KELVIN","KELVIN","DN","DN","DN"], names=["Land surface temperature (K)","LST uncertainty (K)","Cloud flags","Confidence flags"],
                      res=1000,note="Surface temperature, not air temperature. Provider mask applied; quality flags retained."),
    "sentinel5p": dict(catalogs=("sentinel-5p-l2-no2-offl","sentinel-5p-l2-no2-nrti"),
                       fallback="sentinel-5p-l2-netcdf",product="sentinel-5p-l2",
                       bands=["NO2","dataMask"],units=["MOL_M2","DN"],names=["Tropospheric NO2 column (mol/m2)"],
                       res=7000,note="Regional atmospheric column, not a ground-level concentration or local air quality index."),
}


def bounded_request(session,method,url,label,cap,**kwargs):
    # Never follow authentication redirects or report URLs/body text with secrets.
    try:
        with session.request(method,url,stream=True,timeout=(12,45),allow_redirects=False,**kwargs) as response:
            if response.status_code!=200:
                raise DataError(f"{label}: HTTP {response.status_code}.")
            buffer=bytearray()
            for data in response.iter_content(65_536):
                buffer.extend(data)
                if len(buffer)>cap: raise DataError(f"{label}: payload exceeds size cap.")
            return bytes(buffer)
    except requests.RequestException as exc:
        raise DataError(f"{label}: {type(exc).__name__}.") from None


def parse_object(raw,label):
    try:
        value=json.loads(raw)
        if isinstance(value,dict): return value
    except (UnicodeError,ValueError):
        pass
    raise DataError(f"{label}: response was not a JSON object.")


def catalog_rows(items, source):
    # Do not persist externally supplied assets, signed hrefs or arbitrary properties.
    return [dict(id=str(f["id"])[:512],collection=str(f.get("collection",""))[:150],
                 captured_at=f.get("properties",{}).get("datetime"),
                 start_datetime=f.get("properties",{}).get("start_datetime"),
                 end_datetime=f.get("properties",{}).get("end_datetime"),
                 bbox=f.get("bbox"),source=source) for f in items]


def sentinel_catalog(session,area,start,end,spec):
    for collection in spec["catalogs"]:
        try:
            rows=catalog_rows(stac_items(session,area["bbox"],start,end,limit=10,
                                         catalog=CDSE_STAC,collection=collection),"Copernicus Data Space STAC")
        except DataError:
            continue
        if rows: return rows
    rows=catalog_rows(stac_items(session,area["bbox"],start,end,limit=24,collection=spec["fallback"]),"Microsoft Planetary Computer")
    if spec["product"]=="sentinel-5p-l2":
        rows=[r for r in rows if "NO2" in r["id"].upper()]
    return rows[:10]


def cdse_token(session,state):
    if "token" in state: return state["token"]
    client,secret=os.getenv("CDSE_CLIENT_ID"),os.getenv("CDSE_CLIENT_SECRET")
    if not client or not secret: return None
    raw=bounded_request(session,"POST",CDSE_TOKEN,"CDSE login",262144,
                        data={"grant_type":"client_credentials","client_id":client,"client_secret":secret})
    value=parse_object(raw,"CDSE login").get("access_token")
    if not isinstance(value,str) or not value or any(x.isspace() for x in value):
        raise DataError("CDSE login: access token missing from response.")
    state["token"]=value
    return value


def process_request(grid,spec,start,end):
    crs,(height,width),tr,_,_=grid
    bbox=list(array_bounds(height,width,tr))
    f={"timeRange":{"from":utc(start),"to":utc(end)},"mosaickingOrder":"mostRecent"}
    p={"upsampling":"NEAREST","downsampling":"NEAREST"}
    if spec["product"]=="sentinel-5p-l2": p["minQa"]=75
    b=spec["bands"]
    setup=json.dumps({"input":[{"bands":b,"units":spec["units"]}],
                      "output":{"bands":len(b),"sampleType":"FLOAT32","nodataValue":-9999}})
    evalscript="//VERSION=3\nfunction setup(){return "+setup+";}\nfunction evaluatePixel(s){return ["+",".join("s."+k for k in b)+"];}"
    return {"input":{"bounds":{"bbox":bbox,"properties":{"crs":"http://www.opengis.net/def/crs/EPSG/0/"+crs.split(":")[-1]}},
                     "data":[{"type":spec["product"],"dataFilter":f,"processing":p}]},
            "output":{"width":width,"height":height,
                      "responses":[{"identifier":"default","format":{"type":"image/tiff"}}]},
            "evalscript":evalscript}


def parse_process(raw,grid,spec):
    crs,shape,tr,aoi,_=grid
    if raw[:4] not in (b"II*\x00",b"MM\x00*"): raise DataError("CDSE Process did not return a GeoTIFF.")
    with MemoryFile(raw) as mem,mem.open() as f:
        if f.shape!=shape or f.count!=len(spec["bands"]) or f.crs!=rio.crs.CRS.from_string(crs) or not f.transform.almost_equals(tr,precision=.01):
            raise DataError("CDSE Process returned an unexpected raster grid.")
        arr=f.read(out_dtype="float32")
    valid=(arr[-1]==1)&aoi&np.isfinite(arr[0])&(arr[0]!=-9999)
    if spec["product"]=="sentinel-3-slstr-l2": valid &= arr[0]>0
    if not valid.any(): return None,None
    # Zero and negative NO2 retrievals are legitimate within QA; preserve them.
    return np.where(valid[None,:,:]&np.isfinite(arr[:-1])&(arr[:-1]!=-9999),arr[:-1],np.nan),valid


def sentinel(session,area,ring,args,out,end,name,state):
    spec=SENTINELS[name]
    start=end-timedelta(days=args.lookback_days)
    rows=[]
    try:
        rows=sentinel_catalog(session,area,start,end,spec)
        if rows: out.json(name,f"{name}-catalog.json",rows)
    except DataError:
        pass
    out.record(name,source="Copernicus Data Space",catalog_matches=len(rows),note=spec["note"])
    try:
        token=cdse_token(session,state)
    except DataError as exc:
        out.record(name,status="catalog_only" if rows else "unavailable",reason=str(exc))
        return
    if not token:
        out.record(name,status="catalog_only" if rows else "needs_credentials",
                   reason="Set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET for quantitative area pixels.")
        return
    # Process at instrument-appropriate scales and small bounded windows.
    step=max(spec["res"],args.resolution_m)
    lat,lon=area["center"]
    if not -80<=lat<=84:
        raise DataError("Sentinel Hub area processing here uses UTM and does not cover polar areas.")
    zone=min(60,max(1,int((lon+180)//6)+1))
    epsg=(32600 if lat>=0 else 32700)+zone
    grid=analysis_grid(ring,step,f"EPSG:{epsg}")
    crs,shape,tr,aoi,step=grid
    if math.prod(shape)>250_000:
        raise DataError("CDSE grid exceeds processing cap.")
    day=(end-timedelta(seconds=1)).date()
    candidates=[]
    for row in rows:
        ref=row.get("start_datetime") or row.get("captured_at")
        if ref:
            try: d=datetime.fromisoformat(ref).date()
            except ValueError: continue
            if d<=day and d not in candidates: candidates.append(d)
    for delta in range(min(5,args.lookback_days)):
        d=day-timedelta(days=delta)
        if d not in candidates: candidates.append(d)
    for d in sorted(candidates,reverse=True)[:6]:
        left=datetime.combine(d,datetime.min.time(),tzinfo=end.tzinfo)
        right=min(end,left+timedelta(days=1)-timedelta(seconds=1))
        if left>=right: continue
        try:
            raw=bounded_request(session,"POST",CDSE_PROCESS,"CDSE Process",12_000_000,
                                json=process_request(grid,spec,left,right),
                                headers={"Authorization":"Bearer "+token,"Accept":"image/tiff"})
            arrays,valid=parse_process(raw,grid,spec)
        except DataError as exc:
            out.record(name,status="catalog_only" if rows else "unavailable",reason=str(exc))
            return
        if arrays is None: continue
        cov=ratio(int(valid.sum()),int(aoi.sum()))
        out.record(name,status="ok" if cov==100 else "partial",
                   processing_window={"start":utc(left),"end":utc(right)},output_resolution_m=step,
                   coverage_pct=cov,attribution="Contains modified Copernicus Sentinel data via Copernicus Data Space.",
                   date_note="One UTC day per Process request; latest compatible observations mosaicked by provider. Catalog IDs are candidates, not per-pixel provenance.")
        out.raster(name,f"{name}.tif",arrays,crs,tr,spec["names"],np.nan)
        return
    out.record(name,status="catalog_only" if rows else "insufficient_data",
               reason="No valid raster pixels in the bounded date and quality search.")

ISRO_COLLECTIONS=["ResourceSat-2A_LISS3_L2","ResourceSat-2A_LISS4-MX70_L2",
                  "ResourceSat-2_LISS3_L2","ResourceSat-2_LISS4-MX70_L2"]
ISRO_SEARCH="https://bhoonidhi-api.nrsc.gov.in/data/search"


def isro(session,area,ring,args,out,end):
    token=os.getenv("BHOONIDHI_ACCESS_TOKEN")
    if not token:
        out.record("isro",status="needs_credentials",source="ISRO/NRSC Bhoonidhi",
                   reason="Set BHOONIDHI_ACCESS_TOKEN for the India-focused Resourcesat scene catalog.",
                   support="Catalog only. Full-scene download is not enabled.")
        return
    if len(token)>8192 or any(x.isspace() for x in token):
        raise DataError("Bhoonidhi access token must contain a single bearer value.")
    start=end-timedelta(days=args.lookback_days)
    # The NRSC API documents the online property. It is not a license assertion.
    query={"collections":ISRO_COLLECTIONS,"datetime":f"{utc(start)}/{utc(end)}","limit":12,
           "intersects":{"type":"Polygon","coordinates":[ring]},
           "filter":{"args":[{"property":"Online"},"Y"],"op":"eq"},"filter-lang":"cql2-json"}
    raw=bounded_request(session,"POST",ISRO_SEARCH,"Bhoonidhi Scene Catalog",3_000_000,
                        json=query,headers={"Authorization":"Bearer "+token})
    items=parse_object(raw,"Bhoonidhi Scene Catalog").get("features",[])
    results=catalog_rows([f for f in items[:12] if f.get("collection") in ISRO_COLLECTIONS],"ISRO/NRSC Bhoonidhi")
    if not results:
        out.record("isro",status="insufficient_data",source="ISRO/NRSC Bhoonidhi",
                   reason="No matching online Resourcesat catalog items were returned.")
        return
    out.json("isro","bhoonidhi-resourcesat-catalog.json",results)
    out.record("isro",status="catalog_only",source="ISRO/NRSC Bhoonidhi",catalog_matches=len(results),
               note="Listings only: product-specific NRSC terms apply. Does not download classified, priced or full-scene products.")


def googlemaps(area,out):
    lat,lon=area["center"]
    w,s,e,n=area["bbox"]
    z=max(0,min(18,round(math.log2(360/max(e-w,n-s))-0.5)))
    url="https://www.google.com/maps/@?"+urlencode({"api":1,"map_action":"map",
                    "center":f"{lat:.7f},{lon:.7f}","zoom":z,"basemap":"satellite"})
    out.record("googlemaps",status="reference_only",url=url,source="Google Maps URLs",
               note="Link only; no Google imagery is fetched, copied or included in the report.")
