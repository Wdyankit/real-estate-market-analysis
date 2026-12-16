-- ============================================================================
-- 01_schema_and_staging.sql
-- Star Schema + Raw Staging DDL for Real Estate Market Analysis & CMA
-- ============================================================================

PRAGMA foreign_keys = OFF;

DROP VIEW IF EXISTS vw_raw_data_audit;
DROP VIEW IF EXISTS vw_clean_sold_comps;
DROP VIEW IF EXISTS vw_active_inventory;
DROP VIEW IF EXISTS vw_monthly_neighborhood_trends;
DROP VIEW IF EXISTS vw_property_type_kpis;
DROP VIEW IF EXISTS vw_data_quality_summary;

DROP TABLE IF EXISTS cma_valuations;
DROP TABLE IF EXISTS submarket_summary;
DROP TABLE IF EXISTS clean_listings;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_property_type;
DROP TABLE IF EXISTS dim_neighborhood;
DROP TABLE IF EXISTS raw_listings;

PRAGMA foreign_keys = ON;

-- 1. Raw Staging Table (exact string representation for SQL extraction & audit)
CREATE TABLE raw_listings (
    raw_row_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id              TEXT,
    address                 TEXT,
    neighborhood            TEXT,
    region                  TEXT,
    property_type           TEXT,
    listing_status          TEXT,
    list_date               TEXT,
    close_date              TEXT,
    days_on_market          TEXT,
    sqft                    TEXT,
    bedrooms                TEXT,
    bathrooms               TEXT,
    lot_size_sqft           TEXT,
    year_built              TEXT,
    condition_score         TEXT,
    garage_spaces           TEXT,
    hoa_fee                 TEXT,
    list_price              TEXT,
    sale_price              TEXT,
    estimated_monthly_rent  TEXT,
    ingested_at             TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 2. Dimension: Neighborhood / Submarket
CREATE TABLE dim_neighborhood (
    neighborhood_id     INTEGER PRIMARY KEY,
    neighborhood_name   TEXT NOT NULL UNIQUE,
    region              TEXT NOT NULL,
    submarket_tier      TEXT NOT NULL
);

-- 3. Dimension: Property Type
CREATE TABLE dim_property_type (
    property_type_id    INTEGER PRIMARY KEY,
    property_type_name  TEXT NOT NULL UNIQUE,
    category_group      TEXT NOT NULL
);

-- 4. Dimension: Date Calendar (List / Close Date)
CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY, -- YYYYMMDD
    full_date       TEXT NOT NULL UNIQUE,
    year            INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    month           INTEGER NOT NULL,
    month_name      TEXT NOT NULL,
    year_month      TEXT NOT NULL,
    is_peak_season  INTEGER NOT NULL
);

-- 5. Fact: Cleaned & Outlier-Normalized Real Estate Listings
CREATE TABLE clean_listings (
    listing_id                  TEXT PRIMARY KEY,
    address                     TEXT NOT NULL,
    neighborhood_id             INTEGER NOT NULL REFERENCES dim_neighborhood(neighborhood_id),
    neighborhood_name           TEXT NOT NULL,
    region                      TEXT NOT NULL,
    property_type_id            INTEGER NOT NULL REFERENCES dim_property_type(property_type_id),
    property_type_name          TEXT NOT NULL,
    listing_status              TEXT NOT NULL,
    list_date                   TEXT NOT NULL,
    list_date_key               INTEGER NOT NULL REFERENCES dim_date(date_key),
    close_date                  TEXT,
    close_date_key              INTEGER,
    year_month                  TEXT NOT NULL,
    days_on_market              INTEGER NOT NULL,
    sqft                        REAL NOT NULL,
    bedrooms                    INTEGER NOT NULL,
    bathrooms                   REAL NOT NULL,
    lot_size_sqft               REAL NOT NULL,
    year_built                  INTEGER NOT NULL,
    property_age                INTEGER NOT NULL,
    condition_score             INTEGER NOT NULL,
    garage_spaces               INTEGER NOT NULL,
    hoa_fee                     REAL NOT NULL,
    list_price                  REAL NOT NULL,
    sale_price                  REAL,
    effective_price             REAL NOT NULL,
    price_per_sqft_raw          REAL NOT NULL,
    price_per_sqft_normalized   REAL NOT NULL,
    price_normalized            REAL NOT NULL,
    log_price_normalized        REAL NOT NULL,
    ppsf_mod_zscore             REAL NOT NULL,
    sale_to_list_ratio          REAL,
    estimated_monthly_rent      REAL NOT NULL,
    gross_rental_yield_pct      REAL NOT NULL,
    net_cap_rate_pct            REAL NOT NULL,
    is_imputed                  INTEGER NOT NULL DEFAULT 0,
    imputed_fields_count        INTEGER NOT NULL DEFAULT 0,
    is_outlier                  INTEGER NOT NULL DEFAULT 0,
    outlier_reason              TEXT NOT NULL DEFAULT 'Normal'
);

-- 6. Fact: Automated CMA Valuations & Investment Opportunities
CREATE TABLE cma_valuations (
    listing_id                  TEXT PRIMARY KEY REFERENCES clean_listings(listing_id),
    neighborhood_name           TEXT NOT NULL,
    property_type_name          TEXT NOT NULL,
    list_price                  REAL NOT NULL,
    sqft                        REAL NOT NULL,
    price_per_sqft              REAL NOT NULL,
    comp_count                  INTEGER NOT NULL,
    comp_listing_ids            TEXT NOT NULL,
    comp_avg_ppsf               REAL NOT NULL,
    cma_comp_value              REAL NOT NULL,
    hedonic_fair_value          REAL NOT NULL,
    blended_fair_value          REAL NOT NULL,
    discount_vs_comps_pct       REAL NOT NULL,
    discount_vs_model_pct       REAL NOT NULL,
    blended_discount_pct        REAL NOT NULL,
    potential_equity_upside     REAL NOT NULL,
    estimated_monthly_rent      REAL NOT NULL,
    estimated_gross_yield_pct   REAL NOT NULL,
    estimated_net_cap_rate_pct  REAL NOT NULL,
    price_to_rent_ratio         REAL NOT NULL,
    opportunity_score           REAL NOT NULL,
    deal_tier                   TEXT NOT NULL
);

-- 7. Aggregate: Submarket / Neighborhood Valuation & Yield Summary
CREATE TABLE submarket_summary (
    neighborhood_id             INTEGER PRIMARY KEY REFERENCES dim_neighborhood(neighborhood_id),
    neighborhood_name           TEXT NOT NULL UNIQUE,
    region                      TEXT NOT NULL,
    total_listings              INTEGER NOT NULL,
    sold_count                  INTEGER NOT NULL,
    active_count                INTEGER NOT NULL,
    closed_sales_volume         REAL NOT NULL,
    median_sold_price           REAL NOT NULL,
    median_sold_ppsf            REAL NOT NULL,
    avg_active_ppsf             REAL NOT NULL,
    avg_days_on_market          REAL NOT NULL,
    avg_sale_to_list_ratio      REAL NOT NULL,
    yoy_ppsf_growth_pct         REAL NOT NULL,
    avg_gross_yield_pct         REAL NOT NULL,
    avg_net_cap_rate_pct        REAL NOT NULL,
    avg_cma_discount_pct        REAL NOT NULL,
    undervalued_active_count    INTEGER NOT NULL,
    submarket_yield_score       REAL NOT NULL,
    market_quadrant             TEXT NOT NULL
);

-- Analytical Indexes
CREATE INDEX idx_clean_nb_pt ON clean_listings(neighborhood_name, property_type_name);
CREATE INDEX idx_clean_status ON clean_listings(listing_status);
CREATE INDEX idx_clean_list_date ON clean_listings(list_date);
CREATE INDEX idx_clean_close_date ON clean_listings(close_date);
CREATE INDEX idx_clean_outlier ON clean_listings(is_outlier);
CREATE INDEX idx_cma_score ON cma_valuations(opportunity_score DESC);
