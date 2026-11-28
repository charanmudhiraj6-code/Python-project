from collections.abc import Mapping
import math
import re
from datetime import date

from weather_app.models import WeatherRecord

CONDITIONS = ("Clear", "Cloudy", "Rain", "Storm", "Snow", "Fog", "Windy")
CITY_PATTERN = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,48}$")


class ValidationError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors))


def parse_weather_record(values):
    if not isinstance(values, Mapping):
        raise ValidationError(["record must be an object with named weather fields"])
    errors = []
    raw_date = str(values.get("date", "")).strip()
    try:
        record_date = date.fromisoformat(raw_date)
    except ValueError:
        record_date = None
        errors.append("date must use YYYY-MM-DD format")

    city = str(values.get("city", "")).strip()
    if not CITY_PATTERN.fullmatch(city):
        errors.append("city must be 2–49 letters, spaces, apostrophes, periods, or hyphens")

    def number(field, label, minimum, maximum, integer=False):
        raw = str(values.get(field, "")).strip()
        try:
            parsed = int(raw) if integer else float(raw)
            if not math.isfinite(parsed):
                raise ValueError
            if not minimum <= parsed <= maximum:
                errors.append(f"{label} must be between {minimum} and {maximum}")
                return None
            return parsed
        except (ValueError, TypeError):
            errors.append(f"{label} must be a valid number")
            return None

    temperature = number("temperature_c", "temperature_c", -80, 60)
    rainfall = number("rainfall_mm", "rainfall_mm", 0, 500)
    humidity = number("humidity_pct", "humidity_pct", 0, 100, integer=True)
    wind = number("wind_speed_kmh", "wind_speed_kmh", 0, 300)
    condition = str(values.get("condition", "")).strip().title()
    if condition not in CONDITIONS:
        errors.append(f"condition must be one of: {', '.join(CONDITIONS)}")

    if errors:
        raise ValidationError(errors)
    return WeatherRecord(
        date=record_date,
        city=city,
        temperature_c=temperature,
        rainfall_mm=rainfall,
        humidity_pct=humidity,
        wind_speed_kmh=wind,
        condition=condition,
    )
