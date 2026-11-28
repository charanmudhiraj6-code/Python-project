import csv
import json
import os
import tempfile
from pathlib import Path

from weather_app.validation import ValidationError, parse_weather_record

FIELDS = (
    "date",
    "city",
    "temperature_c",
    "rainfall_mm",
    "humidity_pct",
    "wind_speed_kmh",
    "condition",
)


class StorageError(RuntimeError):
    pass


class WeatherStore:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir).resolve()
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Cannot create data directory {self.data_dir}: {exc}") from exc
        self.json_path = self.data_dir / "weather_data.json"
        self.csv_path = self.data_dir / "weather_data.csv"
        self.sample_path = self.data_dir / "sample_weather.csv"
        self.warnings = []
        self._records = self._load()

    def _read_json(self):
        try:
            with self.json_path.open(encoding="utf-8") as file:
                payload = json.load(file)
            if not isinstance(payload, list):
                raise ValueError("the JSON root must be a list of records")
            return [parse_weather_record(row) for row in payload]
        except FileNotFoundError:
            return None
        except (json.JSONDecodeError, ValueError, ValidationError) as exc:
            backup = self.json_path.with_suffix(".json.corrupt")
            suffix = 1
            while backup.exists():
                backup = self.json_path.with_suffix(f".json.corrupt.{suffix}")
                suffix += 1
            try:
                self.json_path.replace(backup)
            except OSError as move_error:
                raise StorageError(
                    f"Cannot preserve invalid JSON file {self.json_path}: {move_error}"
                ) from move_error
            self.warnings.append(
                f"Invalid JSON was preserved as {backup.name}; recovering records from CSV "
                f"({exc})."
            )
            return None
        except OSError as exc:
            raise StorageError(f"Cannot read {self.json_path}: {exc}") from exc

    def _read_csv(self, path=None):
        path = path or self.csv_path
        try:
            with path.open(newline="", encoding="utf-8-sig") as file:
                reader = csv.DictReader(file)
                if not reader.fieldnames or not set(FIELDS).issubset(reader.fieldnames):
                    raise StorageError(
                        f"{path.name} is missing required columns: {', '.join(FIELDS)}"
                    )
                records = []
                for line_number, row in enumerate(reader, start=2):
                    try:
                        records.append(parse_weather_record(row))
                    except ValidationError as exc:
                        raise StorageError(
                            f"Invalid CSV row {line_number} in {path.name}: {exc}"
                        ) from exc
                return records
        except FileNotFoundError:
            return None
        except csv.Error as exc:
            raise StorageError(f"Malformed CSV file {path}: {exc}") from exc
        except OSError as exc:
            raise StorageError(f"Cannot read {path}: {exc}") from exc

    def _load(self):
        records = self._read_json()
        if records is not None:
            if self.csv_path.exists():
                try:
                    csv_records = self._read_csv()
                except StorageError as exc:
                    self.warnings.append(
                        f"Invalid CSV was repaired from valid JSON ({exc})."
                    )
                    self._write(records)
                else:
                    if csv_records != records:
                        self.warnings.append(
                            "CSV and JSON records differed; CSV was synchronized from JSON."
                        )
                        self._write(records)
            else:
                self.warnings.append("Missing CSV storage was recreated from valid JSON.")
                self._write(records)
            return records
        try:
            records = self._read_csv()
        except StorageError as exc:
            backup = self.csv_path.with_suffix(".csv.corrupt")
            suffix = 1
            while backup.exists():
                backup = self.csv_path.with_suffix(f".csv.corrupt.{suffix}")
                suffix += 1
            try:
                self.csv_path.replace(backup)
            except OSError as move_error:
                raise StorageError(
                    f"Cannot preserve invalid CSV file {self.csv_path}: {move_error}"
                ) from move_error
            self.warnings.append(
                f"Invalid CSV was preserved as {backup.name}; recovering from the bundled "
                f"sample when available ({exc})."
            )
            records = None
        if records is None:
            records = self._read_csv(self.sample_path)
        if records is not None:
            self._write(records)
            return records
        self._write([])
        return []

    @staticmethod
    def _atomic_write(path, writer):
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary_path = Path(file.name)
                writer(file)
                file.flush()
                os.fsync(file.fileno())
            temporary_path.replace(path)
        except OSError as exc:
            if temporary_path and temporary_path.exists():
                try:
                    temporary_path.unlink()
                except OSError as cleanup_error:
                    raise StorageError(
                        f"Cannot write {path}: {exc}; cannot remove temporary file "
                        f"{temporary_path}: {cleanup_error}"
                    ) from exc
            raise StorageError(f"Cannot write {path}: {exc}") from exc

    @staticmethod
    def _write_json(path, records):
        def writer(file):
            json.dump([record.to_dict() for record in records], file, indent=2, ensure_ascii=False)
            file.write("\n")

        WeatherStore._atomic_write(path, writer)

    @staticmethod
    def _write_csv(path, records):
        def writer(file):
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(record.to_dict() for record in records)

        WeatherStore._atomic_write(path, writer)

    def _write(self, records, previous_records=None):
        self._write_json(self.json_path, records)
        try:
            self._write_csv(self.csv_path, records)
        except StorageError as exc:
            if previous_records is not None:
                try:
                    self._write_json(self.json_path, previous_records)
                except StorageError as rollback_error:
                    raise StorageError(
                        f"{exc}; JSON rollback also failed: {rollback_error}"
                    ) from rollback_error
            raise

    def all(self):
        return list(self._records)

    def add(self, record):
        updated = [*self._records, record]
        self._write(updated, previous_records=self._records)
        self._records = updated

    def replace(self, records):
        self._write(records, previous_records=self._records)
        self._records = list(records)
