"""Generate realistic raw real estate listing records with intentional real-world data defects.

Produces ~1,350 raw records containing missing values, formatting inconsistencies,
duplicate MLS entries, invalid physical measurements, and statistical price outliers
so the Python (Pandas) + SQL ETL pipeline can clean, impute, and normalize them.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from config.settings import (
    NEIGHBORHOODS,
    PRICE_ROUND_STEP,
    PROPERTY_TYPES,
    RANDOM_SEED,
    RAW_CSV_PATH,
    RAW_RECORD_COUNT,
    RENT_ROUND_STEP,
)

STREET_NAMES = [
    "Oak", "Maple", "Cedar", "Congress", "Lamar", "Barton", "Guadalupe",
    "Riverside", "Burnet", "Manor", "Mueller", "Slaughter", "Bee Cave",
    "Parkway", "Willow", "Magnolia", "Harbor", "Cypress", "Sycamore", "Elm",
]
STREET_SUFFIXES = ["St", "Ave", "Blvd", "Ln", "Dr", "Ct", "Way", "Rd"]
PROPERTY_TYPE_NAMES = list(PROPERTY_TYPES.keys())
PROPERTY_TYPE_WEIGHTS = [0.54, 0.20, 0.18, 0.08]
NEIGHBORHOOD_NAMES = list(NEIGHBORHOODS.keys())
NEIGHBORHOOD_WEIGHTS = [0.09, 0.08, 0.09, 0.12, 0.11, 0.09, 0.12, 0.10, 0.10, 0.10]


def _format_dirty_date(d: date, rng: np.random.Generator) -> str:
    roll = rng.random()
    if roll < 0.04:
        return d.strftime("%m/%d/%Y")
    if roll < 0.07:
        return d.strftime("%Y/%m/%d")
    return d.strftime("%Y-%m-%d")


def _format_dirty_currency(val: float, rng: np.random.Generator) -> str:
    roll = rng.random()
    if roll < 0.06:
        return f"₹{val:,.0f}"
    if roll < 0.10:
        return f"Rs. {val:,.0f}"
    if roll < 0.14:
        return f" ₹{val:,.2f} "
    return f"{round(val, 2)}"


def _generate_clean_base_records(n_base: int, rng: np.random.Generator) -> list[dict]:
    start_date = date(2024, 1, 1)
    end_date = date(2026, 12, 10)
    total_days = (end_date - start_date).days

    records: list[dict] = []
    for idx in range(1, n_base + 1):
        mls_id = f"MLS-{100000 + idx}"
        neighborhood = rng.choice(NEIGHBORHOOD_NAMES, p=NEIGHBORHOOD_WEIGHTS)
        nb_cfg = NEIGHBORHOODS[neighborhood]
        prop_type = rng.choice(PROPERTY_TYPE_NAMES, p=PROPERTY_TYPE_WEIGHTS)
        pt_cfg = PROPERTY_TYPES[prop_type]

        # Listing date with mild spring/summer seasonality
        day_offset = int(rng.integers(0, total_days))
        list_dt = start_date + timedelta(days=day_offset)
        years_since_2024 = (list_dt - start_date).days / 365.25
        seasonal_mult = 1.0 + 0.03 * np.sin(2 * np.pi * (list_dt.timetuple().tm_yday - 80) / 365.0)

        # Listing status distribution based on recency
        days_to_end = (end_date - list_dt).days
        if days_to_end > 90:
            status = rng.choice(["Sold", "Active", "Pending"], p=[0.84, 0.11, 0.05])
        elif days_to_end > 30:
            status = rng.choice(["Sold", "Active", "Pending"], p=[0.55, 0.35, 0.10])
        else:
            status = rng.choice(["Sold", "Active", "Pending"], p=[0.18, 0.68, 0.14])

        # Property physical attributes
        sqft = int(np.clip(rng.normal(pt_cfg["sqft_mean"], pt_cfg["sqft_std"]), 580, 5200))
        min_bed, max_bed = pt_cfg["beds_range"]
        bed_base = min_bed + (sqft - 650) / 700.0
        bedrooms = int(np.clip(round(bed_base + rng.normal(0, 0.5)), min_bed, max_bed))
        bathrooms = round(float(np.clip(bedrooms * 0.72 + rng.normal(0.3, 0.35), 1.0, bedrooms + 1.0)) * 2) / 2.0

        if prop_type == "Condo":
            lot_sqft = 0
        elif prop_type == "Townhouse":
            lot_sqft = int(np.clip(sqft * rng.uniform(1.1, 1.8), 1100, 4200))
        else:
            lot_sqft = int(np.clip(sqft * rng.uniform(2.1, 4.5), 3500, 24000))

        year_built = int(np.clip(rng.normal(1998, 17), 1945, 2026))
        condition_score = int(rng.choice([2, 3, 4, 5], p=[0.10, 0.35, 0.38, 0.17]))
        garage_spaces = 0 if prop_type == "Condo" and rng.random() < 0.35 else int(rng.choice([1, 2, 3], p=[0.30, 0.56, 0.14]))

        if rng.random() < pt_cfg["hoa_prob"]:
            hoa_fee = round(float(np.clip(rng.normal(pt_cfg["hoa_mean"], pt_cfg["hoa_mean"] * 0.25), 2000, 68000)), 0)
        else:
            hoa_fee = 0.0

        # True market price-per-sqft modeling
        age_factor = 1.0 - max(0, (2026 - year_built)) * 0.0022
        condition_factor = 0.88 + condition_score * 0.045
        size_efficiency = 1.0 - ((sqft - 1800) / 18000.0)  # Mild diminishing marginal PPSF
        trend_factor = (1.0 + nb_cfg["appreciation_yoy"]) ** years_since_2024

        true_ppsf = (
            nb_cfg["base_ppsf"]
            * pt_cfg["ppsf_mult"]
            * age_factor
            * condition_factor
            * size_efficiency
            * trend_factor
            * seasonal_mult
            * rng.normal(1.0, 0.045)
        )
        fair_market_value = sqft * true_ppsf

        # Pricing behavior: Active listings in undervalued pockets + random mispriced opportunities
        if status == "Active":
            opp_roll = rng.random()
            if opp_roll < 0.22:
                # Distinctly undervalued opportunity listing (-10% to -24%)
                list_multiplier = rng.uniform(0.76, 0.90)
            else:
                list_multiplier = 1.0 + nb_cfg["undervalued_bias"] * 0.65 + rng.normal(0.01, 0.045)
        else:
            list_multiplier = rng.normal(1.015, 0.03)

        list_price = round(fair_market_value * list_multiplier / PRICE_ROUND_STEP) * PRICE_ROUND_STEP

        dom = int(np.clip(rng.gamma(shape=3.2, scale=nb_cfg["dom_mean"] / 3.2), 3, 180))
        if status == "Sold":
            close_dt = min(end_date, list_dt + timedelta(days=dom))
            sale_to_list = np.clip(rng.normal(0.985, 0.025), 0.89, 1.07)
            sale_price = round(list_price * sale_to_list / PRICE_ROUND_STEP) * PRICE_ROUND_STEP
        else:
            close_dt = None
            sale_price = None

        # Estimated monthly market rent tied to fair value + submarket rental yield
        monthly_rent = round(
            fair_market_value * nb_cfg["rent_yield_factor"] * rng.normal(1.0, 0.05) / RENT_ROUND_STEP
        ) * RENT_ROUND_STEP

        street_num = int(rng.integers(102, 9850))
        address = f"{street_num} {rng.choice(STREET_NAMES)} {rng.choice(STREET_SUFFIXES)}"

        records.append(
            {
                "listing_id": mls_id,
                "address": address,
                "neighborhood": neighborhood,
                "region": nb_cfg["region"],
                "property_type": prop_type,
                "listing_status": status,
                "list_date": list_dt,
                "close_date": close_dt,
                "days_on_market": dom,
                "sqft": sqft,
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "lot_size_sqft": lot_sqft,
                "year_built": year_built,
                "condition_score": condition_score,
                "garage_spaces": garage_spaces,
                "hoa_fee": hoa_fee,
                "list_price": list_price,
                "sale_price": sale_price,
                "estimated_monthly_rent": monthly_rent,
            }
        )
    return records


def generate_dirty_dataset(
    total_target: int = RAW_RECORD_COUNT,
    output_path: Path = RAW_CSV_PATH,
    seed: int = RANDOM_SEED,
) -> Path:
    """Create raw CSV with ~1,350 records including duplicates, nulls, and outliers."""
    rng = np.random.default_rng(seed)
    n_duplicates = 45
    n_base = total_target - n_duplicates
    base_records = _generate_clean_base_records(n_base, rng)

    df = pd.DataFrame(base_records)

    # Inject duplicate MLS rows (some exact, some slight DOM/price drift)
    dup_indices = rng.choice(len(df), size=n_duplicates, replace=False)
    dup_df = df.iloc[dup_indices].copy()
    drift_mask = rng.random(len(dup_df)) < 0.35
    dup_df.loc[drift_mask, "days_on_market"] = dup_df.loc[drift_mask, "days_on_market"] + 5
    df = pd.concat([df, dup_df], ignore_index=True)

    # Inject statistical pricing outliers (fat-finger 8-11x spikes & extreme distressed drops)
    outlier_indices = rng.choice(len(df), size=28, replace=False)
    for pos, idx in enumerate(outlier_indices):
        if pos < 18:
            mult = float(rng.uniform(4.8, 10.5))
        else:
            mult = float(rng.uniform(0.18, 0.32))
        df.at[idx, "list_price"] = round(float(df.at[idx, "list_price"]) * mult, 0)
        if pd.notna(df.at[idx, "sale_price"]):
            df.at[idx, "sale_price"] = round(float(df.at[idx, "sale_price"]) * mult, 0)

    # Inject invalid physical measurements (to be corrected/filtered in ETL)
    invalid_indices = rng.choice(
        [i for i in range(len(df)) if i not in set(outlier_indices)],
        size=12,
        replace=False,
    )
    for pos, idx in enumerate(invalid_indices):
        if pos < 4:
            df.at[idx, "sqft"] = -int(rng.integers(100, 900))
        elif pos < 8:
            df.at[idx, "list_price"] = 0
        elif pos < 10:
            df.at[idx, "year_built"] = 1690
        else:
            df.at[idx, "bedrooms"] = 0

    # Format dirty strings before injecting nulls
    raw_rows: list[dict] = []
    nb_typos = {
        "Downtown Core": ["downtown core", "DOWNTOWN CORE", "Downtown  Core"],
        "Eastside Arts": ["eastside arts", "Eastside-Arts", "Eastside Arts "],
        "Tech Corridor": ["tech corridor", "Tech-Corridor"],
        "Southpark Commons": ["South Park Commons", "southpark commons"],
        "Northgate Village": ["northgate village", "Northgate  Village"],
    }
    pt_aliases = {
        "Single Family": ["SFH", "Single-Family", "single family"],
        "Condo": ["condominium", "CONDO"],
        "Townhouse": ["Townhome", "townhouse"],
        "Multi-Family": ["Multi Family", "Duplex/Multi-Family"],
    }

    for _, row in df.iterrows():
        rec = row.to_dict()

        # Neighborhood casing / typo noise (~7%)
        nb = rec["neighborhood"]
        if nb in nb_typos and rng.random() < 0.08:
            rec["neighborhood"] = str(rng.choice(nb_typos[nb]))

        # Property type alias noise (~6%)
        pt = rec["property_type"]
        if pt in pt_aliases and rng.random() < 0.06:
            rec["property_type"] = str(rng.choice(pt_aliases[pt]))

        # Mixed date formats
        rec["list_date"] = _format_dirty_date(rec["list_date"], rng)
        rec["close_date"] = (
            _format_dirty_date(rec["close_date"], rng)
            if pd.notna(rec["close_date"]) and rec["close_date"] is not None
            else ""
        )

        # Currency string formatting on prices
        rec["list_price"] = _format_dirty_currency(float(rec["list_price"]), rng)
        rec["sale_price"] = (
            _format_dirty_currency(float(rec["sale_price"]), rng)
            if pd.notna(rec["sale_price"]) and rec["sale_price"] is not None
            else ""
        )

        # Sqft unit string noise
        if rng.random() < 0.08:
            rec["sqft"] = f"{int(rec['sqft']):,} sqft"

        raw_rows.append(rec)

    raw_df = pd.DataFrame(raw_rows).astype("object")

    # Inject missing values & dirty placeholders ("N/A", "--", None)
    null_rates = {
        "sqft": 0.055,
        "bedrooms": 0.045,
        "bathrooms": 0.050,
        "lot_size_sqft": 0.075,
        "year_built": 0.065,
        "condition_score": 0.060,
        "hoa_fee": 0.085,
        "days_on_market": 0.050,
        "estimated_monthly_rent": 0.070,
        "garage_spaces": 0.045,
    }
    placeholders = ["", "N/A", "--", "null"]
    for col, rate in null_rates.items():
        mask = rng.random(len(raw_df)) < rate
        for idx in np.where(mask)[0]:
            raw_df.iat[idx, raw_df.columns.get_loc(col)] = str(rng.choice(placeholders))

    # Shuffle row order so duplicates and anomalies are distributed naturally
    raw_df = raw_df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw_df.to_csv(output_path, index=False)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate raw real estate listings dataset.")
    parser.add_argument("--count", type=int, default=RAW_RECORD_COUNT, help="Total raw rows to generate")
    parser.add_argument("--output", type=Path, default=RAW_CSV_PATH, help="Output CSV path")
    args = parser.parse_args()
    out = generate_dirty_dataset(total_target=args.count, output_path=args.output)
    print(f"Generated {args.count} raw real estate listing records at {out}")


if __name__ == "__main__":
    main()
