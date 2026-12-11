"""BranchLab Flask application entry point."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from flask import Flask, render_template

from api.routes import api_bp
from config import DB_PATH, HOST, PORT
from core.cpu import CPUSimulator
from persistence.repository import ExperimentRepository


def create_app(db_path: Optional[Path | str] = None) -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config["JSON_SORT_KEYS"] = False
    app.config["SIMULATOR"] = CPUSimulator()
    app.config["REPOSITORY"] = ExperimentRepository(db_path or DB_PATH)
    app.config["LAST_BENCHMARK"] = None

    app.register_blueprint(api_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False)
