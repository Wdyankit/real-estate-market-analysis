"""Automated Comparative Market Analysis (CMA) & Investment Yield Engine.

1. Trains a Ridge-regularized Hedonic Valuation Model on outlier-normalized closed
   sales (with 5-fold cross-validation and raw-vs-normalized accuracy comparison).
2. Runs automated comparable sales matching (Comps) for active inventory.
3. Computes blended valuation discounts, cap rates, price-to-rent ratios, and
   composite opportunity scores to rank undervalued submarkets and listings.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config.settings import (
    ANNUAL_PROPERTY_TAX_RATE,
    CMA_BED_TOLERANCE,
    CMA_LOOKBACK_DAYS,
    CMA_MAX_COMPS,
    CMA_MIN_COMPS,
    CMA_SQFT_TOLERANCE,
    DB_PATH,
    EXPENSE_RATIO_DEFAULT,
    REPORTS_DIR,
    SQL_DIR,
    VACANCY_RATE,
    WAREHOUSE_DIR,
)

NUMERIC_FEATURES = [
    "log_sqft",
    "bedrooms",
    "bathrooms",
    "property_age",
    "condition_score",
    "garage_spaces",
    "hoa_fee",
    "log_lot",
    "years_since_start",
]


def _build_feature_matrix(
    df: pd.DataFrame,
    nb_categories: list[str],
    pt_categories: list[str],
    feature_means: np.ndarray | None = None,
    feature_stds: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    base_date = pd.Timestamp("2024-01-01")
    list_dt = pd.to_datetime(df["list_date"])

    work = pd.DataFrame(index=df.index)
    work["log_sqft"] = np.log(df["sqft"].astype(float))
    work["bedrooms"] = df["bedrooms"].astype(float)
    work["bathrooms"] = df["bathrooms"].astype(float)
    work["property_age"] = df["property_age"].astype(float)
    work["condition_score"] = df["condition_score"].astype(float)
    work["garage_spaces"] = df["garage_spaces"].astype(float)
    work["hoa_fee"] = df["hoa_fee"].astype(float)
    work["log_lot"] = np.log1p(df["lot_size_sqft"].astype(float))
    work["years_since_start"] = (list_dt - base_date).dt.days.astype(float) / 365.25

    for nb in nb_categories[1:]:
        work[f"nb_{nb}"] = (df["neighborhood_name"] == nb).astype(float)
    for pt in pt_categories[1:]:
        work[f"pt_{pt}"] = (df["property_type_name"] == pt).astype(float)

    raw_x = work.to_numpy(dtype=float)
    if feature_means is None or feature_stds is None:
        feature_means = raw_x.mean(axis=0)
        feature_stds = np.where(raw_x.std(axis=0) < 1e-8, 1.0, raw_x.std(axis=0))

    x_scaled = (raw_x - feature_means) / feature_stds
    x_design = np.column_stack([np.ones(len(x_scaled)), x_scaled])
    return x_design, feature_means, feature_stds


def _fit_ridge(x: np.ndarray, y: np.ndarray, alpha: float = 2.0) -> np.ndarray:
    penalty = np.eye(x.shape[1]) * alpha
    penalty[0, 0] = 0.0  # Do not regularize intercept
    return np.linalg.solve(x.T @ x + penalty, x.T @ y)


def _eval_regression_metrics(y_true_price: np.ndarray, y_pred_price: np.ndarray) -> dict[str, float]:
    residuals = y_true_price - y_pred_price
    ss_res = float(np.sum(residuals ** 2))
    ss_tot = float(np.sum((y_true_price - np.mean(y_true_price)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    rmse = float(np.sqrt(np.mean(residuals ** 2)))
    mae = float(np.mean(np.abs(residuals)))
    mape = float(np.mean(np.abs(residuals) / np.maximum(y_true_price, 1.0)) * 100.0)
    return {
        "r2": round(r2, 4),
        "rmse": round(rmse, 2),
        "mae": round(mae, 2),
        "mape_pct": round(mape, 2),
    }


def train_hedonic_model(sold_df: pd.DataFrame) -> dict[str, Any]:
    """Train 5-fold cross-validated Ridge hedonic model on clean vs raw sales."""
    clean_sold = sold_df.loc[sold_df["is_outlier"] == 0].copy().reset_index(drop=True)
    nb_categories = sorted(clean_sold["neighborhood_name"].unique().tolist())
    pt_categories = sorted(clean_sold["property_type_name"].unique().tolist())

    # 5-fold cross-validation on normalized clean records
    rng = np.random.default_rng(42)
    perm = rng.permutation(len(clean_sold))
    folds = np.array_split(perm, 5)

    cv_actual_clean: list[np.ndarray] = []
    cv_pred_clean: list[np.ndarray] = []

    for val_idx in folds:
        train_idx = np.setdiff1d(perm, val_idx)
        train_sub = clean_sold.iloc[train_idx]
        val_sub = clean_sold.iloc[val_idx]

        x_tr, means, stds = _build_feature_matrix(train_sub, nb_categories, pt_categories)
        y_tr = train_sub["log_price_normalized"].to_numpy(dtype=float)
        beta = _fit_ridge(x_tr, y_tr, alpha=2.0)

        # Duan smearing factor for unbiased log->dollar inverse transform
        train_resid = y_tr - (x_tr @ beta)
        smearing = float(np.mean(np.exp(train_resid)))

        x_val, _, _ = _build_feature_matrix(val_sub, nb_categories, pt_categories, means, stds)
        pred_val_price = np.exp(x_val @ beta) * smearing

        cv_actual_clean.append(val_sub["price_normalized"].to_numpy(dtype=float))
        cv_pred_clean.append(pred_val_price)

    clean_cv_metrics = _eval_regression_metrics(
        np.concatenate(cv_actual_clean), np.concatenate(cv_pred_clean)
    )

    # Benchmark against un-normalized raw sold records (including outliers) to quantify preprocessing lift
    raw_sold = sold_df.copy().reset_index(drop=True)
    perm_raw = rng.permutation(len(raw_sold))
    raw_folds = np.array_split(perm_raw, 5)
    cv_actual_raw: list[np.ndarray] = []
    cv_pred_raw: list[np.ndarray] = []
    for val_idx in raw_folds:
        train_idx = np.setdiff1d(perm_raw, val_idx)
        x_tr_r, m_r, s_r = _build_feature_matrix(raw_sold.iloc[train_idx], nb_categories, pt_categories)
        y_tr_r = np.log(raw_sold.iloc[train_idx]["effective_price"].to_numpy(dtype=float))
        beta_r = _fit_ridge(x_tr_r, y_tr_r, alpha=2.0)
        smear_r = float(np.mean(np.exp(y_tr_r - (x_tr_r @ beta_r))))
        x_val_r, _, _ = _build_feature_matrix(raw_sold.iloc[val_idx], nb_categories, pt_categories, m_r, s_r)
        cv_actual_raw.append(raw_sold.iloc[val_idx]["effective_price"].to_numpy(dtype=float))
        cv_pred_raw.append(np.exp(x_val_r @ beta_r) * smear_r)

    raw_cv_metrics = _eval_regression_metrics(
        np.concatenate(cv_actual_raw), np.concatenate(cv_pred_raw)
    )

    # Fit final production model on all clean non-outlier sold comps
    x_full, means_full, stds_full = _build_feature_matrix(clean_sold, nb_categories, pt_categories)
    y_full = clean_sold["log_price_normalized"].to_numpy(dtype=float)
    beta_full = _fit_ridge(x_full, y_full, alpha=2.0)
    smearing_full = float(np.mean(np.exp(y_full - (x_full @ beta_full))))

    return {
        "nb_categories": nb_categories,
        "pt_categories": pt_categories,
        "feature_means": means_full,
        "feature_stds": stds_full,
        "beta": beta_full,
        "smearing": smearing_full,
        "training_sample_count": int(len(clean_sold)),
        "clean_cv_metrics": clean_cv_metrics,
        "raw_cv_metrics": raw_cv_metrics,
    }


def predict_hedonic_fair_value(df: pd.DataFrame, model: dict[str, Any]) -> np.ndarray:
    x, _, _ = _build_feature_matrix(
        df,
        model["nb_categories"],
        model["pt_categories"],
        model["feature_means"],
        model["feature_stds"],
    )
    return np.round(np.exp(x @ model["beta"]) * model["smearing"], 2)


def _select_comparable_sales(
    target: pd.Series,
    sold_pool: pd.DataFrame,
) -> pd.DataFrame:
    target_sqft = float(target["sqft"])
    target_beds = int(target["bedrooms"])
    target_date = pd.Timestamp(target["list_date"])

    # Tier 1: Same neighborhood, same property type, tight sqft/bed/recency window
    tier1 = sold_pool[
        (sold_pool["neighborhood_name"] == target["neighborhood_name"])
        & (sold_pool["property_type_name"] == target["property_type_name"])
        & (sold_pool["sqft"].between(target_sqft * (1 - CMA_SQFT_TOLERANCE), target_sqft * (1 + CMA_SQFT_TOLERANCE)))
        & ((sold_pool["bedrooms"] - target_beds).abs() <= CMA_BED_TOLERANCE)
        & ((target_date - sold_pool["_close_dt"]).abs().dt.days <= CMA_LOOKBACK_DAYS)
    ]

    if len(tier1) >= CMA_MIN_COMPS:
        candidates = tier1.copy()
    else:
        # Tier 2: Relax recency & bed filter within same neighborhood + property type
        tier2 = sold_pool[
            (sold_pool["neighborhood_name"] == target["neighborhood_name"])
            & (sold_pool["property_type_name"] == target["property_type_name"])
        ]
        if len(tier2) >= CMA_MIN_COMPS:
            candidates = tier2.copy()
        else:
            # Tier 3: Fallback to any property type in same neighborhood
            candidates = sold_pool[sold_pool["neighborhood_name"] == target["neighborhood_name"]].copy()

    if candidates.empty:
        candidates = sold_pool.copy()

    sqft_diff = (candidates["sqft"] - target_sqft).abs() / max(target_sqft, 1.0)
    bed_diff = (candidates["bedrooms"] - target_beds).abs()
    bath_diff = (candidates["bathrooms"] - float(target["bathrooms"])).abs()
    cond_diff = (candidates["condition_score"] - float(target["condition_score"])).abs()
    days_apart = (target_date - candidates["_close_dt"]).abs().dt.days

    candidates["_similarity_dist"] = (
        2.5 * sqft_diff + 0.35 * bed_diff + 0.30 * bath_diff + 0.25 * cond_diff + 0.0018 * days_apart
    )
    candidates["_weight"] = 1.0 / (0.05 + candidates["_similarity_dist"])
    return candidates.nsmallest(CMA_MAX_COMPS, "_similarity_dist")


def run_cma_workflow(db_path: Path = DB_PATH) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Execute automated hedonic valuation, comp matching, and submarket ranking."""
    conn = sqlite3.connect(db_path)
    try:
        clean_df = pd.read_sql_query("SELECT * FROM clean_listings", conn)
        dim_nb = pd.read_sql_query("SELECT * FROM dim_neighborhood", conn)
    finally:
        conn.close()

    sold_df = clean_df.loc[clean_df["listing_status"] == "Sold"].copy()
    active_df = clean_df.loc[clean_df["listing_status"] == "Active"].copy().reset_index(drop=True)

    # 1. Train Hedonic Valuation Model
    hedonic_model = train_hedonic_model(sold_df)
    active_df["hedonic_fair_value"] = predict_hedonic_fair_value(active_df, hedonic_model)

    # 2. Compute Submarket YoY PPSF Appreciation from Sold History
    sold_clean = sold_df.loc[sold_df["is_outlier"] == 0].copy()
    sold_clean["_close_dt"] = pd.to_datetime(sold_clean["close_date"])
    recent_cutoff = sold_clean["_close_dt"].max() - pd.Timedelta(days=365)
    nb_yoy_map: dict[str, float] = {}
    for nb, grp in sold_clean.groupby("neighborhood_name"):
        recent_med = grp.loc[grp["_close_dt"] > recent_cutoff, "price_per_sqft_normalized"].median()
        prior_med = grp.loc[grp["_close_dt"] <= recent_cutoff, "price_per_sqft_normalized"].median()
        if pd.notna(recent_med) and pd.notna(prior_med) and prior_med > 0:
            nb_yoy_map[nb] = round(((recent_med - prior_med) / prior_med) * 100.0, 2)
        else:
            nb_yoy_map[nb] = 5.0

    # 3. Automated Comparable Matching & Yield Calculation per Active Listing
    cma_rows: list[dict[str, Any]] = []
    comp_detail_map: dict[str, list[dict[str, Any]]] = {}

    for _, row in active_df.iterrows():
        comps = _select_comparable_sales(row, sold_clean)
        weights = comps["_weight"].to_numpy(dtype=float)
        comp_ppsf = comps["price_per_sqft_normalized"].to_numpy(dtype=float)
        weighted_comp_ppsf = float(np.sum(weights * comp_ppsf) / np.sum(weights))

        cma_comp_value = round(weighted_comp_ppsf * float(row["sqft"]), 2)
        hedonic_value = float(row["hedonic_fair_value"])
        blended_fair_value = round(0.55 * cma_comp_value + 0.45 * hedonic_value, 2)

        is_anomaly = int(row["is_outlier"]) == 1
        actual_list_price = float(row["list_price"])
        eval_price = float(row["price_normalized"]) if is_anomaly else actual_list_price
        disc_comps = ((cma_comp_value - eval_price) / max(cma_comp_value, 1.0)) * 100.0
        disc_model = ((hedonic_value - eval_price) / max(hedonic_value, 1.0)) * 100.0
        disc_blended = ((blended_fair_value - eval_price) / max(blended_fair_value, 1.0)) * 100.0
        equity_upside = round(blended_fair_value - eval_price, 2)

        annual_rent = float(row["estimated_monthly_rent"]) * 12.0
        gross_yield = (annual_rent / max(eval_price, 1.0)) * 100.0
        eff_gross = annual_rent * (1.0 - VACANCY_RATE)
        opex = (
            annual_rent * (EXPENSE_RATIO_DEFAULT - 0.14)
            + eval_price * ANNUAL_PROPERTY_TAX_RATE
            + float(row["hoa_fee"]) * 12.0
        )
        net_cap = (max(eff_gross - opex, 0.0) / max(eval_price, 1.0)) * 100.0
        price_to_rent = eval_price / max(annual_rent, 1.0)

        yoy_momentum = nb_yoy_map.get(str(row["neighborhood_name"]), 5.0)
        disc_norm = float(np.clip((disc_blended + 10.0) / 35.0, 0.0, 1.0)) * 100.0
        cap_norm = float(np.clip((net_cap - 2.0) / 5.5, 0.0, 1.0)) * 100.0
        mom_norm = float(np.clip(yoy_momentum / 12.0, 0.0, 1.0)) * 100.0
        opp_score = 0.0 if is_anomaly else round(0.50 * disc_norm + 0.35 * cap_norm + 0.15 * mom_norm, 1)

        if is_anomaly:
            deal_tier = "Anomaly (Verify Price)"
        elif disc_blended >= 10.0 and opp_score >= 65.0:
            deal_tier = "Strong Buy (Undervalued)"
        elif disc_blended >= 4.0 or opp_score >= 56.0:
            deal_tier = "Value Opportunity"
        elif disc_blended >= -5.0:
            deal_tier = "Fair Market"
        else:
            deal_tier = "Overpriced"

        lid = str(row["listing_id"])
        cma_rows.append(
            {
                "listing_id": lid,
                "neighborhood_name": row["neighborhood_name"],
                "property_type_name": row["property_type_name"],
                "list_price": round(eval_price, 2),
                "sqft": float(row["sqft"]),
                "price_per_sqft": round(eval_price / float(row["sqft"]), 2),
                "comp_count": int(len(comps)),
                "comp_listing_ids": ", ".join(comps["listing_id"].astype(str).tolist()),
                "comp_avg_ppsf": round(weighted_comp_ppsf, 2),
                "cma_comp_value": cma_comp_value,
                "hedonic_fair_value": round(hedonic_value, 2),
                "blended_fair_value": blended_fair_value,
                "discount_vs_comps_pct": round(disc_comps, 2),
                "discount_vs_model_pct": round(disc_model, 2),
                "blended_discount_pct": round(disc_blended, 2),
                "potential_equity_upside": equity_upside,
                "estimated_monthly_rent": float(row["estimated_monthly_rent"]),
                "estimated_gross_yield_pct": round(gross_yield, 2),
                "estimated_net_cap_rate_pct": round(net_cap, 2),
                "price_to_rent_ratio": round(price_to_rent, 2),
                "opportunity_score": opp_score,
                "deal_tier": deal_tier,
            }
        )

        comp_detail_map[lid] = [
            {
                "comp_id": str(c["listing_id"]),
                "address": str(c["address"]),
                "close_date": str(c["close_date"]),
                "sqft": int(c["sqft"]),
                "bedrooms": int(c["bedrooms"]),
                "sale_price": round(float(c["price_normalized"]), 0),
                "ppsf": round(float(c["price_per_sqft_normalized"]), 2),
            }
            for _, c in comps.iterrows()
        ]

    cma_df = pd.DataFrame(cma_rows).sort_values("opportunity_score", ascending=False).reset_index(drop=True)

    # 4. Aggregate Submarket Investment Summary & Quadrants
    submarket_rows: list[dict[str, Any]] = []
    for _, nb_row in dim_nb.iterrows():
        nb_id = int(nb_row["neighborhood_id"])
        nb_name = str(nb_row["neighborhood_name"])
        nb_all = clean_df[clean_df["neighborhood_name"] == nb_name]
        nb_sold = nb_all[(nb_all["listing_status"] == "Sold") & (nb_all["is_outlier"] == 0)]
        nb_active = nb_all[nb_all["listing_status"] == "Active"]
        nb_cma = cma_df[
            (cma_df["neighborhood_name"] == nb_name)
            & (cma_df["deal_tier"] != "Anomaly (Verify Price)")
        ]

        avg_cap = float(nb_cma["estimated_net_cap_rate_pct"].mean()) if not nb_cma.empty else float(nb_all["net_cap_rate_pct"].mean())
        avg_gross = float(nb_cma["estimated_gross_yield_pct"].mean()) if not nb_cma.empty else float(nb_all["gross_rental_yield_pct"].mean())
        avg_disc = float(nb_cma["blended_discount_pct"].mean()) if not nb_cma.empty else 0.0
        undervalued_cnt = int((nb_cma["blended_discount_pct"] >= 5.0).sum()) if not nb_cma.empty else 0
        yoy = nb_yoy_map.get(nb_name, 5.0)

        yield_score = round(
            float(np.clip((avg_cap - 2.0) / 5.0, 0.0, 1.0)) * 45.0
            + float(np.clip((avg_disc + 6.0) / 20.0, 0.0, 1.0)) * 35.0
            + float(np.clip(yoy / 12.0, 0.0, 1.0)) * 20.0,
            1,
        )

        submarket_rows.append(
            {
                "neighborhood_id": nb_id,
                "neighborhood_name": nb_name,
                "region": str(nb_row["region"]),
                "total_listings": int(len(nb_all)),
                "sold_count": int(len(nb_sold)),
                "active_count": int(len(nb_active)),
                "closed_sales_volume": round(float(nb_sold["price_normalized"].sum()), 2),
                "median_sold_price": round(float(nb_sold["price_normalized"].median()), 2) if not nb_sold.empty else 0.0,
                "median_sold_ppsf": round(float(nb_sold["price_per_sqft_normalized"].median()), 2) if not nb_sold.empty else 0.0,
                "avg_active_ppsf": round(float(nb_active["price_per_sqft_normalized"].mean()), 2) if not nb_active.empty else 0.0,
                "avg_days_on_market": round(float(nb_all["days_on_market"].mean()), 1),
                "avg_sale_to_list_ratio": round(float(nb_sold["sale_to_list_ratio"].mean()), 4) if not nb_sold.empty else 1.0,
                "yoy_ppsf_growth_pct": round(yoy, 2),
                "avg_gross_yield_pct": round(avg_gross, 2),
                "avg_net_cap_rate_pct": round(avg_cap, 2),
                "avg_cma_discount_pct": round(avg_disc, 2),
                "undervalued_active_count": undervalued_cnt,
                "submarket_yield_score": yield_score,
            }
        )

    submarket_df = pd.DataFrame(submarket_rows)
    cap_med = float(submarket_df["avg_net_cap_rate_pct"].median())
    disc_med = float(submarket_df["avg_cma_discount_pct"].median())

    def _classify_quadrant(r: pd.Series) -> str:
        if r["avg_net_cap_rate_pct"] >= cap_med and r["avg_cma_discount_pct"] >= max(disc_med, 2.0):
            return "High-Yield Undervalued"
        if r["avg_net_cap_rate_pct"] >= cap_med:
            return "High-Yield Core"
        if r["yoy_ppsf_growth_pct"] >= float(submarket_df["yoy_ppsf_growth_pct"].median()):
            return "Appreciation / Premium"
        return "Overheated / Low Yield"

    submarket_df["market_quadrant"] = submarket_df.apply(_classify_quadrant, axis=1)
    submarket_df = submarket_df.sort_values("submarket_yield_score", ascending=False).reset_index(drop=True)

    # Persist CMA results & submarket summary back to SQLite
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("DELETE FROM cma_valuations")
        conn.execute("DELETE FROM submarket_summary")
        cma_df.to_sql("cma_valuations", conn, if_exists="append", index=False)
        submarket_df.to_sql("submarket_summary", conn, if_exists="append", index=False)
        conn.commit()
    finally:
        conn.close()

    # Export warehouse & report files
    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    cma_df.to_csv(WAREHOUSE_DIR / "fact_cma_opportunities.csv", index=False)
    submarket_df.to_csv(WAREHOUSE_DIR / "agg_submarket_trends.csv", index=False)

    # Also export monthly neighborhood trends from SQL view for Power BI
    conn = sqlite3.connect(db_path)
    try:
        monthly_trends = pd.read_sql_query("SELECT * FROM vw_monthly_neighborhood_trends", conn)
    finally:
        conn.close()
    monthly_trends.to_csv(WAREHOUSE_DIR / "agg_monthly_neighborhood_trends.csv", index=False)

    model_summary = {
        "hedonic_training_sold_records": hedonic_model["training_sample_count"],
        "cv_metrics_after_outlier_normalization": hedonic_model["clean_cv_metrics"],
        "cv_metrics_raw_with_outliers": hedonic_model["raw_cv_metrics"],
        "active_listings_evaluated": int(len(cma_df)),
        "strong_buy_count": int((cma_df["deal_tier"] == "Strong Buy (Undervalued)").sum()),
        "value_opportunity_count": int((cma_df["deal_tier"] == "Value Opportunity").sum()),
        "total_identified_equity_upside": round(
            float(
                cma_df.loc[
                    (cma_df["potential_equity_upside"] > 0)
                    & (cma_df["deal_tier"] != "Anomaly (Verify Price)"),
                    "potential_equity_upside",
                ].sum()
            ),
            2,
        ),
        "top_undervalued_submarkets": submarket_df.head(3)[
            ["neighborhood_name", "avg_net_cap_rate_pct", "avg_cma_discount_pct", "submarket_yield_score", "market_quadrant"]
        ].to_dict(orient="records"),
        "comp_detail_map": comp_detail_map,
    }

    (REPORTS_DIR / "cma_model_metrics.json").write_text(json.dumps(model_summary, indent=2), encoding="utf-8")
    _write_cma_summary_markdown(submarket_df, cma_df, model_summary, REPORTS_DIR / "cma_executive_summary.md")
    return cma_df, submarket_df, model_summary


def _write_cma_summary_markdown(
    submarket_df: pd.DataFrame,
    cma_df: pd.DataFrame,
    model_summary: dict[str, Any],
    path: Path,
) -> None:
    clean_m = model_summary["cv_metrics_after_outlier_normalization"]
    raw_m = model_summary["cv_metrics_raw_with_outliers"]
    lines = [
        "# Automated CMA & Submarket Investment Yield Report",
        "",
        "## Hedonic Statistical Model Performance (5-Fold CV)",
        f"- **Training Sample (Clean Sold Comps):** {model_summary['hedonic_training_sold_records']:,} records",
        "",
        "| Modeling Dataset | R² | RMSE (INR) | MAE (INR) | MAPE (%) |",
        "|---|---:|---:|---:|---:|",
        f"| Raw Sold Data (With Outliers) | {raw_m['r2']} | ₹{raw_m['rmse']:,.0f} | ₹{raw_m['mae']:,.0f} | {raw_m['mape_pct']}% |",
        f"| Normalized Clean Sold Data | {clean_m['r2']} | ₹{clean_m['rmse']:,.0f} | ₹{clean_m['mae']:,.0f} | {clean_m['mape_pct']}% |",
        "",
        "## Submarket Yield & Undervaluation Leaderboard",
        "| Neighborhood | Region | Median Sold ₹/SqFt | YoY Growth | Avg Net Cap Rate | Avg CMA Discount | Yield Score | Quadrant |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for _, r in submarket_df.iterrows():
        lines.append(
            f"| {r['neighborhood_name']} | {r['region']} | ₹{r['median_sold_ppsf']:,.2f} | "
            f"{r['yoy_ppsf_growth_pct']:.1f}% | {r['avg_net_cap_rate_pct']:.2f}% | "
            f"{r['avg_cma_discount_pct']:.2f}% | {r['submarket_yield_score']:.1f} | {r['market_quadrant']} |"
        )

    lines.extend(
        [
            "",
            "## Top 10 Undervalued Active Listings (Automated CMA)",
            "| Listing ID | Neighborhood | Type | List Price (INR) | Fair Value (INR) | Discount | Equity Upside (INR) | Net Cap Rate | Score |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, r in cma_df.head(10).iterrows():
        lines.append(
            f"| {r['listing_id']} | {r['neighborhood_name']} | {r['property_type_name']} | "
            f"₹{r['list_price']:,.0f} | ₹{r['blended_fair_value']:,.0f} | {r['blended_discount_pct']:.1f}% | "
            f"₹{r['potential_equity_upside']:,.0f} | {r['estimated_net_cap_rate_pct']:.2f}% | {r['opportunity_score']:.1f} |"
        )
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    cma_out, sub_out, meta = run_cma_workflow()
    print(f"CMA evaluated {len(cma_out)} active listings across {len(sub_out)} submarkets.")
    print("Clean Hedonic CV Metrics:", meta["cv_metrics_after_outlier_normalization"])
    print("Raw Hedonic CV Metrics:", meta["cv_metrics_raw_with_outliers"])
    print("\nTop Submarkets:")
    print(sub_out[["neighborhood_name", "avg_net_cap_rate_pct", "avg_cma_discount_pct", "submarket_yield_score", "market_quadrant"]].to_string(index=False))
