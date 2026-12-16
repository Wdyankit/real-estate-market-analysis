"""Compile dashboard JSON & JS bundle from SQLite warehouse and audit reports."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from config.settings import DASHBOARD_DIR, DB_PATH, REPORTS_DIR


def build_dashboard_bundle(db_path: Path = DB_PATH, output_dir: Path = DASHBOARD_DIR) -> Path:
    """Export SQLite warehouse tables & model reports for the interactive dashboard."""
    output_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        listings_df = pd.read_sql_query(
            """
            SELECT
                listing_id,
                address,
                neighborhood_name,
                region,
                property_type_name,
                listing_status,
                list_date,
                close_date,
                SUBSTR(COALESCE(close_date, list_date), 1, 7) AS activity_month,
                SUBSTR(COALESCE(close_date, list_date), 1, 4) AS activity_year,
                days_on_market,
                sqft,
                bedrooms,
                bathrooms,
                year_built,
                condition_score,
                hoa_fee,
                list_price,
                sale_price,
                effective_price,
                price_per_sqft_raw,
                price_per_sqft_normalized,
                price_normalized,
                sale_to_list_ratio,
                estimated_monthly_rent,
                gross_rental_yield_pct,
                net_cap_rate_pct,
                is_imputed,
                is_outlier,
                outlier_reason
            FROM clean_listings
            ORDER BY list_date DESC
            """,
            conn,
        )
        cma_df = pd.read_sql_query(
            """
            SELECT
                cma.*,
                cl.address,
                cl.region,
                cl.bedrooms,
                cl.bathrooms,
                cl.year_built,
                cl.condition_score,
                cl.days_on_market,
                cl.is_outlier
            FROM cma_valuations cma
            JOIN clean_listings cl ON cma.listing_id = cl.listing_id
            ORDER BY cma.opportunity_score DESC
            """,
            conn,
        )
        submarket_df = pd.read_sql_query(
            "SELECT * FROM submarket_summary ORDER BY submarket_yield_score DESC",
            conn,
        )
    finally:
        conn.close()

    quality_report = json.loads((REPORTS_DIR / "data_quality_report.json").read_text(encoding="utf-8"))
    cma_metrics = json.loads((REPORTS_DIR / "cma_model_metrics.json").read_text(encoding="utf-8"))

    comp_map = cma_metrics.pop("comp_detail_map", {})

    # Convert NaNs cleanly for JSON serialization
    listings_records = json.loads(listings_df.to_json(orient="records"))
    cma_records = json.loads(cma_df.to_json(orient="records"))
    for rec in cma_records:
        rec["comps"] = comp_map.get(rec["listing_id"], [])

    submarket_records = json.loads(submarket_df.to_json(orient="records"))

    payload = {
        "generated_at": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "quality_audit": quality_report,
        "model_metrics": cma_metrics,
        "submarkets": submarket_records,
        "cma_opportunities": cma_records,
        "listings": listings_records,
    }

    json_path = output_dir / "dashboard_data.json"
    js_path = output_dir / "dashboard_data.js"
    serialized = json.dumps(payload, separators=(",", ":"))
    json_path.write_text(serialized, encoding="utf-8")
    js_path.write_text(f"window.DASHBOARD_DATA = {serialized};\n", encoding="utf-8")
    return json_path


if __name__ == "__main__":
    out = build_dashboard_bundle()
    print(f"Built interactive dashboard data bundle at {out}")
