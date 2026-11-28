from collections import Counter


def summarize(records):
    if not records:
        return {
            "record_count": 0,
            "average_temperature_c": None,
            "min_temperature_c": None,
            "max_temperature_c": None,
            "total_rainfall_mm": 0,
            "average_rainfall_mm": None,
            "average_humidity_pct": None,
            "wettest_day": None,
            "condition_counts": {},
            "temperature_trend": "Not enough data",
            "rainy_days": 0,
            "warnings": [],
        }

    ordered = sorted(records, key=lambda record: record.date)
    temperatures = [record.temperature_c for record in records]
    rainfalls = [record.rainfall_mm for record in records]
    condition_counts = dict(Counter(record.condition for record in records))
    if len(ordered) < 2:
        trend = "Stable"
    else:
        middle = len(ordered) // 2
        first_half = sum(row.temperature_c for row in ordered[:middle]) / len(ordered[:middle])
        second_half = sum(row.temperature_c for row in ordered[middle:]) / len(ordered[middle:])
        delta = second_half - first_half
        trend = "Rising" if delta > 0.5 else "Falling" if delta < -0.5 else "Stable"

    warnings = []
    for row in ordered:
        if row.rainfall_mm >= 25:
            warnings.append(
                {"date": row.date.isoformat(), "city": row.city, "kind": "Heavy rainfall",
                 "detail": f"{row.rainfall_mm:g} mm of rainfall"}
            )
        if row.temperature_c < 0 or row.temperature_c > 38:
            warnings.append(
                {"date": row.date.isoformat(), "city": row.city, "kind": "Temperature alert",
                 "detail": f"{row.temperature_c:g}°C is outside the comfort range"}
            )
        if row.humidity_pct >= 90:
            warnings.append(
                {"date": row.date.isoformat(), "city": row.city, "kind": "High humidity",
                 "detail": f"{row.humidity_pct}% humidity"}
            )

    wettest = max(records, key=lambda record: record.rainfall_mm)
    return {
        "record_count": len(records),
        "average_temperature_c": round(sum(temperatures) / len(temperatures), 1),
        "min_temperature_c": round(min(temperatures), 1),
        "max_temperature_c": round(max(temperatures), 1),
        "total_rainfall_mm": round(sum(rainfalls), 1),
        "average_rainfall_mm": round(sum(rainfalls) / len(rainfalls), 1),
        "average_humidity_pct": round(
            sum(record.humidity_pct for record in records) / len(records), 1
        ),
        "wettest_day": {
            "date": wettest.date.isoformat(),
            "city": wettest.city,
            "rainfall_mm": wettest.rainfall_mm,
        },
        "condition_counts": condition_counts,
        "temperature_trend": trend,
        "rainy_days": sum(record.rainfall_mm >= 1 for record in records),
        "warnings": warnings,
    }


def filter_records(records, search="", city="", condition="", start_date="", end_date=""):
    needle = search.casefold().strip()
    selected = []
    for record in records:
        if city and record.city.casefold() != city.casefold():
            continue
        if condition and record.condition.casefold() != condition.casefold():
            continue
        if start_date and record.date.isoformat() < start_date:
            continue
        if end_date and record.date.isoformat() > end_date:
            continue
        haystack = " ".join(
            (
                record.date.isoformat(),
                record.city,
                record.condition,
                str(record.temperature_c),
                str(record.rainfall_mm),
            )
        ).casefold()
        if needle and needle not in haystack:
            continue
        selected.append(record)
    return sorted(selected, key=lambda record: record.date, reverse=True)
