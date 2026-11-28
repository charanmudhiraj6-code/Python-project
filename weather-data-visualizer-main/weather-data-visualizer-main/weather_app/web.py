from datetime import date, timedelta
from pathlib import Path

from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    render_template,
    request,
    send_file,
)
from werkzeug.exceptions import RequestEntityTooLarge

from weather_app.analytics import filter_records, summarize
from weather_app.charts import render_chart
from weather_app.exports import records_csv, summary_markdown, summary_text
from weather_app.importer import import_csv_text
from weather_app.validation import ValidationError, parse_weather_record
from weather_app.storage import StorageError

bp = Blueprint("weather", __name__)


class FilterError(ValueError):
    pass


def get_store():
    return current_app.extensions["weather_store"]


def selected_records():
    records = get_store().all()
    period = request.args.get("period", "")
    if period and period not in {"7d", "30d", "90d", "all"}:
        raise FilterError("period must be 7d, 30d, 90d, or all")
    if period in {"7d", "30d", "90d"}:
        days = int(period[:-1])
        cutoff = date.today() - timedelta(days=days - 1)
        records = [row for row in records if row.date >= cutoff]
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    for field, value in (("start_date", start_date), ("end_date", end_date)):
        if value:
            try:
                parsed_date = date.fromisoformat(value)
            except ValueError as exc:
                raise FilterError(f"{field} must use YYYY-MM-DD format") from exc
            if parsed_date.isoformat() != value:
                raise FilterError(f"{field} must use YYYY-MM-DD format")
    if start_date and end_date and start_date > end_date:
        raise FilterError("start_date must be on or before end_date")
    return filter_records(
        records,
        search=request.args.get("search", ""),
        city=request.args.get("city", ""),
        condition=request.args.get("condition", ""),
        start_date=start_date,
        end_date=end_date,
    )


@bp.app_errorhandler(RequestEntityTooLarge)
def request_too_large(_error):
    return jsonify({"error": "CSV uploads must be smaller than 2 MB."}), 413


@bp.app_errorhandler(FilterError)
def invalid_filter(error):
    return jsonify({"error": str(error)}), 400


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/api/dashboard")
def dashboard():
    records = selected_records()
    cities = sorted({row.city for row in get_store().all()})
    return jsonify(
        {
            "summary": summarize(records),
            "records": [row.to_dict() for row in records],
            "cities": cities,
            "warnings": get_store().warnings,
        }
    )


@bp.get("/api/records")
def list_records():
    return jsonify({"records": [row.to_dict() for row in selected_records()]})


@bp.post("/api/records")
def add_record():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Send a JSON object with the weather record fields."}), 400
    try:
        record = parse_weather_record(payload)
        get_store().add(record)
    except ValidationError as exc:
        return jsonify({"error": "Please correct the highlighted fields.", "details": exc.errors}), 422
    except StorageError as exc:
        current_app.logger.exception("Could not save weather record")
        return jsonify({"error": str(exc)}), 500
    return jsonify({"record": record.to_dict()}), 201


@bp.post("/api/import")
def import_records():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        return jsonify({"error": "Choose a CSV file to import."}), 400
    if Path(upload.filename).suffix.casefold() != ".csv":
        return jsonify({"error": "Only .csv files are supported."}), 415
    try:
        text = upload.stream.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        return jsonify({"error": "The CSV must be encoded as UTF-8."}), 400
    records, errors = import_csv_text(text)
    if records:
        try:
            get_store().replace([*get_store().all(), *records])
        except StorageError as exc:
            current_app.logger.exception("Could not save imported weather records")
            return jsonify({"error": str(exc)}), 500
    return jsonify({"imported": len(records), "errors": errors}), 200


@bp.get("/api/charts/<metric>.png")
def chart(metric):
    if metric not in {"temperature", "rainfall"}:
        return jsonify({"error": "Choose temperature or rainfall."}), 404
    image = render_chart(selected_records(), metric)
    return send_file(image, mimetype="image/png", download_name=f"{metric}-trend.png")


@bp.get("/api/export/<format_name>")
def export(format_name):
    records = selected_records()
    formats = {
        "csv": (records_csv(records), "text/csv; charset=utf-8", "weather-records.csv"),
        "md": (summary_markdown(records), "text/markdown; charset=utf-8", "weather-summary.md"),
        "txt": (summary_text(records), "text/plain; charset=utf-8", "weather-summary.txt"),
    }
    if format_name not in formats:
        return jsonify({"error": "Choose csv, md, or txt."}), 404
    content, content_type, filename = formats[format_name]
    return Response(
        content,
        content_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "records": len(get_store().all())})
