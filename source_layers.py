"""Optional independent area clips and time series. No account creation or secret persistence."""
from datetime import datetime, timedelta
import csv
import io
import re

import numpy as np
import rasterio as rio

from area_data import PC, RESEARCH_SOURCES, RESEARCH_LABEL, DataError, SignedAssets, analysis_grid, fetch, get_json, stac_items, utc
from area_exports import rgba

RASTERS = {
    "radar": ("sentinel-1-rtc", ("vv","vh"), 20, False,
              "Contains modified Copernicus Sentinel data via Microsoft Planetary Computer.",
              "Linear radar backscatter, not a photograph or classified flood extent."),
    "landsat": ("landsat-c2-l2", ("coastal","blue","green","red","nir08","swir16","swir22","lwir11","qa_pixel","qa_radsat","qa_aerosol"), 30, False,
                "USGS Landsat Collection 2 Level-2 via Microsoft Planetary Computer.",
                "Unscaled product values; QA bands are packed integer codes. Thermal band can be absent."),
    "elevation": ("cop-dem-glo-30", ("data",), 30, True,
                  "Copernicus DEM GLO-30 via Microsoft Planetary Computer; DLR/Airbus.",
                  "Digital surface elevation in metres, including vegetation and structures."),
    "landcover": ("esa-worldcover", ("map",), 10, True,
                  "ESA WorldCover 2021 (CC BY 4.0) via Microsoft Planetary Computer.",
                  "2021 categorical land-cover classes, not current imagery."),
}


def raster_layer(session, area, ring, args, out, name, end):
    coll, keys, res, static, credit, note = RASTERS[name]
    grid=analysis_grid(ring,max(res,args.resolution_m))
    crs,shape,tr,aoi,step=grid
    start=None if static else end-timedelta(days=args.lookback_days)
    items=stac_items(session,area["bbox"],start,None if static else end,limit=12,collection=coll)
    signer=SignedAssets(session)
    result={}
    used=[]
    failures=[]
    def read(item,key):
        return signer.raster(item,key,grid,"float32",float("nan"),
                             src_nodata=0 if name=="landcover" else None)
    for item in items[:12 if static else 6]:
        required=keys[0]
        try:
            if required not in item["assets"]: continue
            a=read(item,required)
            usable=aoi & np.isfinite(a)
            if name=="radar": usable &= a>0
            if name=="landsat": usable &= a>0
            if not usable.any(): continue
            feature={"id":item["id"],"datetime":item["properties"].get("datetime"),
                     "tile_cloud_pct":item["properties"].get("eo:cloud_cover"),
                     "item_url":f"{PC}/api/stac/v1/collections/{coll}/items/{item['id']}"}
            if static:
                if required not in result: result[required]=np.full(shape,np.nan,dtype="float32")
                dest=result[required]
                put=usable & ~np.isfinite(dest)
                if not put.any(): continue
                dest[put]=a[put]
                used.append(feature)
                if np.isfinite(dest[aoi]).all(): break
                continue
            # Keep one acquisition, even when coverage is partial. Never combine capture dates.
            candidate={required:np.where(usable,a,np.nan)}
            for key in keys[1:]:
                if key not in item["assets"]: continue
                try:
                    b=read(item,key)
                    candidate[key]=np.where(usable & np.isfinite(b),b,np.nan)
                except DataError as exc: failures.append(str(exc))
            result=candidate
            used=[feature]
            break
        except (DataError,KeyError,ValueError) as exc:
            failures.append(str(exc) if isinstance(exc,DataError) else type(exc).__name__)
    if not used:
        raise DataError(f"No readable {coll} pixels in search window" + (f": {failures[-1]}" if failures else "."))
    coverage=round(100*float(np.isfinite(result[keys[0]][aoi]).mean()),3)
    missing=sorted(set(keys)-result.keys())
    meta=dict(status="ok" if coverage>=100 and not missing else "partial",
              source=coll,via="Microsoft Planetary Computer",items=used,sampling_resolution_m=step,
              coverage_pct=coverage,absent_bands=missing,note=note,attribution=credit)
    if name=="landsat":
        meta["scale_offset"]={"reflective":[0.0000275,-0.2],"lwir11_kelvin":[0.00341802,149.0],
                              "note":"Apply only to valid pixels; decode QA separately. Not necessarily cloud-free."}
        meta["units_by_type"]={"reflective":"stored surface-reflectance DN","lwir11":"stored surface-temperature DN","qa":"packed bit flags"}
    out.record(name,**meta)
    out.raster(name,f"{name}.tif",np.stack(list(result.values())),crs,tr,list(result),np.nan)
    if name=="radar":
        a=result["vv"]
        valid=np.isfinite(a) & (a>0)
        db=10*np.log10(np.where(valid,a,1))
        level=np.clip((db+25)/25,0,1)*255
        gray=np.repeat(level[...,None],3,axis=2)
        out.png(name,"radar-vv.png",rgba(gray,valid),"Sentinel-1 radar (VV)",
                f"{used[0]['datetime'][:10]}  |  {step} m grid  |  {coverage:.1f}% covered",
                ["Grayscale stretch: -25 to 0 dB. Not a flood map.",credit])
    if name=="landsat" and all(k in result for k in ("red","green","blue")):
        data=np.stack([result[k] for k in ("red","green","blue")],axis=-1)
        valid=np.all(np.isfinite(data)&(data>0),axis=-1)
        visible=np.nan_to_num(np.clip((data*0.0000275-0.2)/.25,0,1))**.7*255
        out.png(name,"landsat-rgb.png",rgba(visible,valid),"Landsat natural color",
                f"{used[0]['datetime'][:10]}  |  {step} m grid  |  {coverage:.1f}% covered",
                ["Display stretch applied. Clouds may be present.",credit])


def fires(session,area,out):
    import os
    key=os.getenv("FIRMS_MAP_KEY")
    if not key:
        out.record("fire",status="skipped",reason="FIRMS_MAP_KEY is not set.")
        return
    if not re.fullmatch(r"[A-Za-z0-9]{10,100}",key):
        raise DataError("FIRMS_MAP_KEY format is invalid.")
    bbox=",".join(str(x) for x in area["bbox"])
    feed="VIIRS_NOAA20_NRT"
    base="https://firms.modaps.eosdis.nasa.gov/api/area/csv"
    payload=fetch(session,f"{base}/{key}/{feed}/{bbox}/5",limit=3_000_000,service="NASA FIRMS")
    table=csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    columns=["latitude","longitude","acq_date","acq_time","confidence","frp","daynight","brightness"]
    if not {"latitude","longitude","acq_date","acq_time"}.issubset(table.fieldnames or []):
        raise DataError("NASA FIRMS did not return a detection table.")
    rows=[]
    for row in table:
        lat,lon=float(row["latitude"]),float(row["longitude"])
        if not (area["bbox"][0]<=lon<=area["bbox"][2] and area["bbox"][1]<=lat<=area["bbox"][3]): continue
        if area["input"]=="radius":
            from area_data import Geod
            clat,clon=area["center"]
            if Geod(ellps="WGS84").inv(clon,clat,lon,lat)[2]>1000*area["radius_km"]: continue
        row["brightness"]=row.get("bright_ti4","")
        # Prevent spreadsheet formula interpretation of unexpected text fields.
        rows.append({c:(v if re.fullmatch(r"[-]?[0-9]+(?:\.[0-9]+)?|[0-9]{4}-[0-9]{2}-[0-9]{2}|[A-Za-z]",v) else "")
                     for c in columns if (v:=row.get(c)) is not None})
    out.record("fire",status="ok",source="NASA FIRMS",feed=feed,days=5,detection_rows=len(rows),
               note="Active fire and thermal anomaly detections, not a burn perimeter. Empty table is not proof of no fires.")
    out.csv("fire","firms-detections.csv",columns,rows)


def power(session,area,out,end):
    lat,lon=area["center"]
    params=["T2M","T2M_MIN","T2M_MAX","PRECTOTCORR","ALLSKY_SFC_SW_DWN","WS2M"]
    # End a week back to reduce incomplete coverage in the most recent daily observations.
    recent=end.date()-timedelta(days=7)
    start=recent-timedelta(days=29)
    payload=get_json(session,"https://power.larc.nasa.gov/api/temporal/daily/point",{
        "latitude":lat,"longitude":lon,"start":start.strftime("%Y%m%d"),"end":recent.strftime("%Y%m%d"),
        "community":"AG","parameters":",".join(params),"format":"JSON","time-standard":"UTC"},"NASA POWER")
    series=payload["properties"]["parameter"]
    fill=payload["header"]["fill_value"]
    rows=[]
    full=0
    for i in range(30):
        day=start+timedelta(days=i)
        k=day.strftime("%Y%m%d")
        values={p:series[p].get(k) for p in params}
        values={p:v if v!=fill else None for p,v in values.items()}
        full+=int(all(v is not None for v in values.values()))
        rows.append(dict(date_utc=day.isoformat(),**values))
    if not any(any(row[p] is not None for p in params) for row in rows):
        raise DataError("NASA POWER returned no usable point estimates.")
    out.record("climate",status="ok" if full==30 else "partial",source="NASA POWER",
               note="Modeled daily data at center point; not observations on the farm or a forecast.",
               center=[lat,lon],source_metadata=payload.get("parameters",{}),complete_days=full)
    out.csv("climate","nasa-power-daily.csv",["date_utc",*params],rows)


def add_layers(session,area,ring,args,now,out):
    from additional_sources import modis,viirs,sentinel,isro,googlemaps
    names=set(args.extra_layers or ())
    research=getattr(args,"research_mode",False)
    if not research and names & RESEARCH_SOURCES:
        raise DataError("Research sources require noncommercial research mode.")
    if "all" in names:
        names=set(RASTERS)|{"fire","climate","modis","viirs","sentinel3","sentinel5p","isro","googlemaps"}
        if research: names |= RESEARCH_SOURCES
    if research:
        from research_sources import earthengine,planet,openmeteo
        researchers={"earthengine":earthengine,"planet":planet,"openmeteo":openmeteo}
    state={}

    end=min(now,datetime.combine(args.as_of+timedelta(days=1),datetime.min.time(),tzinfo=now.tzinfo)) if args.as_of else now
    for name in sorted(names):
        try:
            if name in RESEARCH_SOURCES:
                researchers[name](session,area,ring,args,out,end,now)
            elif name=="fire":
                if args.as_of: out.record("fire",status="skipped",reason="FIRMS near-real-time export is disabled with --as-of.")
                else: fires(session,area,out)
            elif name=="climate": power(session,area,out,end)
            elif name=="modis": modis(session,area,ring,args,out,end)
            elif name=="viirs": viirs(session,area,ring,args,out,end)
            elif name in {"sentinel3","sentinel5p"}: sentinel(session,area,ring,args,out,end,name,state)
            elif name=="isro": isro(session,area,ring,args,out,end)
            elif name=="googlemaps": googlemaps(area,out)
            else: raster_layer(session,area,ring,args,out,name,end)
        except (DataError,ValueError,KeyError,TypeError,rio.errors.RasterioError) as exc:
            out.record(name,status="unavailable",reason=str(exc) if isinstance(exc,DataError)
                       else f"Invalid source response ({type(exc).__name__}).")
        finally:
            if name in RESEARCH_SOURCES:
                out.record(name,usage=RESEARCH_LABEL)
