"""Public bibliography only. Search hits are not evidence of a paper's conclusion."""
from datetime import datetime, timezone
import re
from urllib.parse import quote
import httpx

CROPS={"rice","wheat","maize","potato","mustard","general"}
TOPICS={"irrigation","soil moisture","vegetation monitoring","heat stress","flood impacts"}

async def find(crop, topic):
    if crop not in CROPS or topic not in TOPICS:
        return {"status":"unsupported","reason":"Choose a supported public crop and research topic."}
    q="agriculture " + topic + (" " + crop if crop!="general" else "")
    try:
        async with httpx.AsyncClient(timeout=9,follow_redirects=False) as client:
            async with client.stream("GET","https://api.crossref.org/works",
                params={"query.bibliographic":q,"rows":3,"select":"DOI,title,issued"},
                headers={"User-Agent":"Cloudy-Pilot/0.1 (public bibliography)"}) as res:
                res.raise_for_status()
                buf=bytearray()
                async for chunk in res.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf)>200_000:
                        return {"status":"unavailable","reason":"Metadata response exceeded limit"}
        import json
        items=json.loads(buf)["message"]["items"]
        found=[]
        for i in items[:3]:
            doi=i.get("DOI","")
            if re.fullmatch(r"10\.\d{4,9}/[^\s<>]{1,250}",doi):
                found.append({"title":str((i.get("title") or [""])[0])[:320],
                              "published":i.get("issued",{}).get("date-parts",[]),
                              "url":"https://doi.org/"+quote(doi,safe="/()-.")})
        return {"status":"ok" if found else "not_found","type":"bibliography_only",
                "retrieved_at":datetime.now(timezone.utc).isoformat(),"references":found,
                "limit":"These are metadata matches, not verified findings or farm-specific advice."}
    except (httpx.HTTPError,ValueError,TypeError,KeyError):
        return {"status":"unavailable","reason":"Could not retrieve Crossref metadata"}
