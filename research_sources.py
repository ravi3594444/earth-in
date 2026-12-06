"""Explicit noncommercial-only source integrations; never selected by the default CLI."""
import io
import math
import os
import re
from datetime import timedelta

import numpy as np
from PIL import Image
import rasterio as rio
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds

from area_data import RESEARCH_LABEL, DataError, analysis_grid, get_json, polygon_mask, project_ring, ratio, utc
from additional_sources import bounded_request, parse_object
from area_exports import rgba



def daily_series(payload,interval):
    data=payload.get(interval)
    if not isinstance(data,dict) or not isinstance(data.get("time"),list) or not data["time"]:
        raise DataError(f"Open-Meteo {interval}: time series is missing.")
    timeline=data["time"]
    cols=list(data)
    if len(timeline)>800 or not all(isinstance(data[k],list) and len(data[k])==len(timeline) for k in cols):
        raise DataError(f"Open-Meteo {interval}: time series is incomplete.")
    if not isinstance(payload.get(interval+"_units"),dict):
        raise DataError(f"Open-Meteo {interval}: units metadata is missing.")
    return cols,[dict(zip(cols,row)) for row in zip(*(data[k] for k in cols),strict=True)]


def openmeteo(session,area,ring,args,out,end,now):
    lat,lon=area["center"]
    opts={"latitude":lat,"longitude":lon,"timezone":"GMT",
          "daily":"temperature_2m_min,temperature_2m_max,precipitation_sum,shortwave_radiation_sum"}
    last_available_day=now.date()-timedelta(days=6)
    last_requested_day=(end-timedelta(seconds=1)).date()
    hist_end=min(last_available_day,last_requested_day)
    hist_start=hist_end-timedelta(days=min(30,args.lookback_days)-1)
    requests=[
        ("history","https://archive-api.open-meteo.com/v1/archive",
         dict(opts,start_date=hist_start.isoformat(),end_date=hist_end.isoformat()),("daily",)),
    ]
    if not args.as_of:
        requests.append(("forecast","https://api.open-meteo.com/v1/forecast",
                         dict(opts,forecast_days=5,current="temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
                              hourly="temperature_2m,precipitation,wind_speed_10m"),("daily","hourly")))
    scopes={}
    counts=0
    for mode,url,params,intervals in requests:
        try:
            raw=get_json(session,url,params,f"Open-Meteo {mode}")
            series={part:daily_series(raw,part) for part in intervals}
            if not any(isinstance(v,(int,float)) and not isinstance(v,bool)
                       for _,rows in series.values() for row in rows for k,v in row.items() if k!="time"):
                raise DataError(f"Open-Meteo {mode}: source returned no numeric samples.")
            if mode=="forecast" and not raw.get("current",{}).get("time"):
                raise DataError("Open-Meteo forecast: current model conditions are missing.")
            for part,(cols,rows) in series.items():
                out.csv("openmeteo",f"openmeteo-{mode}-{part}.csv",cols,rows)
            out.json("openmeteo",f"openmeteo-{mode}.json",
                     {"usage":RESEARCH_LABEL,"center":[lat,lon],"source":"Open-Meteo", "response":raw})
            counts+=1
            scopes[mode]=dict(status="ok",rows={k:len(v[1]) for k,v in series.items()})
        except DataError as exc:
            scopes[mode]=dict(status="unavailable",reason=str(exc))
    if args.as_of:
        scopes["forecast"]=dict(status="skipped",reason="Historical --as-of does not fetch a present-day forecast.")
    out.record("openmeteo",status=("ok" if counts==len(requests) else "partial" if counts else "unavailable"),
               usage=RESEARCH_LABEL,source="Open-Meteo",products=scopes,center=[lat,lon],
               note="Modeled values at the area center; the history is reanalysis, not an in-field station record.",
               attribution="Weather data by Open-Meteo (https://open-meteo.com/). Free-hosted API restricted to noncommercial use.")


EE_ASSET="JRC/GSW1_4/GlobalSurfaceWater"


def ee_config(grid):
    crs,(height,width),tr,_,_=grid
    return {"dimensions":{"width":width,"height":height},
            "affineTransform":{"scaleX":tr.a,"shearX":tr.b,"translateX":tr.c,
                               "shearY":tr.d,"scaleY":tr.e,"translateY":tr.f},
            "crsCode":crs}


def earthengine(session,area,ring,args,out,end,now):
    project=os.getenv("EE_PROJECT")
    if not project:
        out.record("earthengine",status="needs_credentials",usage=RESEARCH_LABEL,
                   source="Google Earth Engine",reason="Set EE_PROJECT and configure Earth Engine authentication in the worker.")
        return
    if not re.fullmatch(r"([a-z][a-z0-9-]{4,29}|[0-9]{6,20})",project):
        raise DataError("EE_PROJECT is not a Google Cloud project ID or number.")
    if args.as_of and args.as_of.isoformat()<"2021-12-31":
        out.record("earthengine",status="skipped",usage=RESEARCH_LABEL,source="Google Earth Engine",
                   reason="The fixed JRC v1.4 long-term record includes 2021 and cannot be truncated to the requested earlier date.")
        return
    try:
        import ee
        from google.oauth2.credentials import Credentials
    except ImportError:
        out.record("earthengine",status="unavailable",usage=RESEARCH_LABEL,source="Google Earth Engine",
                   reason="Install requirements-research.txt to enable Earth Engine.")
        return
    # Fixed public dataset; never accept a user-supplied expression, asset or auth destination.
    grid=analysis_grid(ring,max(30,args.resolution_m))
    while math.prod(grid[1])>800_000:
        chosen=max(grid[4]+10,10*math.ceil(grid[4]*math.sqrt(math.prod(grid[1])/795_000)/10))
        grid=analysis_grid(ring,chosen)
    crs,shape,tr,aoi,step=grid
    token=os.getenv("EE_ACCESS_TOKEN")
    try:
        if token:
            ee.Initialize(credentials=Credentials(token=token),project=project)
        else:
            ee.Initialize(project=project)
        fields=["occurrence","seasonality","recurrence","max_extent"]
        expression=ee.Image(EE_ASSET).select(fields).unmask(-9999).toInt16()
        raw=ee.data.computePixels({"expression":expression,"fileFormat":"GEO_TIFF","grid":ee_config(grid)})
    except Exception as exc:
        # Auth and client exceptions may expose settings. Report only type, never their text.
        out.record("earthengine",status="unavailable",usage=RESEARCH_LABEL,source="Google Earth Engine",
                   reason=f"Earth Engine could not return data ({type(exc).__name__}). Check noncommercial registration and project credentials.")
        return
    if not isinstance(raw,bytes) or len(raw)>12_000_000 or raw[:4] not in (b"II*\x00",b"MM\x00*"):
        raise DataError("Earth Engine did not return a bounded GeoTIFF.")
    with MemoryFile(raw) as m,m.open() as f:
        if f.shape!=shape or f.count!=len(fields) or f.crs!=rio.crs.CRS.from_string(crs) or not f.transform.almost_equals(tr,precision=.01):
            raise DataError("Earth Engine returned an unexpected grid.")
        data=f.read()
    valid=aoi & (data[0]!=-9999)
    if not valid.any():
        out.record("earthengine",status="insufficient_data",usage=RESEARCH_LABEL,asset=EE_ASSET,
                   reason="JRC records are masked across this area on the requested grid.")
        return
    data[:,~aoi]=-9999
    cov=ratio(int(valid.sum()),int(aoi.sum()))
    out.record("earthengine",status="ok" if cov==100 else "partial",usage=RESEARCH_LABEL,
               source="Google Earth Engine",asset=EE_ASSET,source_years=[1984,2021],
               coverage_pct=cov,sampling_resolution_m=step,
               note="Historical JRC water record, not current surface water or flooding. No-data stays masked.",
               attribution="European Commission Joint Research Centre, Global Surface Water v1.4 via Google Earth Engine.")
    out.raster("earthengine","earthengine-jrc-water-history.tif",data,crs,tr,
               ["Occurrence (%)","Seasonality (months)","Recurrence (%)","Maximum observed extent (0/1)"],-9999)


PLANET_SEARCH="https://api.planet.com/data/v1/quick-search"
PLANET_TILE="https://tiles1.planet.com/data/v1/PSScene/"
WEB_EXTENT=20037508.342789244


def tile_geometry(bbox):
    ring=[(bbox[0],bbox[1]),(bbox[2],bbox[3])]
    (w,s),(e,n)=project_ring(ring,"EPSG:3857")
    if not all(map(math.isfinite,(w,s,e,n))) or max(map(abs,(w,s,e,n)))>=WEB_EXTENT:
        raise DataError("Planet tiles are not supported at this location.")
    for z in range(15,0,-1):
        span=2*WEB_EXTENT/(2**z)
        x0=math.floor((w+WEB_EXTENT)/span); x1=math.floor((e+WEB_EXTENT)/span)
        y0=math.floor((WEB_EXTENT-n)/span); y1=math.floor((WEB_EXTENT-s)/span)
        if (x1-x0+1)*(y1-y0+1)<=9: return z,span,(w,s,e,n),(x0,y0,x1,y1)
    raise DataError("Planet tile request exceeds the nine-tile cap.")


def planet_browse(session,area,ring,key,item):
    z,span,(w,s,e,n),(x0,y0,x1,y1)=tile_geometry(area["bbox"])
    width=(x1-x0+1)*256; height=(y1-y0+1)*256
    pixels=np.zeros((height,width,4),dtype="uint8")
    for y in range(y0,y1+1):
        for x in range(x0,x1+1):
            url=f"{PLANET_TILE}{item}/{z}/{x}/{y}.png"
            try:
                raw=bounded_request(session,"GET",url,"Planet visual tile",1_000_000,params={"api_key":key})
                with Image.open(io.BytesIO(raw),formats=["PNG"]) as image:
                    if image.size!=(256,256): raise DataError("Planet tile dimensions were unexpected.")
                    pixels[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=np.asarray(image.convert("RGBA"))
            except OSError:
                continue
    minx=x0*span-WEB_EXTENT
    maxy=WEB_EXTENT-y0*span
    cell=span/256
    i0=max(0,math.floor((maxy-n)/cell)); i1=min(height,math.ceil((maxy-s)/cell))
    j0=max(0,math.floor((w-minx)/cell)); j1=min(width,math.ceil((e-minx)/cell))
    crop=pixels[i0:i1,j0:j1]
    affine=from_bounds(minx+j0*cell,maxy-i1*cell,minx+j1*cell,maxy-i0*cell,j1-j0,i1-i0)
    aoi=polygon_mask(project_ring(ring,"EPSG:3857"),crop.shape[:2],affine)
    present=aoi & (crop[...,3]>0)
    if not present.any(): raise DataError("Planet returned no browse pixels for the selected scene in this area.")
    return rgba(crop[...,:3],present),ratio(int(present.sum()),int(aoi.sum())),z


def planet(session,area,ring,args,out,end,now):
    key=os.getenv("PLANET_API_KEY")
    if not key:
        out.record("planet",status="needs_credentials",usage=RESEARCH_LABEL,source="Planet Data API",
                   reason="Set PLANET_API_KEY from an account with research/education entitlement to PlanetScope PSScene.")
        return
    if len(key)>1024 or any(x.isspace() for x in key):
        raise DataError("Planet API key must be a single credential value.")
    query={"item_types":["PSScene"],"filter":{"type":"AndFilter","config":[
        {"type":"GeometryFilter","field_name":"geometry","config":{"type":"Polygon","coordinates":[ring]}},
        {"type":"DateRangeFilter","field_name":"acquired","config":{"gte":utc(end-timedelta(days=args.lookback_days)),"lte":utc(end)}},
        {"type":"PermissionFilter","config":["assets:download"]}]}}
    raw=bounded_request(session,"POST",PLANET_SEARCH,"Planet PSScene search",2_000_000,
                        auth=(key,""),params={"_page_size":10,"_sort":"acquired desc"},json=query)
    items=parse_object(raw,"Planet PSScene search").get("features",[])[:10]
    rows=[]
    for f in items:
        id=f.get("id")
        if not isinstance(id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{4,100}",id): continue
        p=f.get("properties",{})
        rows.append({"id":id,"acquired":p.get("acquired"),"cloud_cover":p.get("cloud_cover"),
                     "item_type":"PSScene"})
    if not rows:
        out.record("planet",status="insufficient_data",usage=RESEARCH_LABEL,source="Planet Data API",
                   reason="No entitled PlanetScope scenes matched this area and date range.")
        return
    out.json("planet","planet-scene-catalog.json",{"usage":RESEARCH_LABEL,"scenes":rows})
    state={"usage":RESEARCH_LABEL,"source":"Planet Data API","catalog_matches":len(rows),
           "attribution":"Planet Labs PBC. Access, retention and sharing are subject to your Planet research/education agreement."}
    try:
        data,cov,zoom=planet_browse(session,area,ring,key,rows[0]["id"])
    except DataError as exc:
        out.record("planet",status="catalog_only",reason=str(exc),**state)
        return
    grabbed=rows[0].get("acquired") or "unknown"
    out.png("planet","planet-preview.png",data,"PlanetScope browse preview",f"Captured: {grabbed[:25]} | {cov:.1f}% display coverage",
            ["Noncommercial research only. Compressed display imagery, not calibrated science data.",
             "Planet Labs PBC. Follow your account's retention and sharing terms."])
    out.record("planet",status="ok" if cov==100 else "partial",coverage_pct=cov,
               browse_zoom=zoom,selected=rows[0],note="Existing scene only. No order, tasking, full scene download or activation.",**state)
