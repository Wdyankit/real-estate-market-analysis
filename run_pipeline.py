"""End-to-end runner for the Real Estate Market Analysis & Automated CMA workflow."""

from __future__ import annotations

import argparse
from pathlib import Path

from config.settings import DB_PATH, RAW_CSV_PATH, RAW_RECORD_COUNT
from src.build_dashboard import build_dashboard_bundle
from src.cma_engine import run_cma_workflow
from src.etl_pipeline import run_etl
from src.generate_raw_data import generate_dirty_dataset


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run end-to-end Real Estate Market Analysis, SQL ETL, CMA & Dashboard build."
    )
    parser.add_argument(
        "--skip-generate",
        action="store_true",
        help="Use existing raw CSV instead of regenerating synthetic dataset.",
    )
    parser.add_argument(
        "--raw-csv",
        type=Path,
        default=RAW_CSV_PATH,
        help="Path to raw CSV listing records.",
    )
    args = parser.parse_args()

    if not args.skip_generate or not args.raw_csv.exists():
        generate_dirty_dataset(total_target=RAW_RECORD_COUNT, output_path=args.raw_csv)

    clean_df, audit = run_etl(raw_csv_path=args.raw_csv, db_path=DB_PATH)
    cma_df, submarket_df, model_meta = run_cma_workflow(db_path=DB_PATH)
    bundle_path = build_dashboard_bundle(db_path=DB_PATH)

    clean_m = model_meta["cv_metrics_after_outlier_normalization"]
    raw_m = model_meta["cv_metrics_raw_with_outliers"]

    print("=== REAL ESTATE MARKET ANALYSIS & CMA PIPELINE COMPLETE ===")
    print(f"Raw Records Extracted     : {audit['raw_records_extracted']:,}")
    print(f"Duplicates Removed        : {audit['duplicates_removed']:,}")
    print(f"Missing Fields Resolved   : {audit['total_missing_fields_resolved']:,}")
    print(f"Outliers Normalized       : {audit['outliers_detected_and_normalized']:,}")
    print(f"Clean Warehouse Records   : {len(clean_df):,}")
    print(f"Hedonic R^2 (Raw -> Norm) : {raw_m['r2']:.4f} -> {clean_m['r2']:.4f}")
    print(f"Active Listings Evaluated : {len(cma_df):,}")
    print(f"Submarkets Ranked         : {len(submarket_df):,}")
    print(f"SQLite Database           : {DB_PATH}")
    print(f"Dashboard Bundle          : {bundle_path}")


if __name__ == "__main__":
    main()
