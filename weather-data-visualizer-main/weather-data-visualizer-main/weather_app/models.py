from dataclasses import asdict, dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class WeatherRecord:
    date: date
    city: str
    temperature_c: float
    rainfall_mm: float
    humidity_pct: int
    wind_speed_kmh: float
    condition: str

    def to_dict(self):
        result = asdict(self)
        result["date"] = self.date.isoformat()
        return result
