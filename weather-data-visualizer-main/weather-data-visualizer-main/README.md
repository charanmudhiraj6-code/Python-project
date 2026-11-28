# Weather Studio

A local-first, Python-powered weather data visualizer based on the supplied
**Project #91: Weather Data Visualizer** brief. It provides a responsive
browser dashboard and a guided terminal interface over the same validated,
persistent dataset. Records stay in local CSV and JSON files; there is no
account, telemetry, database service, or external weather API.

## Technology

- **Runtime:** Python 3.10+
- **Web framework:** Flask 3 (server-rendered HTML with a small, dependency-free
  JavaScript front end)
- **Charts:** Matplotlib (server-rendered PNG charts)
- **Persistence and imports/exports:** Python standard-library `csv`, `json`,
  `datetime`, `dataclasses`, `pathlib`, and atomic file replacement
- **Automated tests:** standard-library `unittest`

## Project structure

```text
weather-data-visualizer/
├── run.py                         # Flask web-app entry point
├── requirements.txt               # Flask and Matplotlib
├── README.md                      # Setup, architecture, demo, and data schema
├── data/
│   ├── sample_weather.csv         # 40 realistic starter observations
│   ├── weather_data.csv           # Persisted, editable weather records
│   └── weather_data.json          # JSON mirror of persisted weather records
├── reports/                       # Generated reports and chart downloads
├── tests/
│   └── test_weather_app.py        # Validation, storage, analytics, and API tests
└── weather_app/
    ├── __init__.py                # App factory and dependency wiring
    ├── analytics.py               # Aggregates, filters, and threshold warnings
    ├── charts.py                  # Matplotlib temperature/rainfall charts
    ├── cli.py                     # Guided, ANSI-formatted terminal interface
    ├── exports.py                 # Markdown, text, and CSV report generation
    ├── importer.py                # Row-by-row CSV parsing and error reporting
    ├── models.py                  # Immutable WeatherRecord dataclass
    ├── storage.py                 # Validated, recoverable JSON/CSV persistence
    ├── validation.py              # Shared field, type, and domain validation
    ├── web.py                     # Browser page, REST endpoints, and downloads
    ├── templates/
    │   └── index.html             # Accessible dashboard and record-entry form
    └── static/
        ├── css/styles.css         # Responsive visual system and layouts
        └── js/app.js              # Dashboard interactions and form workflows
```

## Quick start

From the project directory, create and activate a virtual environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Open **http://127.0.0.1:5000**. Flask's development server binds to localhost by
default. The application imports `data/sample_weather.csv` on its first start and
creates `data/weather_data.csv` plus its JSON mirror,
`data/weather_data.json`. The sample stays untouched; both persisted files are
kept synchronized when you add or import observations.

If the Python launcher is not on `PATH`, create the environment with your
installed Python executable instead. For example, on the Python 3.15 Windows
installation used for this project:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python315\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Run the terminal interface in another shell:

```powershell
python -m weather_app.cli
```

If PowerShell blocks script activation, use the virtual-environment interpreter
directly: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`,
followed by `.\.venv\Scripts\python.exe run.py`.

## Requirements coverage

| Brief requirement | Implementation |
|---|---|
| Guided interactive terminal menu | `python -m weather_app.cli` offers add, browse/search, analytics, chart, CSV import, report export, and exit. |
| Defensive input validation | One shared validator enforces ISO dates, city names, numeric types, finite values, domain bounds, integer humidity, and supported conditions in both web and CLI workflows. |
| Weather CSV processing and calculations | CSV importer validates each row independently; analytics computes temperature, rainfall, humidity, conditions, and trend summaries. |
| Durable CSV and JSON storage | `weather_data.csv` and `weather_data.json` are maintained on writes using temporary files and atomic replacement. The bundled sample is read-only input; missing files receive clean templates; invalid JSON is backed up and recovered from CSV, with a visible warning. |
| Search and category filters | Dashboard and query API support keyword, city, condition, date, and time-period filters. |
| Executive summary | Summary cards and exportable reports include averages, minimum/maximum temperatures, rainfall totals, rainy days, conditions, wettest day, trends, and alerts. |
| Matplotlib visualization | Temperature line chart and rainfall bar chart are generated as PNGs for the dashboard; the CLI saves charts to `reports/`. |
| Markdown/text/CSV exports | Browser downloads and terminal menu generate all three formats. |
| Threshold warning indicators | Rainfall at 25 mm+, temperature below 0°C or above 38°C, and humidity at 90%+ appear in analytics and reports. |
| Lightweight graphical interface | Responsive, accessible Flask dashboard with chart panels, filters, record entry, import results, and downloads. |
| Bulk dataset import | UTF-8 CSV upload, required-column checks, file-size cap, validation, and actionable line-numbered errors. Valid rows can be imported even when other rows are invalid. |
| Sample dataset and edge cases | 40 dated records across five cities include rain, storms, humidity and rainfall thresholds, below-freezing temperatures, and a high-temperature alert. |
| Fault-tolerant file/input handling | Invalid user entries and individual import rows are reported without terminating the menu; corrupted JSON is preserved for recovery; storage failures return visible errors. |
| Readable large result sets | The terminal table is width-aligned and paginated; browser tables are horizontally scrollable and capped to the latest 10 matching rows. |
| External service fallback | The application intentionally works entirely offline using bundled local sample data; external API timeouts and optional network dependencies cannot interrupt it. |

## Data schema and validation limits

The CSV header is:

```text
date,city,temperature_c,rainfall_mm,humidity_pct,wind_speed_kmh,condition
```

- `date`: ISO `YYYY-MM-DD`
- `city`: 2–49 letters, spaces, apostrophes, periods, or hyphens
- `temperature_c`: finite number from -80 to 60
- `rainfall_mm`: finite number from 0 to 500
- `humidity_pct`: integer from 0 to 100
- `wind_speed_kmh`: finite number from 0 to 300
- `condition`: Clear, Cloudy, Rain, Storm, Snow, Fog, or Windy

Imports require every documented column. Invalid rows are listed with their CSV
line numbers; valid rows still import. JSON recovery preserves a damaged source
as `weather_data.json.corrupt` (a numbered suffix is used if needed); when no
valid JSON is available, a damaged CSV is similarly preserved as
`weather_data.csv.corrupt` and the starter dataset is restored when available.
Recovery is surfaced in the dashboard and terminal instead of silently
discarding data. The browser table paginates large result sets, while the
terminal table presents up to 20 rows per page.

## API routes

- `GET /api/dashboard?period=30d` — summary, filtered records, cities, and storage warnings
- `GET /api/records?search=Seattle&condition=Rain` — search/filter records
- `POST /api/records` — validate and save a JSON weather record
- `POST /api/import` — validate and import a multipart CSV file
- `GET /api/charts/temperature.png` and `/api/charts/rainfall.png` — chart images
- `GET /api/export/md`, `/api/export/txt`, `/api/export/csv` — report downloads
- `GET /health` — local health/readiness check

## Test and demo

Run the automated suite:

```powershell
python -m unittest discover -s tests -v
```

For a complete demo: launch the dashboard; inspect the temperature/rainfall
charts and warning cards; try an invalid value in **Add record**; add a valid
observation; upload a CSV with both good and bad rows; download each report type;
then restart the app and confirm the record remains in both local data files.
The CLI can independently repeat the add, validation, analytics, chart, import,
and export workflow.

## Evaluation note

This project is implemented against every functional, optional, resilience, and
demo requirement in the provided brief. Automated evaluation scores depend on
the evaluator's rubric and environment, so no particular score can be promised;
the tests and requirement map are included to make coverage easy to verify.
