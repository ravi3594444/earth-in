import json
import unittest
from earth_preflight import readiness

class PreflightTests(unittest.TestCase):
    def test_secret_presence_is_not_verification(self):
        p=readiness({}, {}, {"OPENWEATHER_API_KEY":"a-private-weather-test-value",
                            "OPENCELLID_API_KEY":"a-private-cell-test-value","CDSE_CLIENT_ID":"id"})["providers"]
        self.assertEqual(p["openweather_forecast"]["status"], "credential_present_not_tested")
        self.assertEqual(p["opencellid"]["status"], "needs_authorized_opt_in")
        self.assertEqual(p["sentinel5p"]["status"], "needs_credential_or_export")
        self.assertNotIn("a-private",json.dumps(p))

    def test_export_path_not_returned(self):
        p=readiness({"opencellid_csv":"/private/path/to/file"}, {}, {})["providers"]
        self.assertEqual(p["opencellid"]["status"], "export_present_not_checked")
        self.assertNotIn("/private/", json.dumps(p))
