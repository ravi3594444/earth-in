import copy
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np
import rasterio
from rasterio.transform import from_origin

import mvp_weather_soil as m


class TestWeatherSoil(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ctx = dict(bounds=(10.0, 10.0, 10.1, 10.1), center=(10.05, 10.05), offline=True,
                        as_of="2026-12-06", inputs={}, options={"weather_history_days": 1})
        self.epoch = int(datetime(2026, 12, 6, tzinfo=UTC).timestamp())

    def json_file(self, key, value):
        path = self.root/(key+".json")
        path.write_text(json.dumps(value))
        self.ctx["inputs"][key] = str(path)

    def csv_file(self, key, value):
        path = self.root/(key+".csv")
        path.write_text(value)
        self.ctx["inputs"][key] = str(path)

    def sample(self, i, condition=800):
        return {"dt": self.epoch + i*10800, "main": {"temp": 35 + (i % 4), "temp_min": 2, "temp_max": 99,
                    "humidity": 40+(i % 5)}, "clouds": {"all": 0 if condition == 800 else 100},
                "wind": {"speed": 5, "gust": 7, "deg": 45}, "weather": [{"id": condition}], "pop": 0.1}

    def tiff(self, key, matrix):
        path = self.root/(key+".tif")
        with rasterio.open(path, "w", driver="GTiff", width=len(matrix[0]), height=len(matrix), count=1,
                           dtype="int16", crs="EPSG:4326", transform=from_origin(10, 10.1, .05, .05),
                           nodata=-32768) as ds:
            ds.write(np.array(matrix, dtype="int16"), 1)
        self.ctx["inputs"]["soilgrids_"+key] = str(path)

    def test_offline_source_failures_are_isolated(self):
        with patch.object(m, "fetch", side_effect=AssertionError("network disabled")) as mock:
            r = m.collect(self.ctx)
            mock.assert_not_called()
        self.assertEqual(r["status"], "skipped")

    def test_openweather_intervals_and_heat_signal(self):
        current = self.sample(0, 211)
        current["rain"] = {"1h": 2}
        self.json_file("openweather_current", current)
        series = [self.sample(i) for i in range(40)]
        series[2] = self.sample(2, 201)
        series[2]["rain"] = {"3h": 2.5}
        self.json_file("openweather_forecast", {"city": {"timezone": 0}, "list": series})
        w = m.collect(self.ctx)["weather"]
        self.assertEqual(w["current"]["rain_mm"], 2)
        self.assertEqual(w["forecast"]["status"], "ok")
        self.assertEqual(len(w["forecast"]["days"]), 5)
        d = w["forecast"]["days"][0]
        self.assertEqual(d["temperature_max_c"], 38)
        self.assertEqual(d["temperature_min_c"], 35)
        self.assertEqual(d["humidity_max_pct"], 44)
        self.assertEqual(d["rain_mm"], 2.5)
        self.assertIs(d["thunderstorm_signal"], True)
        self.assertEqual(d["overcast_samples"], 1)
        self.assertEqual(len(w["forecast"]["heat_screen"]["episodes"]), 1)

    def test_partial_local_date_does_not_make_heatwave_and_unknown_rain(self):
        values = [self.sample(i) for i in range(16) if i != 7]
        values[-1] = self.sample(15, 502)
        self.json_file("openweather_forecast", {"city": {"timezone": 19800}, "list": values})
        r = m.collect(self.ctx)["weather"]["forecast"]
        self.assertEqual(r["status"], "partial")
        self.assertEqual(r["heat_screen"]["episodes"], [])
        self.assertIsNone(r["intervals"][-1]["rain_mm"])
        self.assertFalse(r["days"][0]["complete_day"])

    def test_duplicate_forecast_does_not_remove_current(self):
        v = self.sample(0)
        self.json_file("openweather_current", v)
        self.json_file("openweather_forecast", {"list": [v, copy.copy(v)]})
        r = m.collect(self.ctx)["weather"]
        self.assertEqual(r["current"]["status"], "ok")
        self.assertEqual(r["forecast"]["status"], "skipped")
        self.assertIn("Duplicate", r["forecast"]["reason"])

    def test_nasa_history_and_partial_fill(self):
        fields = {p: {"20261129": 5} for p in m.POWER_FIELDS}
        fields["RH2M"]["20261129"] = -999
        self.json_file("nasa_power", {"header": {"fill_value": -999},
            "geometry": {"coordinates": [10.05, 10.05, 0]}, "properties": {"parameter": fields}})
        result = m.collect(self.ctx)["weather"]["historical"]["nasa_power"]
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["days"][0]["precipitation_mm"], 5)
        self.assertIsNone(result["days"][0]["humidity_mean_pct"])

    def test_era5_and_imerg_inputs(self):
        self.csv_file("era5_csv", "date_utc,latitude,longitude,t2m_max_k,t2m_min_k,precipitation_m,wind_max_m_s\n"
            + "\n".join(f"2026-11-{i},10,10,310,290,.01,20" for i in range(21,24))+"\n")
        self.csv_file("imerg_csv", "date_utc,latitude,longitude,precipitation_mm\n2026-11-23,10,10,7\n")
        history = m.collect(self.ctx)["weather"]["historical"]
        era = history["era5"]
        self.assertEqual(era["status"], "ok")
        self.assertIs(era["days"][0]["strong_wind_screen"], True)
        self.assertAlmostEqual(era["days"][0]["temperature_max_c"], 36.85)
        self.assertEqual(era["days"][0]["precipitation_mm"], 10)
        self.assertEqual(era["heat_screen"]["episodes"][0]["days"], 3)
        self.assertEqual(history["imerg"]["days"][0]["precipitation_mm"], 7)

    def test_rejects_archive_wrong_location(self):
        self.csv_file("imerg_csv", "date_utc,latitude,longitude,precipitation_mm\n2026-11-23,9.9,10,7\n")
        layer = m.collect(self.ctx)["weather"]["historical"]["imerg"]
        self.assertIn("tolerance", layer["reason"])

    def test_soil_divisors_mask_and_coverage(self):
        raw = dict(clay=(250,25), sand=(500,50), soc=(100,10), phh2o=(68,6.8),
                   nitrogen=(200,2), cec=(123,12.3), bdod=(135,1.35))
        for key, (n, _) in raw.items():
            self.tiff(key, [[n,n], [0,-32768]])
        result = m.collect(self.ctx)["soil"]
        for key, (_, expected) in raw.items():
            layer = result["properties"][key]
            self.assertEqual(layer["mean"], expected, key)
            self.assertEqual(layer["valid_pixels"], 2, key)
            self.assertEqual(layer["mapped_pct"], 50, key)
        self.assertEqual(result["status"], "partial")


if __name__ == "__main__":
    unittest.main()
