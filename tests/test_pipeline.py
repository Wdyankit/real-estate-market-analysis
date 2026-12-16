"""Integration and unit tests for the Real Estate Market Analysis & CMA pipeline."""

from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

import pandas as pd

from config.settings import DASHBOARD_DIR, DB_PATH, REPORTS_DIR, SQL_DIR, WAREHOUSE_DIR
from src.build_dashboard import build_dashboard_bundle
from src.cma_engine import run_cma_workflow
from src.etl_pipeline import run_etl
from src.generate_raw_data import generate_dirty_dataset


class TestRealEstatePipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw_path = generate_dirty_dataset()
        cls.clean_df, cls.audit = run_etl(raw_csv_path=cls.raw_path, db_path=DB_PATH)
        cls.cma_df, cls.submarket_df, cls.model_meta = run_cma_workflow(db_path=DB_PATH)
        cls.bundle_path = build_dashboard_bundle(db_path=DB_PATH)

    def test_over_1000_clean_records_and_zero_missing(self) -> None:
        self.assertGreater(self.audit["raw_records_extracted"], 1000)
        self.assertGreater(len(self.clean_df), 1000)
        self.assertGreater(self.audit["duplicates_removed"], 0)
        self.assertGreater(self.audit["total_missing_fields_resolved"], 100)
        for col, rem in self.audit["missing_values_after_imputation"].items():
            self.assertEqual(rem, 0, f"Column {col} still has missing values")

    def test_outlier_normalization_reduces_skew_and_std(self) -> None:
        before = self.audit["ppsf_stats_before_normalization"]
        after = self.audit["ppsf_stats_after_normalization"]
        self.assertGreater(self.audit["outliers_detected_and_normalized"], 10)
        self.assertLess(after["std"], before["std"])
        self.assertLess(abs(after["skew"]), abs(before["skew"]))
        self.assertTrue((self.clean_df["price_per_sqft_normalized"] > 0).all())
        self.assertGreater(self.clean_df["price_per_sqft_normalized"].median(), 5000.0)

    def test_sqlite_schema_views_and_queries(self) -> None:
        conn = sqlite3.connect(DB_PATH)
        try:
            views = {
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='view'"
                ).fetchall()
            }
            expected_views = {
                "vw_raw_data_audit",
                "vw_clean_sold_comps",
                "vw_active_inventory",
                "vw_monthly_neighborhood_trends",
                "vw_property_type_kpis",
                "vw_data_quality_summary",
            }
            self.assertTrue(expected_views.issubset(views))

            sql_text = (SQL_DIR / "03_cma_and_kpi_queries.sql").read_text(encoding="utf-8")
            queries = [q.strip() for q in sql_text.split(";") if "SELECT" in q.upper()]
            self.assertEqual(len(queries), 5)
            for idx, q in enumerate(queries):
                res = pd.read_sql_query(q, conn)
                self.assertGreater(len(res), 0, f"SQL query {idx + 1} returned 0 rows")
        finally:
            conn.close()

    def test_hedonic_model_and_cma_valuations(self) -> None:
        clean_cv = self.model_meta["cv_metrics_after_outlier_normalization"]
        raw_cv = self.model_meta["cv_metrics_raw_with_outliers"]
        self.assertGreater(clean_cv["r2"], 0.88)
        self.assertGreater(clean_cv["r2"], raw_cv["r2"])
        self.assertGreater(len(self.cma_df), 100)
        self.assertTrue((self.cma_df["comp_count"] >= 3).all())
        self.assertGreater(self.model_meta["strong_buy_count"], 5)

        top_quadrants = set(self.submarket_df.head(4)["market_quadrant"].tolist())
        self.assertIn("High-Yield Undervalued", top_quadrants)

    def test_warehouse_and_dashboard_artifacts_exist(self) -> None:
        expected_csvs = [
            "fact_listings.csv",
            "fact_cma_opportunities.csv",
            "dim_neighborhood.csv",
            "dim_property_type.csv",
            "dim_date.csv",
            "agg_submarket_trends.csv",
            "agg_monthly_neighborhood_trends.csv",
        ]
        for fname in expected_csvs:
            fpath = WAREHOUSE_DIR / fname
            self.assertTrue(fpath.exists(), f"Missing warehouse CSV: {fname}")
            self.assertGreater(fpath.stat().st_size, 100)

        payload = json.loads(self.bundle_path.read_text(encoding="utf-8"))
        self.assertIn("listings", payload)
        self.assertIn("cma_opportunities", payload)
        self.assertIn("submarkets", payload)
        self.assertGreater(len(payload["listings"]), 1000)
        self.assertTrue((DASHBOARD_DIR / "dashboard_data.js").exists())
        self.assertTrue((REPORTS_DIR / "data_quality_report.md").exists())
        self.assertTrue((REPORTS_DIR / "cma_executive_summary.md").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
