# Real Estate Market Analysis & Automated CMA Dashboard

An end-to-end real estate analytics, statistical valuation, and investment yield discovery platform built with **Python (Pandas, NumPy)**, **SQL (SQLite Star Schema)**, **Power BI**, and a live **Interactive Web Dashboard**.

---

## Project Highlights

- **ETL & Data Hygiene (`src/etl_pipeline.py`, `sql/01_schema_and_staging.sql`, `sql/02_data_cleaning_and_views.sql`):**
  - Staged **1,350** raw real estate listings into SQLite (`raw_listings`), extracted into Pandas via SQL, deduplicated **45** duplicate MLS records, repaired **7** physical measurement anomalies, and resolved **748** missing values across **583** records via hierarchical group-median imputation to load **1,302** clean analytical listings.
  - Applied cohort-level **Tukey IQR (`1.5 * IQR`)** and **Modified Z-Score (MAD > 3.5)** detection to normalize **58** extreme price-per-square-foot outliers—reducing price/sqft standard deviation from **₹24,481.68 to ₹7,804.30** and skewness from **8.346 to 0.762**.
- **Automated Statistical Modeling & CMA Workflow (`src/cma_engine.py`, `sql/03_cma_and_kpi_queries.sql`):**
  - Trained a 5-fold cross-validated **Ridge Hedonic Valuation Model** on **1,002** clean sold comparables; outlier normalization lifted cross-validated **$R^2$ from `0.1832` to `0.9608`** and reduced **MAPE from `14.36%` to `5.76%`**.
  - Automated comparable sales matching (top 5 similarity-weighted sold comps per active listing) and blended valuation scoring across **179** active listings, identifying **18 Strong Buy** and **58 Value Opportunity** listings representing **₹51.84 Cr** in potential equity upside.
  - Ranked **10 submarkets** by net rental cap rate, CMA valuation discount, and YoY PPSF momentum, surfacing **Southpark Commons** (5.93% cap rate, 7.46% avg CMA discount), **Northgate Village** (5.31%, 6.89%), and **Eastside Arts** (5.02%, 4.17%) as top **High-Yield Undervalued** submarkets.
- **Interactive Dashboards (`powerbi/` & `dashboard/`):**
  - **Power BI Integration Kit:** Complete Power Query M ingestion scripts (`powerbi/power_query_m.pq`), DAX measure library (`powerbi/dax_measures.dax`), custom executive JSON theme (`powerbi/real_estate_theme.json`), Star Schema CSV warehouse (`data/warehouse/`), and 3-page layout blueprint (`powerbi/DASHBOARD_BLUEPRINT.md`).
  - **Interactive Web Dashboard:** Standalone HTML/CSS/SVG interactive dashboard (`dashboard/index.html`) plus optional Flask API (`dashboard/app.py`) featuring cross-filtering slicers, monthly sales volume (Cr) & ₹/sqft combo trends, submarket yield quadrant scatter matrix, and an interactive Comparable Sales Inspector.

---

## Architecture

```
raw_real_estate_listings.csv (1,350 rows)
        │
        ▼
[SQLite Staging: raw_listings] ──► [Python Pandas ETL & Outlier Normalization]
                                            │
        ┌───────────────────────────────────┴───────────────────────────────────┐
        ▼                                                                       ▼
[SQLite Star Schema Warehouse]                                       [Warehouse CSV Exports]
 - dim_neighborhood / dim_property_type / dim_date                    data/warehouse/*.csv
 - clean_listings (1,302 rows)                                              │
 - cma_valuations & submarket_summary                                       ▼
 - 6 analytical SQL views                                         [Power BI Desktop Kit]
        │                                                          - Power Query M + DAX + Theme
        ▼                                                                   │
[Automated CMA & Hedonic Engine] ──► [Interactive Web Dashboard] ◄──────────┘
 - 5-Fold Ridge Hedonic Valuation      dashboard/index.html & Flask API
 - Top-5 Weighted Sold Comps
 - Submarket Yield Quadrant Ranking
```

---

## Repository Structure

```text
real-estate-market-analysis/
├── config/
│   └── settings.py                     # Market baselines, outlier & CMA parameters
├── data/
│   ├── raw/raw_real_estate_listings.csv
│   ├── processed/clean_listings.csv
│   ├── warehouse/                      # Star Schema CSVs ready for Power BI
│   └── real_estate.db                  # SQLite warehouse with views & CMA tables
├── sql/
│   ├── 01_schema_and_staging.sql       # DDL for staging, dimensions, facts & indexes
│   ├── 02_data_cleaning_and_views.sql  # Data quality audit & analytical views
│   └── 03_cma_and_kpi_queries.sql      # Comps matching, rolling 3M volume & yield SQL
├── src/
│   ├── generate_raw_data.py            # Synthetic 1,350-record raw market extractor
│   ├── etl_pipeline.py                 # SQL staging + Pandas cleaning & normalization
│   ├── cma_engine.py                   # Hedonic regression, comps matching & submarkets
│   └── build_dashboard.py              # Compiles JSON/JS bundle for web dashboard
├── powerbi/
│   ├── power_query_m.pq                # Power Query M ingestion scripts
│   ├── dax_measures.dax                # KPI, time-intelligence & CMA DAX measures
│   ├── real_estate_theme.json          # Custom Slate Executive Power BI theme
│   └── DASHBOARD_BLUEPRINT.md          # Star Schema & 3-page report assembly guide
├── dashboard/
│   ├── index.html                      # Zero-server interactive dashboard
│   ├── styles.css                      # Executive dark-slate styling
│   ├── dashboard.js                    # Interactive SVG charts, slicers & Comps Drawer
│   └── app.py                          # Optional Flask server & SQLite API
├── reports/
│   ├── data_quality_report.md          # ETL & outlier normalization audit report
│   └── cma_executive_summary.md        # Hedonic CV metrics & submarket rankings
├── tests/
│   └── test_pipeline.py                # Unit & integration test suite
├── run_pipeline.py                     # One-command full pipeline execution
└── requirements.txt
```

---

## Quickstart

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the End-to-End Pipeline
```bash
python run_pipeline.py
```
To run against an existing CSV without regenerating raw listings:
```bash
python run_pipeline.py --skip-generate --raw-csv path/to/your_listings.csv
```

### 3. Open the Interactive Dashboard
- **Direct browser preview (no server required):** Open `dashboard/index.html` in Chrome/Edge.
- **Flask API mode:**
  ```bash
  python -m dashboard.app
  # Visit http://127.0.0.1:5050
  ```

### 4. Assemble in Power BI Desktop
Follow [`powerbi/DASHBOARD_BLUEPRINT.md`](powerbi/DASHBOARD_BLUEPRINT.md) to import `data/warehouse/*.csv` with `powerbi/power_query_m.pq`, apply `powerbi/real_estate_theme.json`, and paste `powerbi/dax_measures.dax`.

### 5. Run Tests
```bash
python -m unittest discover -s tests -v
```
