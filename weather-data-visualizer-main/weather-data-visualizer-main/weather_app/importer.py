import csv
import io

from weather_app.storage import FIELDS
from weather_app.validation import ValidationError, parse_weather_record


def import_csv_text(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    if not reader.fieldnames:
        return [], [{"row": 1, "errors": ["CSV file is empty or has no header"]}]
    missing = [field for field in FIELDS if field not in reader.fieldnames]
    if missing:
        return [], [{"row": 1, "errors": [f"Missing required columns: {', '.join(missing)}"]}]

    records = []
    errors = []
    try:
        for row_number, row in enumerate(reader, start=2):
            try:
                records.append(parse_weather_record(row))
            except ValidationError as exc:
                errors.append({"row": row_number, "errors": exc.errors})
    except csv.Error as exc:
        errors.append(
            {"row": max(reader.line_num, 2), "errors": [f"Malformed CSV: {exc}"]}
        )
    return records, errors
