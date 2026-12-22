from cloudy.agent import reduce_report
from cloudy.web import sources

def test_soil_coverage_survives_conversion_and_citation_is_not_false_full_area():
    raw={"soil":{"status":"ok","depth_cm":[0,5],"native_resolution_m":250,"mapped_pixels":21,"total_area_pixels":63,"mapped_pct":33.3333,"properties":{"clay":{"mean":25.7381,"unit":"percent"}}}}
    result=reduce_report(raw,"live")
    soil=result["modeled_topsoil"]
    assert soil["mapped_pct"]==33.3333
    assert soil["mapped_pixels"]==21
    assert soil["total_area_pixels"]==63
    assert soil["native_resolution_m"]==250
    assert soil["depth_cm"]==[0,5]
    evidence=sources([{"tool":"get_area_evidence","evidence":result}])
    row=next(r for r in evidence if r["name"]=="SoilGrids modeled topsoil")
    assert "33.3%" in row["note"]
    assert "250 m" in row["note"]

def test_inconsistent_soil_coverage_is_not_reported():
    raw={"soil":{"status":"ok","mapped_pixels":21,"total_area_pixels":63,"mapped_pct":100,"properties":{"clay":{"mean":25.7,"unit":"percent"}}}}
    result=reduce_report(raw,"live")
    assert "mapped_pct" not in result["modeled_topsoil"]
    rows=sources([{"tool":"get_area_evidence","evidence":result}])
    assert "Coverage unknown" in rows[0]["note"]
