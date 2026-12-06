import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from shapely.geometry import box, mapping
from cocoa_recent import proof

NOW = "2026-12-06"

def point(identifier, x, y, when="2026-12-05", confidence="high"):
    return {"type":"Feature","geometry":{"type":"Point","coordinates":[x,y]},
            "properties":{"alert_id":identifier,"detected_on":when,"confidence":confidence}}

def envelope(features, coverage=None, start="2026-09-01", through=NOW):
    return {"schema_version":1,"source":{"kind":"analytical_export","name":"Synthetic fixture",
             "version":"fixture-v1","license":"Test only","url":"https://example.org/test-data"},
             "from":start,"through":through,"coverage":coverage,
             "alerts":{"type":"FeatureCollection","features":features}}

class AlertTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)/"alerts.json"
        self.area={"hit":mapping(box(0,0,.001,.001)),"near":mapping(box(.005,0,.006,.001)),
                   "empty":mapping(box(.010,0,.011,.001)),"unknown":mapping(box(.015,0,.016,.001))}
        self.payload=envelope([point("hit",.0005,.0005),point("near",.0063,.0005),
                               point("low",.0105,.0005,confidence="low")],
                              mapping(box(-.001,-.001,.012,.002)))

    def load(self):
        self.p.write_text(json.dumps(self.payload))
        return proof(self.p,self.area,as_of=NOW)

    def test_on_near_missing_and_low_confidence(self):
        r=self.load()
        rows=r["plots"]
        self.assertEqual(rows["hit"]["status"],"on_plot_alert_review")
        self.assertEqual(rows["hit"]["on_plot_confidence"],{"high":1})
        self.assertEqual(rows["near"]["status"],"nearby_alert_only_in_reported_coverage")
        self.assertAlmostEqual(rows["near"]["nearest_off_plot_m"],33.4,places=1)
        self.assertEqual(rows["empty"]["status"],"no_alert_in_reported_coverage")
        self.assertEqual(rows["unknown"]["status"],"insufficient_recent_evidence")
        self.assertEqual(r["source_sha256"],hashlib.sha256(self.p.read_bytes()).hexdigest())

    def test_partial_dates_do_not_clear_plot(self):
        self.payload["from"]="2026-12-01"
        r=self.load()["plots"]
        self.assertEqual(r["hit"]["status"],"on_plot_alert_review")
        self.assertEqual(r["near"]["status"],"nearby_alert_on_plot_unassessed")
        self.assertEqual(r["empty"]["status"],"insufficient_recent_evidence")

    def test_rejects_ambiguous_and_unsafe_sources(self):
        old=self.payload["source"]["url"]
        self.payload["source"]["url"]=old+"?secret=example"
        with self.assertRaises(ValueError): self.load()
        self.payload["source"]["url"]=old
        self.payload["source"]["kind"]="rendered_map"
        with self.assertRaises(ValueError): self.load()
        self.payload["source"]["kind"]="analytical_export"
        self.payload["alerts"]["features"].append(self.payload["alerts"]["features"][0])
        with self.assertRaises(ValueError): self.load()

    def test_bare_export_without_coverage_cannot_assert_no_alert(self):
        self.payload["coverage"]=None
        self.assertEqual(self.load()["plots"]["empty"]["status"],"insufficient_recent_evidence")
