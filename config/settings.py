"""Central configuration for the Real Estate Market Analysis & CMA pipeline."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
WAREHOUSE_DIR = DATA_DIR / "warehouse"
SQL_DIR = BASE_DIR / "sql"
REPORTS_DIR = BASE_DIR / "reports"
DASHBOARD_DIR = BASE_DIR / "dashboard"
POWERBI_DIR = BASE_DIR / "powerbi"

RAW_CSV_PATH = RAW_DATA_DIR / "raw_real_estate_listings.csv"
DB_PATH = DATA_DIR / "real_estate.db"

RANDOM_SEED = 42
RAW_RECORD_COUNT = 1350  # Yields >1,200 clean listings after dedup/validation

# Outlier detection thresholds
IQR_MULTIPLIER = 1.5
MODIFIED_Z_THRESHOLD = 3.5
WINSOR_LOWER_QUANTILE = 0.02
WINSOR_UPPER_QUANTILE = 0.98

# Automated CMA comparable matching configuration
CMA_MAX_COMPS = 5
CMA_MIN_COMPS = 3
CMA_SQFT_TOLERANCE = 0.25
CMA_BED_TOLERANCE = 1
CMA_LOOKBACK_DAYS = 270

# Investment yield underwriting assumptions
EXPENSE_RATIO_DEFAULT = 0.32  # Property tax, insurance, maintenance, management
VACANCY_RATE = 0.05
ANNUAL_PROPERTY_TAX_RATE = 0.0145

# Currency & INR Market Scale Configuration
CURRENCY_CODE = "INR"
CURRENCY_SYMBOL = "₹"
USD_TO_INR_RATE = 85.0
MIN_VALID_PPSF = 3400.0
PRICE_ROUND_STEP = 50000.0
RENT_ROUND_STEP = 1000.0

# Neighborhood baselines for synthetic market simulation (INR / SqFt metro submarkets)
NEIGHBORHOODS = {
    "Downtown Core": {
        "region": "Central",
        "base_ppsf": 39525.0,
        "rent_yield_factor": 0.0046,
        "appreciation_yoy": 0.045,
        "undervalued_bias": 0.02,  # Slightly overpriced / core prime
        "dom_mean": 46,
    },
    "Westlake Hills": {
        "region": "West",
        "base_ppsf": 36550.0,
        "rent_yield_factor": 0.0044,
        "appreciation_yoy": 0.052,
        "undervalued_bias": 0.01,
        "dom_mean": 52,
    },
    "Harbor View": {
        "region": "South-West",
        "base_ppsf": 32725.0,
        "rent_yield_factor": 0.0049,
        "appreciation_yoy": 0.048,
        "undervalued_bias": -0.01,
        "dom_mean": 41,
    },
    "Tech Corridor": {
        "region": "North",
        "base_ppsf": 28900.0,
        "rent_yield_factor": 0.0056,
        "appreciation_yoy": 0.068,
        "undervalued_bias": -0.04,
        "dom_mean": 31,
    },
    "Riverside Heights": {
        "region": "Central-East",
        "base_ppsf": 26775.0,
        "rent_yield_factor": 0.0058,
        "appreciation_yoy": 0.062,
        "undervalued_bias": -0.05,
        "dom_mean": 34,
    },
    "Oakwood Estates": {
        "region": "West",
        "base_ppsf": 25075.0,
        "rent_yield_factor": 0.0053,
        "appreciation_yoy": 0.041,
        "undervalued_bias": 0.00,
        "dom_mean": 43,
    },
    "Eastside Arts": {
        "region": "East",
        "base_ppsf": 23375.0,
        "rent_yield_factor": 0.0067,
        "appreciation_yoy": 0.084,
        "undervalued_bias": -0.11,  # High-upside undervalued emerging submarket
        "dom_mean": 27,
    },
    "Cedar Ridge": {
        "region": "North-West",
        "base_ppsf": 21675.0,
        "rent_yield_factor": 0.0060,
        "appreciation_yoy": 0.055,
        "undervalued_bias": -0.03,
        "dom_mean": 36,
    },
    "Northgate Village": {
        "region": "North-East",
        "base_ppsf": 19125.0,
        "rent_yield_factor": 0.0071,
        "appreciation_yoy": 0.076,
        "undervalued_bias": -0.12,  # Strong cash-flow & undervaluation pocket
        "dom_mean": 29,
    },
    "Southpark Commons": {
        "region": "South",
        "base_ppsf": 17850.0,
        "rent_yield_factor": 0.0074,
        "appreciation_yoy": 0.072,
        "undervalued_bias": -0.13,  # Highest rental yield undervalued submarket
        "dom_mean": 33,
    },
}

PROPERTY_TYPES = {
    "Single Family": {
        "sqft_mean": 2150,
        "sqft_std": 460,
        "beds_range": (2, 5),
        "ppsf_mult": 1.00,
        "hoa_prob": 0.38,
        "hoa_mean": 5500,
    },
    "Townhouse": {
        "sqft_mean": 1680,
        "sqft_std": 310,
        "beds_range": (2, 4),
        "ppsf_mult": 0.94,
        "hoa_prob": 0.82,
        "hoa_mean": 15700,
    },
    "Condo": {
        "sqft_mean": 1120,
        "sqft_std": 260,
        "beds_range": (1, 3),
        "ppsf_mult": 1.07,
        "hoa_prob": 0.98,
        "hoa_mean": 30600,
    },
    "Multi-Family": {
        "sqft_mean": 2850,
        "sqft_std": 550,
        "beds_range": (4, 8),
        "ppsf_mult": 0.89,
        "hoa_prob": 0.12,
        "hoa_mean": 7650,
    },
}
