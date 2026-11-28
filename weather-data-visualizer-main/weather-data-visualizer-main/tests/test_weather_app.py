import csv
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from weather_app import create_app
from weather_app.analytics import filter_records, summarize
from weather_app.importer import import_csv_text
from weather_app.models import WeatherRecord
from weather_app.storage import StorageError, WeatherStore
from weather_app.validation import ValidationError, parse_weather_record


def record(**overrides):
    values = {
        "date": "2026-11-24",
        "city": "Portland",
        "temperature_c": "18.5",
        "rainfall_mm": "0",
        "humidity_pct": "60",
        "wind_speed_kmh": "12",
        "condition": "Clear",
    }
    values.update(overrides)
    return parse_weather_record(values)


class ValidationTests(unittest.TestCase):
    def test_accepts_valid_weather_record(self):
        result = record()
        self.assertIsInstance(result, WeatherRecord)
        self.assertEqual(result.date, date(2026, 11, 24))
        self.assertEqual(result.temperature_c, 18.5)

    def test_rejects_bad_date_city_ranges_and_condition(self):
        with self.assertRaises(ValidationError) as caught:
            record(date="24/11/2026", city="!", temperature_c="nan",
                   rainfall_mm="-1", humidity_pct="101", condition="sunny")
        self.assertGreaterEqual(len(caught.exception.errors), 5)

    def test_rejects_non_integer_humidity(self):
        with self.assertRaises(ValidationError):
            record(humidity_pct="45.5")

    def test_rejects_non_object_json_records(self):
        with self.assertRaises(ValidationError):
            parse_weather_record(["unexpected", "list"])


class StorageTests(unittest.TestCase):
    def test_missing_storage_creates_clean_csv_and_json_templates(self):
        with tempfile.TemporaryDirectory() as directory:
            store = WeatherStore(directory)
            self.assertEqual(store.all(), [])
            self.assertTrue((Path(directory) / "weather_data.json").is_file())
            self.assertTrue((Path(directory) / "weather_data.csv").is_file())

    def test_add_persists_both_formats_and_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            store = WeatherStore(directory)
            store.add(record())
            self.assertEqual(len(json.loads((Path(directory) / "weather_data.json").read_text())), 1)
            with (Path(directory) / "weather_data.csv").open(newline="", encoding="utf-8") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 1)
            self.assertEqual(len(WeatherStore(directory).all()), 1)

    def test_corrupt_json_is_backed_up_and_csv_recovers_records(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "weather_data.json").write_text("{invalid", encoding="utf-8")
            (root / "weather_data.csv").write_text(
                "date,city,temperature_c,rainfall_mm,humidity_pct,wind_speed_kmh,condition\n"
                "2026-11-24,Portland,18.5,0,60,12,Clear\n",
                encoding="utf-8",
            )
            store = WeatherStore(root)
            self.assertEqual(len(store.all()), 1)
            self.assertTrue(store.warnings)
            self.assertTrue((root / "weather_data.json.corrupt").exists())

    def test_missing_or_corrupt_csv_is_repaired_from_valid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = WeatherStore(root)
            store.add(record())
            (root / "weather_data.csv").unlink()
            recovered = WeatherStore(root)
            self.assertEqual(len(recovered.all()), 1)
            self.assertTrue((root / "weather_data.csv").is_file())
            (root / "weather_data.csv").write_text("not,a,valid,weather,file\n", encoding="utf-8")
            repaired = WeatherStore(root)
            self.assertEqual(len(repaired.all()), 1)
            self.assertTrue(repaired.warnings)
            self.assertIn("humidity_pct", (root / "weather_data.csv").read_text(encoding="utf-8"))

    def test_corrupt_csv_without_json_is_preserved_and_recovers_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            header = "date,city,temperature_c,rainfall_mm,humidity_pct,wind_speed_kmh,condition\n"
            (root / "weather_data.csv").write_text("corrupt,weather,data\n", encoding="utf-8")
            (root / "sample_weather.csv").write_text(
                header + "2026-11-24,Portland,18.5,0,60,12,Clear\n", encoding="utf-8"
            )
            store = WeatherStore(root)
            self.assertEqual(len(store.all()), 1)
            self.assertTrue((root / "weather_data.csv.corrupt").is_file())
            self.assertTrue(store.warnings)
            self.assertTrue((root / "weather_data.json").is_file())

    def test_failed_csv_write_rolls_back_json_and_keeps_memory_consistent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = WeatherStore(directory)
            original_atomic_write = WeatherStore._atomic_write

            def fail_csv_write(path, writer):
                if path == store.csv_path:
                    raise StorageError("simulated CSV write failure")
                return original_atomic_write(path, writer)

            with patch.object(WeatherStore, "_atomic_write", side_effect=fail_csv_write):
                with self.assertRaises(StorageError):
                    store.add(record())

            self.assertEqual(store.all(), [])
            self.assertEqual(json.loads(store.json_path.read_text(encoding="utf-8")), [])
            self.assertEqual(len(WeatherStore(directory).all()), 0)


class AnalyticsTests(unittest.TestCase):
    def test_summary_covers_averages_conditions_trends_and_thresholds(self):
        records = [
            record(date="2026-11-23", temperature_c="10", rainfall_mm="0",
                   humidity_pct="60", condition="Clear"),
            record(date="2026-11-24", temperature_c="20", rainfall_mm="30",
                   humidity_pct="95", condition="Rain"),
        ]
        result = summarize(records)
        self.assertEqual(result["record_count"], 2)
        self.assertEqual(result["average_temperature_c"], 15)
        self.assertEqual(result["total_rainfall_mm"], 30)
        self.assertEqual(result["temperature_trend"], "Rising")
        self.assertEqual(result["rainy_days"], 1)
        self.assertGreaterEqual(len(result["warnings"]), 2)

    def test_filters_by_keyword_category_and_date(self):
        records = [record(), record(city="Seattle", condition="Rain")]
        filtered = filter_records(records, city="Seattle", condition="Rain", search="Seattle")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].city, "Seattle")
        self.assertEqual(summarize([])["record_count"], 0)
        self.assertEqual(summarize([record()])["temperature_trend"], "Stable")


class ImportTests(unittest.TestCase):
    def test_import_continues_after_invalid_row_and_reports_line_number(self):
        source = (
            "date,city,temperature_c,rainfall_mm,humidity_pct,wind_speed_kmh,condition\n"
            "2026-11-24,Portland,18.5,0,60,12,Clear\n"
            "bad-date,!,999,0,101,12,Sunny\n"
        )
        imported, errors = import_csv_text(source)
        self.assertEqual(len(imported), 1)
        self.assertEqual(errors[0]["row"], 3)
        self.assertGreater(len(errors[0]["errors"]), 0)

    def test_import_reports_malformed_csv_without_discarding_valid_rows(self):
        source = (
            "date,city,temperature_c,rainfall_mm,humidity_pct,wind_speed_kmh,condition\n"
            "2026-11-24,Portland,18.5,0,60,12,Clear\n"
            '"2026-11-25,Seattle,15,0,65,10,Cloudy\n'
        )
        imported, errors = import_csv_text(source)
        self.assertEqual(len(imported), 1)
        self.assertEqual(len(errors), 1)
        self.assertIn("Malformed CSV", errors[0]["errors"][0])


class WebTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.app = create_app(
            {"TESTING": True, "DATA_DIR": self.temporary.name,
             "REPORTS_DIR": str(Path(self.temporary.name) / "reports")}
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temporary.cleanup()

    def test_homepage_and_dashboard_load(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        response = self.client.get("/api/dashboard?period=all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["summary"]["record_count"], 0)

    def test_invalid_date_filters_and_periods_return_clear_client_errors(self):
        for query in ("start_date=not-a-date", "start_date=2026-11-25&end_date=2026-11-24",
                      "period=tomorrow"):
            response = self.client.get(f"/api/dashboard?{query}")
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.get_json())

    def test_api_validates_records_and_persists_accepted_input(self):
        response = self.client.post("/api/records", json=record().to_dict())
        self.assertEqual(response.status_code, 201)
        invalid = self.client.post("/api/records", json={"city": "??"})
        self.assertEqual(invalid.status_code, 422)

    def test_import_chart_and_all_export_formats(self):
        source = (
            "date,city,temperature_c,rainfall_mm,humidity_pct,wind_speed_kmh,condition\n"
            "2026-11-24,Portland,18.5,0,60,12,Clear\n"
        )
        imported = self.client.post(
            "/api/import", data={"file": (io.BytesIO(source.encode()), "sample.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(imported.get_json()["imported"], 1)
        chart = self.client.get("/api/charts/temperature.png?period=all")
        self.assertEqual(chart.status_code, 200)
        self.assertTrue(chart.data.startswith(b"\x89PNG"))
        for export_format in ("csv", "md", "txt"):
            self.assertEqual(
                self.client.get(f"/api/export/{export_format}?period=all").status_code,
                200,
            )
        self.assertEqual(self.client.get("/health").get_json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
