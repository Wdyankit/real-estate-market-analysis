"""Python (Pandas) + SQL ETL Pipeline for Real Estate Listings.

Stages raw CSV data into SQLite (`raw_listings`), extracts via SQL into Pandas,
resolves missing values with hierarchical group-median imputation, detects and
normalizes statistical outliers via Tukey IQR fences + Modified Z-Score (MAD),
and loads a Star Schema SQLite data warehouse + Power BI CSV exports.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config.settings import (
    ANNUAL_PROPERTY_TAX_RATE,
    CURRENCY_SYMBOL,
    DB_PATH,
    EXPENSE_RATIO_DEFAULT,
    IQR_MULTIPLIER,
    MIN_VALID_PPSF,
    MODIFIED_Z_THRESHOLD,
    NEIGHBORHOODS,
    PRICE_ROUND_STEP,
    PROCESSED_DATA_DIR,
    RAW_CSV_PATH,
    RENT_ROUND_STEP,
    REPORTS_DIR,
    SQL_DIR,
    VACANCY_RATE,
    WAREHOUSE_DIR,
)

MISSING_TOKENS = {"", "N/A", "NA", "NONE", "NULL", "--", "-", "NAN"}

PROPERTY_TYPE_ALIASES = {
    "sfh": "Single Family",
    "single family": "Single Family",
    "single-family": "Single Family",
    "single_family": "Single Family",
    "condo": "Condo",
    "condominium": "Condo",
    "townhouse": "Townhouse",
    "townhome": "Townhouse",
    "multi-family": "Multi-Family",
    "multi family": "Multi-Family",
    "duplex/multi-family": "Multi-Family",
}

NEIGHBORHOOD_CANONICAL = {
    re.sub(r"[^a-z0-9]", "", name.lower()): name for name in NEIGHBORHOODS
}


def _clean_text_token(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    text = str(val).strip()
    if text.upper() in MISSING_TOKENS:
        return None
    return re.sub(r"\s+", " ", text)


def _canonicalize_neighborhood(val: Any) -> str | None:
    text = _clean_text_token(val)
    if text is None:
        return None
    key = re.sub(r"[^a-z0-9]", "", text.lower())
    if key in NEIGHBORHOOD_CANONICAL:
        return NEIGHBORHOOD_CANONICAL[key]
    return text.title()


def _canonicalize_property_type(val: Any) -> str | None:
    text = _clean_text_token(val)
    if text is None:
        return None
    lowered = text.lower()
    return PROPERTY_TYPE_ALIASES.get(lowered, text.title())


def _parse_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip()
    cleaned = cleaned.where(~cleaned.str.upper().isin(MISSING_TOKENS), np.nan)
    cleaned = (
        cleaned.str.replace("₹", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace(r"(?i)\b(?:inr|rs)\.?", "", regex=True)
        .str.replace(",", "", regex=False)
        .str.replace(r"(?i)\bsq\s*ft\b|\bsqft\b", "", regex=True)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_mixed_dates(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip()
    cleaned = cleaned.where(~cleaned.str.upper().isin(MISSING_TOKENS), None)
    return pd.to_datetime(cleaned, format="mixed", errors="coerce")


def _hierarchical_impute(
    df: pd.DataFrame,
    target_col: str,
    group_levels: list[list[str]],
    round_int: bool = False,
    round_half: bool = False,
) -> pd.Series:
    result = df[target_col].copy()
    for cols in group_levels:
        missing_mask = result.isna()
        if not missing_mask.any():
            break
        group_medians = df.groupby(cols, dropna=False)[target_col].transform("median")
        result = result.fillna(group_medians)

    if result.isna().any():
        result = result.fillna(df[target_col].median())

    if round_int:
        result = result.round(0).astype("int64")
    elif round_half:
        result = (result * 2.0).round(0) / 2.0
    return result


def stage_raw_to_sqlite(raw_csv_path: Path, db_path: Path) -> sqlite3.Connection:
    """Create schema from SQL DDL and bulk-load raw CSV into SQL staging table."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    schema_sql = (SQL_DIR / "01_schema_and_staging.sql").read_text(encoding="utf-8")
    conn.executescript(schema_sql)

    raw_df = pd.read_csv(raw_csv_path, dtype=str, keep_default_na=False)
    raw_df.to_sql("raw_listings", conn, if_exists="append", index=False)
    conn.commit()
    return conn


def clean_and_preprocess(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean strings, deduplicate, impute nulls, and normalize cohort outliers."""
    audit: dict[str, Any] = {
        "raw_records_extracted": int(len(df_raw)),
    }

    df = df_raw.drop(columns=["raw_row_id", "ingested_at"], errors="ignore").copy()

    # 1. Standardize categorical & identifier columns
    df["listing_id"] = df["listing_id"].map(_clean_text_token)
    df["address"] = df["address"].map(_clean_text_token)
    df["neighborhood_name"] = df["neighborhood"].map(_canonicalize_neighborhood)
    df["property_type_name"] = df["property_type"].map(_canonicalize_property_type)
    df["listing_status"] = df["listing_status"].map(_clean_text_token).str.title()
    df["region"] = df["neighborhood_name"].map(
        lambda nb: NEIGHBORHOODS.get(nb, {}).get("region", "Other")
    )

    # 2. Parse numeric and date fields
    numeric_cols = [
        "days_on_market",
        "sqft",
        "bedrooms",
        "bathrooms",
        "lot_size_sqft",
        "year_built",
        "condition_score",
        "garage_spaces",
        "hoa_fee",
        "list_price",
        "sale_price",
        "estimated_monthly_rent",
    ]
    for col in numeric_cols:
        df[col] = _parse_numeric(df[col])

    df["list_date"] = _parse_mixed_dates(df["list_date"])
    df["close_date"] = _parse_mixed_dates(df["close_date"])

    # 3. Deduplicate on listing_id (prefer highest completeness + non-null sale_price)
    completeness_cols = numeric_cols + ["address", "neighborhood_name", "property_type_name"]
    df["_completeness"] = df[completeness_cols].notna().sum(axis=1)
    df = df.sort_values(
        by=["listing_id", "_completeness", "days_on_market"],
        ascending=[True, False, False],
        na_position="last",
    )
    before_dedup = len(df)
    df = df.dropna(subset=["listing_id"]).drop_duplicates(subset=["listing_id"], keep="first").copy()
    df = df.drop(columns=["_completeness"])
    audit["duplicates_removed"] = int(before_dedup - len(df))

    # 4. Drop records with unrecoverable critical identifiers/pricing
    valid_status_mask = df["listing_status"].isin(["Sold", "Active", "Pending"])
    valid_price_mask = df["list_price"].notna() & (df["list_price"] > 0)
    valid_core_mask = (
        df["neighborhood_name"].notna()
        & df["property_type_name"].notna()
        & df["list_date"].notna()
        & valid_status_mask
        & valid_price_mask
    )
    invalid_dropped = int((~valid_core_mask).sum())
    df = df.loc[valid_core_mask].copy().reset_index(drop=True)
    audit["invalid_price_or_core_dropped"] = invalid_dropped

    # 5. Convert physically impossible measurements to NaN for reliable imputation
    physical_repairs = 0
    bad_sqft = df["sqft"].notna() & (df["sqft"] < 250)
    physical_repairs += int(bad_sqft.sum())
    df.loc[bad_sqft, "sqft"] = np.nan

    bad_year = df["year_built"].notna() & ((df["year_built"] < 1900) | (df["year_built"] > 2026))
    physical_repairs += int(bad_year.sum())
    df.loc[bad_year, "year_built"] = np.nan

    bad_beds = df["bedrooms"].notna() & (df["bedrooms"] <= 0)
    physical_repairs += int(bad_beds.sum())
    df.loc[bad_beds, "bedrooms"] = np.nan

    bad_baths = df["bathrooms"].notna() & (df["bathrooms"] <= 0)
    physical_repairs += int(bad_baths.sum())
    df.loc[bad_baths, "bathrooms"] = np.nan

    bad_cond = df["condition_score"].notna() & ((df["condition_score"] < 1) | (df["condition_score"] > 5))
    df.loc[bad_cond, "condition_score"] = np.nan
    audit["physical_anomalies_repaired"] = physical_repairs

    # 6. Track missing values before imputation (per-row & per-column)
    impute_cols = [
        "bedrooms",
        "bathrooms",
        "sqft",
        "lot_size_sqft",
        "year_built",
        "condition_score",
        "garage_spaces",
        "hoa_fee",
        "days_on_market",
        "estimated_monthly_rent",
    ]
    missing_before = {col: int(df[col].isna().sum()) for col in impute_cols}
    missing_row_matrix = df[impute_cols].isna()
    df["imputed_fields_count"] = missing_row_matrix.sum(axis=1).astype("int64")
    df["is_imputed"] = (df["imputed_fields_count"] > 0).astype("int64")

    # 7. Hierarchical Group-Median & Domain-Rule Imputation
    df["bedrooms"] = _hierarchical_impute(
        df,
        "bedrooms",
        [["neighborhood_name", "property_type_name"], ["property_type_name"]],
        round_int=True,
    )
    df["bathrooms"] = _hierarchical_impute(
        df,
        "bathrooms",
        [["neighborhood_name", "property_type_name", "bedrooms"], ["property_type_name", "bedrooms"]],
        round_half=True,
    )
    df["sqft"] = _hierarchical_impute(
        df,
        "sqft",
        [
            ["neighborhood_name", "property_type_name", "bedrooms"],
            ["neighborhood_name", "property_type_name"],
            ["property_type_name"],
        ],
    ).round(0)
    df["year_built"] = _hierarchical_impute(
        df,
        "year_built",
        [["neighborhood_name", "property_type_name"], ["neighborhood_name"]],
        round_int=True,
    )
    df["condition_score"] = _hierarchical_impute(
        df,
        "condition_score",
        [["neighborhood_name", "property_type_name"], ["property_type_name"]],
        round_int=True,
    ).clip(1, 5)
    df["garage_spaces"] = _hierarchical_impute(
        df,
        "garage_spaces",
        [["property_type_name", "bedrooms"], ["property_type_name"]],
        round_int=True,
    )
    df["days_on_market"] = _hierarchical_impute(
        df,
        "days_on_market",
        [["neighborhood_name", "listing_status"], ["neighborhood_name"]],
        round_int=True,
    ).clip(1, 365)

    # Lot size: Condos have 0 lot sqft; others use group median
    condo_mask = df["property_type_name"] == "Condo"
    df.loc[condo_mask & df["lot_size_sqft"].isna(), "lot_size_sqft"] = 0.0
    df["lot_size_sqft"] = _hierarchical_impute(
        df,
        "lot_size_sqft",
        [["neighborhood_name", "property_type_name"], ["property_type_name"]],
    ).round(0)

    # HOA fee: Condos/Townhouses impute via group median; SFH/Multi-Family default to 0 if unknown
    hoa_required_mask = df["property_type_name"].isin(["Condo", "Townhouse"])
    hoa_medians = df.groupby(["neighborhood_name", "property_type_name"])["hoa_fee"].transform("median")
    df.loc[hoa_required_mask & df["hoa_fee"].isna(), "hoa_fee"] = hoa_medians[
        hoa_required_mask & df["hoa_fee"].isna()
    ]
    df["hoa_fee"] = df["hoa_fee"].fillna(0.0).round(0)

    # Estimated monthly rent: impute via neighborhood-type rent-per-sqft ratio * sqft
    valid_rent = df["estimated_monthly_rent"].notna() & (df["estimated_monthly_rent"] > 0)
    df["_rent_ppsf"] = np.where(valid_rent, df["estimated_monthly_rent"] / df["sqft"], np.nan)
    grp_rent_ppsf = df.groupby(["neighborhood_name", "property_type_name"])["_rent_ppsf"].transform("median")
    grp_rent_ppsf = grp_rent_ppsf.fillna(df.groupby("neighborhood_name")["_rent_ppsf"].transform("median"))
    grp_rent_ppsf = grp_rent_ppsf.fillna(df["_rent_ppsf"].median())
    rent_missing_mask = df["estimated_monthly_rent"].isna() | (df["estimated_monthly_rent"] <= 0)
    df.loc[rent_missing_mask, "estimated_monthly_rent"] = (
        (df.loc[rent_missing_mask, "sqft"] * grp_rent_ppsf[rent_missing_mask] / RENT_ROUND_STEP).round(0)
        * RENT_ROUND_STEP
    )
    df = df.drop(columns=["_rent_ppsf"])

    # Sold listings: backfill close_date and sale_price if missing
    sold_mask = df["listing_status"] == "Sold"
    missing_close = sold_mask & df["close_date"].isna()
    df.loc[missing_close, "close_date"] = df.loc[missing_close, "list_date"] + pd.to_timedelta(
        df.loc[missing_close, "days_on_market"], unit="D"
    )
    missing_sale_price = sold_mask & (df["sale_price"].isna() | (df["sale_price"] <= 0))
    df.loc[missing_sale_price, "sale_price"] = (
        (df.loc[missing_sale_price, "list_price"] * 0.985 / PRICE_ROUND_STEP).round(0) * PRICE_ROUND_STEP
    )
    df.loc[~sold_mask, "close_date"] = pd.NaT
    df.loc[~sold_mask, "sale_price"] = np.nan

    missing_after = {col: int(df[col].isna().sum()) for col in impute_cols}
    audit["missing_values_before_imputation"] = missing_before
    audit["missing_values_after_imputation"] = missing_after
    audit["total_missing_fields_resolved"] = int(sum(missing_before.values()) - sum(missing_after.values()))
    audit["rows_with_imputations"] = int(df["is_imputed"].sum())

    # 8. Core Valuation Features
    df["property_age"] = (2026 - df["year_built"]).clip(lower=0).astype("int64")
    df["effective_price"] = np.where(sold_mask, df["sale_price"], df["list_price"]).astype(float)
    df["price_per_sqft_raw"] = (df["effective_price"] / df["sqft"]).round(2)
    df["sale_to_list_ratio"] = np.where(
        sold_mask, (df["sale_price"] / df["list_price"]).round(4), np.nan
    )

    # 9. Cohort Outlier Detection (Tukey IQR + Modified Z-Score) & Winsorized Normalization
    df["price_per_sqft_normalized"] = df["price_per_sqft_raw"].copy()
    df["ppsf_mod_zscore"] = 0.0
    df["is_outlier"] = 0
    df["outlier_reason"] = "Normal"

    # Use (neighborhood, property_type) cohort when >= 12 rows, else fallback to property_type
    cohort_sizes = df.groupby(["neighborhood_name", "property_type_name"])["listing_id"].transform("count")
    df["_cohort_key"] = np.where(
        cohort_sizes >= 12,
        df["neighborhood_name"] + " | " + df["property_type_name"],
        df["property_type_name"],
    )

    for _, grp_idx in df.groupby("_cohort_key").groups.items():
        vals = df.loc[grp_idx, "price_per_sqft_raw"]
        q1 = float(vals.quantile(0.25))
        q3 = float(vals.quantile(0.75))
        iqr = max(q3 - q1, 1.0)
        iqr_low = max(MIN_VALID_PPSF, q1 - IQR_MULTIPLIER * iqr)
        iqr_high = q3 + IQR_MULTIPLIER * iqr

        med = float(vals.median())
        mad = float((vals - med).abs().median())
        if mad < 1e-6:
            mad = max(float(vals.std()) * 0.6745, 1.0)

        mod_z = 0.6745 * (vals - med) / mad
        z_low = max(MIN_VALID_PPSF, med - (MODIFIED_Z_THRESHOLD * mad / 0.6745))
        z_high = med + (MODIFIED_Z_THRESHOLD * mad / 0.6745)

        # Combine fences: preserve normal interior, winsorize statistical outliers
        lower_cap = max(iqr_low, z_low) if iqr_low < z_low else iqr_low
        upper_cap = min(iqr_high, z_high) if iqr_high > z_high else iqr_high

        high_mask = (vals > iqr_high) | (mod_z > MODIFIED_Z_THRESHOLD)
        low_mask = (vals < iqr_low) | (mod_z < -MODIFIED_Z_THRESHOLD)
        out_mask = high_mask | low_mask

        normalized = vals.clip(lower=lower_cap, upper=upper_cap).round(2)

        df.loc[grp_idx, "ppsf_mod_zscore"] = mod_z.round(3)
        df.loc[grp_idx, "price_per_sqft_normalized"] = normalized
        df.loc[grp_idx, "is_outlier"] = out_mask.astype("int64")
        df.loc[vals.index[high_mask], "outlier_reason"] = "High PPSF Anomaly"
        df.loc[vals.index[low_mask], "outlier_reason"] = "Low PPSF Anomaly"

    df = df.drop(columns=["_cohort_key"])

    df["price_normalized"] = (df["price_per_sqft_normalized"] * df["sqft"]).round(2)
    df["log_price_normalized"] = np.log(df["price_normalized"]).round(6)

    # 10. Investment Yield & Cap Rate Metrics (based on normalized asset pricing)
    annual_gross_rent = df["estimated_monthly_rent"] * 12.0
    df["gross_rental_yield_pct"] = ((annual_gross_rent / df["price_normalized"]) * 100.0).round(2)

    effective_gross_income = annual_gross_rent * (1.0 - VACANCY_RATE)
    operating_expenses = (
        annual_gross_rent * (EXPENSE_RATIO_DEFAULT - 0.14)
        + df["price_normalized"] * ANNUAL_PROPERTY_TAX_RATE
        + df["hoa_fee"] * 12.0
    )
    noi = np.maximum(effective_gross_income - operating_expenses, 0.0)
    df["net_cap_rate_pct"] = ((noi / df["price_normalized"]) * 100.0).round(2)

    # Date keys & canonical ISO string dates
    df["year_month"] = df["list_date"].dt.strftime("%Y-%m")
    df["list_date_key"] = df["list_date"].dt.strftime("%Y%m%d").astype("int64")
    df["close_date_key"] = np.where(
        df["close_date"].notna(),
        df["close_date"].dt.strftime("%Y%m%d"),
        np.nan,
    )
    df["list_date"] = df["list_date"].dt.strftime("%Y-%m-%d")
    df["close_date"] = np.where(
        df["close_date"].notna(),
        pd.to_datetime(df["close_date"]).dt.strftime("%Y-%m-%d"),
        None,
    )

    # Audit outlier normalization impact
    raw_ppsf = df["price_per_sqft_raw"]
    norm_ppsf = df["price_per_sqft_normalized"]
    audit["clean_records_loaded"] = int(len(df))
    audit["outliers_detected_and_normalized"] = int(df["is_outlier"].sum())
    audit["outlier_breakdown"] = {
        k: int(v) for k, v in df["outlier_reason"].value_counts().to_dict().items()
    }
    audit["ppsf_stats_before_normalization"] = {
        "mean": round(float(raw_ppsf.mean()), 2),
        "std": round(float(raw_ppsf.std()), 2),
        "skew": round(float(raw_ppsf.skew()), 3),
        "min": round(float(raw_ppsf.min()), 2),
        "max": round(float(raw_ppsf.max()), 2),
    }
    audit["ppsf_stats_after_normalization"] = {
        "mean": round(float(norm_ppsf.mean()), 2),
        "std": round(float(norm_ppsf.std()), 2),
        "skew": round(float(norm_ppsf.skew()), 3),
        "min": round(float(norm_ppsf.min()), 2),
        "max": round(float(norm_ppsf.max()), 2),
    }
    return df, audit


def _build_dimensions(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # dim_neighborhood
    nb_names = sorted(df["neighborhood_name"].unique())
    nb_rows = []
    for idx, name in enumerate(nb_names, start=1):
        cfg = NEIGHBORHOODS.get(name, {})
        base_ppsf = cfg.get("base_ppsf", 300.0)
        tier = "Luxury Core" if base_ppsf >= 380 else ("Growth Core" if base_ppsf >= 285 else "Value & Yield")
        nb_rows.append(
            {
                "neighborhood_id": idx,
                "neighborhood_name": name,
                "region": cfg.get("region", "Other"),
                "submarket_tier": tier,
            }
        )
    dim_nb = pd.DataFrame(nb_rows)

    # dim_property_type
    pt_names = sorted(df["property_type_name"].unique())
    pt_rows = []
    for idx, name in enumerate(pt_names, start=1):
        grp = "Multifamily Investment" if name == "Multi-Family" else ("Attached" if name in ("Condo", "Townhouse") else "Detached")
        pt_rows.append(
            {
                "property_type_id": idx,
                "property_type_name": name,
                "category_group": grp,
            }
        )
    dim_pt = pd.DataFrame(pt_rows)

    # dim_date covering all list_date & close_date values
    all_dates = pd.concat(
        [pd.to_datetime(df["list_date"]), pd.to_datetime(df["close_date"].dropna())]
    ).dropna().drop_duplicates().sort_values()
    dim_date = pd.DataFrame(
        {
            "date_key": all_dates.dt.strftime("%Y%m%d").astype("int64"),
            "full_date": all_dates.dt.strftime("%Y-%m-%d"),
            "year": all_dates.dt.year.astype("int64"),
            "quarter": all_dates.dt.quarter.astype("int64"),
            "month": all_dates.dt.month.astype("int64"),
            "month_name": all_dates.dt.strftime("%b"),
            "year_month": all_dates.dt.strftime("%Y-%m"),
            "is_peak_season": all_dates.dt.month.isin([4, 5, 6, 7, 8]).astype("int64"),
        }
    ).reset_index(drop=True)

    # Map dimension foreign keys back onto clean_listings
    nb_map = dict(zip(dim_nb["neighborhood_name"], dim_nb["neighborhood_id"]))
    pt_map = dict(zip(dim_pt["property_type_name"], dim_pt["property_type_id"]))
    enriched = df.copy()
    enriched["neighborhood_id"] = enriched["neighborhood_name"].map(nb_map).astype("int64")
    enriched["property_type_id"] = enriched["property_type_name"].map(pt_map).astype("int64")

    return enriched, dim_nb, dim_pt, dim_date


def run_etl(raw_csv_path: Path = RAW_CSV_PATH, db_path: Path = DB_PATH) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run full SQL staging -> Python Pandas cleaning -> SQLite Warehouse load."""
    conn = stage_raw_to_sqlite(raw_csv_path, db_path)
    try:
        # Extract from SQL staging table into Pandas
        raw_from_sql = pd.read_sql_query("SELECT * FROM raw_listings", conn)
        clean_df, audit = clean_and_preprocess(raw_from_sql)
        enriched_df, dim_nb, dim_pt, dim_date = _build_dimensions(clean_df)

        # Load Star Schema tables
        dim_nb.to_sql("dim_neighborhood", conn, if_exists="append", index=False)
        dim_pt.to_sql("dim_property_type", conn, if_exists="append", index=False)
        dim_date.to_sql("dim_date", conn, if_exists="append", index=False)

        fact_cols = [
            "listing_id",
            "address",
            "neighborhood_id",
            "neighborhood_name",
            "region",
            "property_type_id",
            "property_type_name",
            "listing_status",
            "list_date",
            "list_date_key",
            "close_date",
            "close_date_key",
            "year_month",
            "days_on_market",
            "sqft",
            "bedrooms",
            "bathrooms",
            "lot_size_sqft",
            "year_built",
            "property_age",
            "condition_score",
            "garage_spaces",
            "hoa_fee",
            "list_price",
            "sale_price",
            "effective_price",
            "price_per_sqft_raw",
            "price_per_sqft_normalized",
            "price_normalized",
            "log_price_normalized",
            "ppsf_mod_zscore",
            "sale_to_list_ratio",
            "estimated_monthly_rent",
            "gross_rental_yield_pct",
            "net_cap_rate_pct",
            "is_imputed",
            "imputed_fields_count",
            "is_outlier",
            "outlier_reason",
        ]
        fact_df = enriched_df[fact_cols].copy()
        fact_df.to_sql("clean_listings", conn, if_exists="append", index=False)

        # Apply analytical SQL views
        views_sql = (SQL_DIR / "02_data_cleaning_and_views.sql").read_text(encoding="utf-8")
        conn.executescript(views_sql)

        # Verify SQL raw audit view matches expectations
        sql_raw_audit = pd.read_sql_query("SELECT * FROM vw_raw_data_audit", conn).to_dict(orient="records")[0]
        audit["sql_raw_staging_audit"] = sql_raw_audit
        conn.commit()
    finally:
        conn.close()

    # Export processed & warehouse CSVs for Power BI and downstream analytics
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    fact_df.to_csv(PROCESSED_DATA_DIR / "clean_listings.csv", index=False)
    fact_df.to_csv(WAREHOUSE_DIR / "fact_listings.csv", index=False)
    dim_nb.to_csv(WAREHOUSE_DIR / "dim_neighborhood.csv", index=False)
    dim_pt.to_csv(WAREHOUSE_DIR / "dim_property_type.csv", index=False)
    dim_date.to_csv(WAREHOUSE_DIR / "dim_date.csv", index=False)

    (REPORTS_DIR / "data_quality_report.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    _write_quality_markdown(audit, REPORTS_DIR / "data_quality_report.md")

    return fact_df, audit


def _write_quality_markdown(audit: dict[str, Any], path: Path) -> None:
    before = audit["ppsf_stats_before_normalization"]
    after = audit["ppsf_stats_after_normalization"]
    lines = [
        "# Data Quality & Preprocessing Audit Report",
        "",
        "## Pipeline Record Counts",
        f"- **Raw records extracted (SQL staging):** {audit['raw_records_extracted']:,}",
        f"- **Duplicate MLS rows removed:** {audit['duplicates_removed']:,}",
        f"- **Unrecoverable invalid records dropped:** {audit['invalid_price_or_core_dropped']:,}",
        f"- **Physical anomalies repaired via imputation:** {audit['physical_anomalies_repaired']:,}",
        f"- **Clean analytical records loaded:** {audit['clean_records_loaded']:,}",
        "",
        "## Missing Value Resolution",
        f"- **Rows containing imputed fields:** {audit['rows_with_imputations']:,}",
        f"- **Total missing fields resolved:** {audit['total_missing_fields_resolved']:,}",
        "",
        "| Column | Missing Before | Missing After |",
        "|---|---:|---:|",
    ]
    for col, count in audit["missing_values_before_imputation"].items():
        lines.append(f"| `{col}` | {count} | {audit['missing_values_after_imputation'][col]} |")

    lines.extend(
        [
            "",
            "## Outlier Normalization Impact (Price per SqFt)",
            f"- **Statistical outliers flagged & normalized:** {audit['outliers_detected_and_normalized']:,}",
            "",
            "| Metric | Raw (Before) | Normalized (After) |",
            "|---|---:|---:|",
            f"| Mean ({CURRENCY_SYMBOL}/sqft) | {CURRENCY_SYMBOL}{before['mean']:,.2f} | {CURRENCY_SYMBOL}{after['mean']:,.2f} |",
            f"| Std Dev ({CURRENCY_SYMBOL}/sqft) | {CURRENCY_SYMBOL}{before['std']:,.2f} | {CURRENCY_SYMBOL}{after['std']:,.2f} |",
            f"| Skewness | {before['skew']:.3f} | {after['skew']:.3f} |",
            f"| Min ({CURRENCY_SYMBOL}/sqft) | {CURRENCY_SYMBOL}{before['min']:,.2f} | {CURRENCY_SYMBOL}{after['min']:,.2f} |",
            f"| Max ({CURRENCY_SYMBOL}/sqft) | {CURRENCY_SYMBOL}{before['max']:,.2f} | {CURRENCY_SYMBOL}{after['max']:,.2f} |",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    clean_df, summary = run_etl()
    print(f"ETL complete: {len(clean_df):,} clean records loaded into {DB_PATH}")
    print(json.dumps(summary, indent=2))
