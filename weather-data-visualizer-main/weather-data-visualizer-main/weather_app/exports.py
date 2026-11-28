import csv
import io

from weather_app.analytics import summarize
from weather_app.storage import FIELDS


def records_csv(records):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(record.to_dict() for record in records)
    return output.getvalue()


def summary_markdown(records):
    summary = summarize(records)
    if not records:
        return "# Weather data report\n\nNo weather records match the selected filters.\n"
    lines = [
        "# Weather data report",
        "",
        f"- Records analyzed: {summary['record_count']}",
        f"- Average temperature: {summary['average_temperature_c']} °C",
        f"- Temperature range: {summary['min_temperature_c']}–{summary['max_temperature_c']} °C",
        f"- Total rainfall: {summary['total_rainfall_mm']} mm",
        f"- Average humidity: {summary['average_humidity_pct']}%",
        f"- Temperature trend: {summary['temperature_trend']}",
        f"- Rainy days: {summary['rainy_days']}",
        "",
        "## Conditions",
        "",
    ]
    lines.extend(
        f"- {condition}: {count}"
        for condition, count in sorted(summary["condition_counts"].items())
    )
    lines.extend(["", "## Threshold warnings", ""])
    if summary["warnings"]:
        lines.extend(
            f"- {warning['date']} · {warning['city']}: {warning['kind']} — {warning['detail']}"
            for warning in summary["warnings"]
        )
    else:
        lines.append("- No weather thresholds were breached.")
    lines.append("")
    return "\n".join(lines)


def summary_text(records):
    return summary_markdown(records).replace("# ", "").replace("## ", "").replace("- ", "• ")
