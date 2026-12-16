-- ============================================================================
-- 03_cma_and_kpi_queries.sql
-- Production SQL Queries for CMA, Rolling Trends & Submarket Investment Yield
-- ============================================================================

-- Query 1: Submarket Leaderboard - Undervalued Markets & Rental Yield
SELECT
    neighborhood_name,
    region,
    total_listings,
    sold_count,
    active_count,
    ROUND(closed_sales_volume / 1000000.0, 2) AS sales_volume_millions,
    ROUND(median_sold_ppsf, 2) AS median_sold_ppsf,
    ROUND(avg_active_ppsf, 2) AS avg_active_ppsf,
    ROUND(yoy_ppsf_growth_pct, 2) AS yoy_ppsf_growth_pct,
    ROUND(avg_net_cap_rate_pct, 2) AS avg_net_cap_rate_pct,
    ROUND(avg_cma_discount_pct, 2) AS avg_cma_discount_pct,
    undervalued_active_count,
    ROUND(submarket_yield_score, 1) AS submarket_yield_score,
    market_quadrant
FROM submarket_summary
ORDER BY submarket_yield_score DESC;

-- Query 2: SQL-Based Comparable Sales Matcher (Active vs. Recent Sold Peers)
WITH active_target AS (
    SELECT
        listing_id,
        neighborhood_name,
        property_type_name,
        sqft,
        bedrooms,
        list_price,
        price_per_sqft_normalized AS list_ppsf
    FROM clean_listings
    WHERE listing_status = 'Active'
      AND is_outlier = 0
),
matched_comps AS (
    SELECT
        a.listing_id AS target_listing_id,
        a.neighborhood_name,
        a.property_type_name,
        a.list_price,
        a.list_ppsf,
        COUNT(s.listing_id) AS sql_comp_count,
        ROUND(AVG(s.price_per_sqft_normalized), 2) AS sql_comp_avg_ppsf,
        ROUND(AVG(s.price_per_sqft_normalized) * a.sqft, 0) AS sql_comp_est_value
    FROM active_target a
    JOIN clean_listings s
      ON a.neighborhood_name = s.neighborhood_name
     AND a.property_type_name = s.property_type_name
     AND s.listing_status = 'Sold'
     AND s.is_outlier = 0
     AND s.sqft BETWEEN a.sqft * 0.75 AND a.sqft * 1.25
     AND ABS(s.bedrooms - a.bedrooms) <= 1
    GROUP BY a.listing_id, a.neighborhood_name, a.property_type_name, a.list_price, a.list_ppsf, a.sqft
    HAVING COUNT(s.listing_id) >= 3
)
SELECT
    target_listing_id,
    neighborhood_name,
    property_type_name,
    list_price,
    sql_comp_count,
    sql_comp_avg_ppsf,
    sql_comp_est_value,
    ROUND(((sql_comp_est_value - list_price) / sql_comp_est_value) * 100.0, 2) AS sql_discount_pct
FROM matched_comps
ORDER BY sql_discount_pct DESC
LIMIT 20;

-- Query 3: Rolling 3-Month Sales Volume & MoM Price/SqFt Momentum per Neighborhood
WITH monthly_sales AS (
    SELECT
        neighborhood_name,
        SUBSTR(close_date, 1, 7) AS close_month,
        COUNT(*) AS closed_units,
        SUM(price_normalized) AS monthly_sales_volume,
        AVG(price_per_sqft_normalized) AS monthly_avg_ppsf
    FROM clean_listings
    WHERE listing_status = 'Sold'
      AND close_date IS NOT NULL
    GROUP BY neighborhood_name, SUBSTR(close_date, 1, 7)
)
SELECT
    neighborhood_name,
    close_month,
    closed_units,
    ROUND(monthly_sales_volume, 0) AS monthly_sales_volume,
    ROUND(SUM(monthly_sales_volume) OVER (
        PARTITION BY neighborhood_name
        ORDER BY close_month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 0) AS rolling_3m_sales_volume,
    ROUND(monthly_avg_ppsf, 2) AS monthly_avg_ppsf,
    ROUND(LAG(monthly_avg_ppsf) OVER (
        PARTITION BY neighborhood_name
        ORDER BY close_month
    ), 2) AS prev_month_ppsf
FROM monthly_sales
ORDER BY neighborhood_name, close_month DESC;

-- Query 4: Top 25 Undervalued Investment Opportunities (CMA + Yield Leaderboard)
SELECT
    cma.listing_id,
    cl.address,
    cma.neighborhood_name,
    cma.property_type_name,
    cl.bedrooms,
    cl.bathrooms,
    ROUND(cma.sqft, 0) AS sqft,
    ROUND(cma.list_price, 0) AS list_price,
    ROUND(cma.blended_fair_value, 0) AS blended_fair_value,
    ROUND(cma.blended_discount_pct, 2) AS discount_pct,
    ROUND(cma.potential_equity_upside, 0) AS equity_upside,
    ROUND(cma.estimated_net_cap_rate_pct, 2) AS net_cap_rate_pct,
    ROUND(cma.opportunity_score, 1) AS opportunity_score,
    cma.deal_tier
FROM cma_valuations cma
JOIN clean_listings cl ON cma.listing_id = cl.listing_id
ORDER BY cma.opportunity_score DESC
LIMIT 25;

-- Query 5: Outlier Normalization Impact by Neighborhood
SELECT
    neighborhood_name,
    COUNT(*) AS total_clean_listings,
    SUM(is_outlier) AS flagged_outliers,
    ROUND(AVG(price_per_sqft_raw), 2) AS raw_mean_ppsf,
    ROUND(AVG(price_per_sqft_normalized), 2) AS normalized_mean_ppsf,
    ROUND(MAX(price_per_sqft_raw), 2) AS raw_max_ppsf,
    ROUND(MAX(price_per_sqft_normalized), 2) AS normalized_max_ppsf
FROM clean_listings
GROUP BY neighborhood_name
ORDER BY flagged_outliers DESC;
