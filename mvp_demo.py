"""Generate a clearly synthetic full-report smoke test with saved Sentinel evidence."""
from datetime import datetime, timedelta, timezone
import argparse
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from farmer_log import append, register
from earth_monitor import main as monitor_main

BBOX = (87.3131227, 25.6173312, 87.6331227, 25.9373312)

def write_demo(out):
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    now = datetime.now(timezone.utc)
    started = (now-timedelta(hours=1)).isoformat()
    day = now.date().isoformat()
    lon, lat = (BBOX[0]+BBOX[2])/2, (BBOX[1]+BBOX[3])/2
    ids = {}
    def put(name, value, suffix=".json"):
        p = out/(name+suffix)
        p.write_text(value if isinstance(value,str) else json.dumps(value),encoding="utf8")
        ids[name] = p.name
    ids["core_json"] = str(Path(__file__).with_name("purnea-bihar.json").resolve())
    put("opencellid_csv",f"radio,mcc,net,area,cell,lon,lat\nLTE,999,1,1,10,{lon},{lat}\nNR,999,2,1,11,{lon},{lat}\n",".csv")
    put("mcc_mnc_csv","mcc,mnc,operator\n999,1,Synthetic LTE provider\n999,2,Synthetic NR provider\n",".csv")
    put("mlab_csv",f"lat,lon,date,download_mbps\n{lat},{lon},{day},20\n",".csv")
    put("openaq_snapshot",{"observations":[{"latitude":lat,"longitude":lon,"location_id":91,
         "sensor_id":92,"license_id":93,"observed_at":started,"value":12,"unit":"ug/m3","parameter":"pm25",
         "attribution":"Synthetic fixture, not an observation","commercial_use_allowed":True,"redistribution_allowed":True}]})
    put("openweather_current",{"dt":int((now-timedelta(hours=1)).timestamp()),
         "main":{"temp":23,"humidity":61},"weather":[{"id":800,"description":"synthetic interval"}],
         "clouds":{"all":0},"wind":{"speed":1,"deg":90},"coord":{"lon":lon,"lat":lat}})
    weather_starts=(int(now.timestamp())//10800+1)*10800
    put("openweather_forecast",{"city":{"coord":{"lat":lat,"lon":lon},"timezone":19800},"list":[
        {"dt":weather_starts+k*10800,"main":{"temp":26,"humidity":61},"weather":[{"id":500,"description":"synthetic interval"}],
         "clouds":{"all":65},"wind":{"speed":1,"deg":90},"rain":{"3h":1},"pop":.6}
        for k in range(40)]})
    with rasterio.open(out/"worldcover.tif","w",driver="GTiff",width=32,height=32,count=1,dtype="uint8",
                       crs="EPSG:4326",transform=from_bounds(*BBOX,32,32),nodata=0) as dst:
        arr=np.full((32,32),10,dtype="uint8")
        arr[:,16:]=50
        dst.write(arr,1)
    ids["worldcover_geotiff"]="worldcover.tif"
    farmer = out/"demo.sqlite3"
    register(farmer,"synthetic-field",lon,lat)
    append(farmer,{"field_id":"synthetic-field","event_id":"sighting","occurred_at":started,
                   "kind":"pest","details":{"observed_label":"synthetic sighting"}})
    ids["farmer_db"]=farmer.name
    p = out/"config.json"
    p.write_text(json.dumps({"inputs":ids,"options":{"field_id":"synthetic-field"}},indent=2),encoding="utf8")
    return p

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out-dir",required=True,type=Path)
    folder=p.parse_args().out_dir
    cfg=write_demo(folder)
    monitor_main(["--bbox",*map(str,BBOX),"--offline","--label","Purnea demonstration (example fixtures, not a field report)",
                  "--config",str(cfg),"--out",str(folder/"demo-report.json")])

if __name__ == "__main__":
    main()
