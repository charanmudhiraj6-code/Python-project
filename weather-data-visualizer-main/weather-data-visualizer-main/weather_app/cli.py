import argparse
import sys
from pathlib import Path

from weather_app.analytics import summarize
from weather_app.charts import render_chart
from weather_app.exports import records_csv, summary_markdown, summary_text
from weather_app.importer import import_csv_text
from weather_app.storage import StorageError, WeatherStore
from weather_app.validation import CONDITIONS, ValidationError, parse_weather_record

RESET = "\033[0m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
GREEN = "\033[92m"


def print_banner():
    print(f"\n{CYAN}╭──────────────────────────────────────────╮")
    print("│       WEATHER DATA VISUALIZER             │")
    print(f"╰──────────────────────────────────────────╯{RESET}")


def prompt_record():
    while True:
        values = {}
        values["date"] = input("Date (YYYY-MM-DD): ").strip()
        values["city"] = input("City: ").strip()
        values["temperature_c"] = input("Temperature (°C): ").strip()
        values["rainfall_mm"] = input("Rainfall (mm): ").strip()
        values["humidity_pct"] = input("Humidity (0–100%): ").strip()
        values["wind_speed_kmh"] = input("Wind speed (km/h): ").strip()
        values["condition"] = input(f"Condition ({', '.join(CONDITIONS)}): ").strip()
        try:
            return parse_weather_record(values)
        except ValidationError as exc:
            for error in exc.errors:
                print(f"{YELLOW}Input error: {error}.{RESET}")
            print("Please enter the complete record again.\n")


def display_records(records):
    if not records:
        print("No matching weather records.")
        return
    headings = ("DATE", "CITY", "TEMP °C", "RAIN mm", "HUMIDITY", "WIND km/h", "CONDITION")
    rows = [
        (
            row.date.isoformat(),
            row.city,
            f"{row.temperature_c:g}",
            f"{row.rainfall_mm:g}",
            f"{row.humidity_pct}%",
            f"{row.wind_speed_kmh:g}",
            row.condition,
        )
        for row in records
    ]
    widths = [max(len(headings[i]), *(len(row[i]) for row in rows)) for i in range(len(headings))]
    print(" | ".join(label.ljust(widths[i]) for i, label in enumerate(headings)))
    print("-+-".join("-" * width for width in widths))
    for start in range(0, len(rows), 20):
        for row in rows[start : start + 20]:
            print(" | ".join(value.ljust(widths[i]) for i, value in enumerate(row)))
        if start + 20 < len(rows):
            input("— Next 20 records; press Enter to continue —")


def choose_report_path(reports_dir, filename):
    reports_dir.mkdir(parents=True, exist_ok=True)
    return reports_dir / filename


def run_menu(store, reports_dir):
    while True:
        print(f"\n{CYAN}1{RESET} Add a weather record")
        print(f"{CYAN}2{RESET} Browse and search records")
        print(f"{CYAN}3{RESET} View analytics and threshold warnings")
        print(f"{CYAN}4{RESET} Generate a chart")
        print(f"{CYAN}5{RESET} Import a CSV dataset")
        print(f"{CYAN}6{RESET} Export a report")
        print(f"{CYAN}0{RESET} Exit")
        choice = input("Choose an option: ").strip()
        try:
            if choice == "1":
                record = prompt_record()
                store.add(record)
                print(f"{GREEN}Record saved to JSON and CSV.{RESET}")
            elif choice == "2":
                search = input("Search city, date, condition, temperature, or rainfall (blank = all): ")
                records = store.all()
                if search.strip():
                    term = search.strip().casefold()
                    records = [
                        row for row in records
                        if term in " ".join(map(str, row.to_dict().values())).casefold()
                    ]
                display_records(sorted(records, key=lambda row: row.date, reverse=True))
            elif choice == "3":
                stats = summarize(store.all())
                for label in (
                    "record_count", "average_temperature_c", "min_temperature_c",
                    "max_temperature_c", "total_rainfall_mm", "average_humidity_pct",
                    "temperature_trend", "rainy_days",
                ):
                    print(f"{label.replace('_', ' ').title()}: {stats[label]}")
                print("Condition counts:", stats["condition_counts"])
                for warning in stats["warnings"]:
                    print(
                        f"{YELLOW}WARNING {warning['date']} · {warning['city']}: "
                        f"{warning['kind']} ({warning['detail']}){RESET}"
                    )
                if not stats["warnings"]:
                    print(f"{GREEN}No threshold warnings.{RESET}")
            elif choice == "4":
                metric = input("Chart type (temperature/rainfall): ").strip().casefold()
                if metric not in {"temperature", "rainfall"}:
                    print("Choose temperature or rainfall.")
                    continue
                destination = choose_report_path(reports_dir, f"{metric}-trend.png")
                image = render_chart(store.all(), metric)
                destination.write_bytes(image.getvalue())
                print(f"Chart saved to {destination.resolve()}")
            elif choice == "5":
                path = Path(input("Path to CSV file: ").strip().strip('"'))
                try:
                    text = path.read_text(encoding="utf-8-sig")
                    imported, errors = import_csv_text(text)
                    store.replace([*store.all(), *imported])
                    print(f"{GREEN}Imported {len(imported)} valid record(s).{RESET}")
                    for error in errors:
                        print(f"{YELLOW}Row {error['row']}: {'; '.join(error['errors'])}{RESET}")
                except OSError as exc:
                    print(f"Could not read CSV: {exc}")
            elif choice == "6":
                format_name = input("Export format (md/txt/csv): ").strip().casefold()
                if format_name == "md":
                    content, filename = summary_markdown(store.all()), "weather-summary.md"
                elif format_name == "txt":
                    content, filename = summary_text(store.all()), "weather-summary.txt"
                elif format_name == "csv":
                    content, filename = records_csv(store.all()), "weather-records.csv"
                else:
                    print("Choose md, txt, or csv.")
                    continue
                destination = choose_report_path(reports_dir, filename)
                destination.write_text(content, encoding="utf-8", newline="")
                print(f"Report saved to {destination.resolve()}")
            elif choice == "0":
                print("Your weather data is saved locally. Goodbye!")
                return
            else:
                print("Enter one of the listed menu numbers.")
        except ValidationError as exc:
            for error in exc.errors:
                print(f"{YELLOW}Input error: {error}. Please try again.{RESET}")
        except (StorageError, OSError) as exc:
            print(f"{YELLOW}Operation failed: {exc}{RESET}")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return


def main():
    parser = argparse.ArgumentParser(description="Weather Data Visualizer terminal interface")
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent.parent / "data")
    parser.add_argument(
        "--reports-dir", type=Path, default=Path(__file__).resolve().parent.parent / "reports"
    )
    args = parser.parse_args()
    try:
        store = WeatherStore(args.data_dir)
    except StorageError as exc:
        print(f"Could not initialize weather storage: {exc}", file=sys.stderr)
        return 1
    for warning in store.warnings:
        print(f"{YELLOW}Storage warning: {warning}{RESET}")
    print_banner()
    run_menu(store, args.reports_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
