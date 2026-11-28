from pathlib import Path

from flask import Flask

from weather_app.storage import WeatherStore
from weather_app.web import bp


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="local-weather-visualizer",
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        DATA_DIR=None,
        REPORTS_DIR=None,
    )
    if test_config:
        app.config.update(test_config)

    root = Path(app.root_path).parent
    data_dir = app.config["DATA_DIR"] or root / "data"
    reports_dir = app.config["REPORTS_DIR"] or root / "reports"
    app.extensions["weather_store"] = WeatherStore(data_dir)
    app.config["REPORTS_DIR"] = reports_dir
    app.register_blueprint(bp)
    return app
