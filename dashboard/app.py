"""Optional Flask web server serving the interactive dashboard and SQLite API."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, send_from_directory

from config.settings import DASHBOARD_DIR, DB_PATH, REPORTS_DIR

app = Flask(__name__, static_folder=str(DASHBOARD_DIR), static_url_path="")


def _query_db(sql: str, params: tuple = ()) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.route("/")
def index():
    return send_from_directory(DASHBOARD_DIR, "index.html")


@app.route("/api/health")
def api_health():
    counts = _query_db("SELECT COUNT(*) AS clean_count FROM clean_listings")[0]
    return jsonify({"status": "ok", "database": str(DB_PATH), **counts})


@app.route("/api/submarkets")
def api_submarkets():
    rows = _query_db("SELECT * FROM submarket_summary ORDER BY submarket_yield_score DESC")
    return jsonify(rows)


@app.route("/api/opportunities")
def api_opportunities():
    rows = _query_db(
        """
        SELECT cma.*, cl.address, cl.bedrooms, cl.bathrooms, cl.days_on_market
        FROM cma_valuations cma
        JOIN clean_listings cl ON cma.listing_id = cl.listing_id
        ORDER BY cma.opportunity_score DESC
        """
    )
    return jsonify(rows)


@app.route("/api/summary")
def api_summary():
    dq = json.loads((REPORTS_DIR / "data_quality_report.json").read_text(encoding="utf-8"))
    cma = json.loads((REPORTS_DIR / "cma_model_metrics.json").read_text(encoding="utf-8"))
    cma.pop("comp_detail_map", None)
    return jsonify({"data_quality": dq, "cma_metrics": cma})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
