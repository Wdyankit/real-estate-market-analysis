-- ============================================================================
-- 02_data_cleaning_and_views.sql
-- SQL Data Quality Audit & Analytical Views for Power BI / CMA Reporting
-- ============================================================================

-- 1. Raw Staging Audit View
CREATE VIEW vw_raw_data_audit AS
SELECT
    COUNT(*) AS raw_total_rows,
    COUNT(DISTINCT listing_id) AS distinct_listing_ids,
    COUNT(*) - COUNT(DISTINCT listing_id) AS duplicate_listing_rows,
    SUM(CASE WHEN TRIM(COALESCE(sqft, '')) IN ('', 'N/A', '--', 'null') THEN 1 ELSE 0 END) AS missing_sqft_rows,
    SUM(CASE WHEN TRIM(COALESCE(bedrooms, '')) IN ('', 'N/A', '--', 'null') THEN 1 ELSE 0 END) AS missing_bedrooms_rows,
    SUM(CASE WHEN TRIM(COALESCE(bathrooms, '')) IN ('', 'N/A', '--', 'null') THEN 1 ELSE 0 END) AS missing_bathrooms_rows,
    SUM(CASE WHEN TRIM(COALESCE(year_built, '')) IN ('', 'N/A', '--', 'null') THEN 1 ELSE 0 END) AS missing_year_built_rows,
    SUM(CASE WHEN TRIM(COALESCE(estimated_monthly_rent, '')) IN ('', 'N/A', '--', 'null') THEN 1 ELSE 0 END) AS missing_rent_rows
FROM raw_listings;

-- 2. Clean Sold Comparables View (excludes statistical outliers for CMA)
CREATE VIEW vw_clean_sold_comps AS
SELECT
    cl.listing_id,
    cl.address,
    dn.neighborhood_name,
    dn.region,
    dn.submarket_tier,
    dpt.property_type_name,
    cl.list_date,
    cl.close_date,
    cl.year_month,
    cl.days_on_market,
    cl.sqft,
    cl.bedrooms,
    cl.bathrooms,
    cl.lot_size_sqft,
    cl.year_built,
    cl.property_age,
    cl.condition_score,
    cl.hoa_fee,
    cl.list_price,
    cl.sale_price,
    cl.price_normalized,
    cl.price_per_sqft_normalized AS clean_ppsf,
    cl.sale_to_list_ratio,
    cl.estimated_monthly_rent,
    cl.net_cap_rate_pct
FROM clean_listings cl
JOIN dim_neighborhood dn ON cl.neighborhood_id = dn.neighborhood_id
JOIN dim_property_type dpt ON cl.property_type_id = dpt.property_type_id
WHERE cl.listing_status = 'Sold'
  AND cl.is_outlier = 0;

-- 3. Active Inventory + CMA Valuation View
CREATE VIEW vw_active_inventory AS
SELECT
    cl.listing_id,
    cl.address,
    cl.neighborhood_name,
    cl.region,
    cl.property_type_name,
    cl.list_date,
    cl.days_on_market,
    cl.sqft,
    cl.bedrooms,
    cl.bathrooms,
    cl.year_built,
    cl.condition_score,
    cl.list_price,
    cl.price_per_sqft_raw,
    cl.price_per_sqft_normalized,
    cl.is_outlier,
    cma.comp_count,
    cma.cma_comp_value,
    cma.hedonic_fair_value,
    cma.blended_fair_value,
    cma.blended_discount_pct,
    cma.potential_equity_upside,
    cma.estimated_monthly_rent,
    cma.estimated_gross_yield_pct,
    cma.estimated_net_cap_rate_pct,
    cma.opportunity_score,
    cma.deal_tier
FROM clean_listings cl
LEFT JOIN cma_valuations cma ON cl.listing_id = cma.listing_id
WHERE cl.listing_status = 'Active';

-- 4. Monthly Neighborhood Market Trends View
CREATE VIEW vw_monthly_neighborhood_trends AS
SELECT
    SUBSTR(COALESCE(close_date, list_date), 1, 7) AS activity_month,
    neighborhood_name,
    region,
    COUNT(*) AS total_listings,
    SUM(CASE WHEN listing_status = 'Sold' THEN 1 ELSE 0 END) AS sold_count,
    SUM(CASE WHEN listing_status = 'Active' THEN 1 ELSE 0 END) AS active_count,
    ROUND(SUM(CASE WHEN listing_status = 'Sold' THEN price_normalized ELSE 0 END), 2) AS normalized_sales_volume,
    ROUND(AVG(price_per_sqft_normalized), 2) AS avg_normalized_ppsf,
    ROUND(AVG(days_on_market), 1) AS avg_dom,
    ROUND(AVG(CASE WHEN listing_status = 'Sold' THEN sale_to_list_ratio END), 4) AS avg_sale_to_list_ratio,
    ROUND(AVG(net_cap_rate_pct), 2) AS avg_net_cap_rate_pct
FROM clean_listings
GROUP BY SUBSTR(COALESCE(close_date, list_date), 1, 7), neighborhood_name, region;

-- 5. Property Type KPIs View
CREATE VIEW vw_property_type_kpis AS
SELECT
    property_type_name,
    listing_status,
    COUNT(*) AS listing_count,
    ROUND(AVG(sqft), 0) AS avg_sqft,
    ROUND(AVG(price_normalized), 0) AS avg_normalized_price,
    ROUND(AVG(price_per_sqft_normalized), 2) AS avg_normalized_ppsf,
    ROUND(AVG(days_on_market), 1) AS avg_dom,
    ROUND(AVG(net_cap_rate_pct), 2) AS avg_net_cap_rate_pct
FROM clean_listings
GROUP BY property_type_name, listing_status;

-- 6. Data Quality Normalization Impact Summary View
CREATE VIEW vw_data_quality_summary AS
SELECT
    COUNT(*) AS clean_total_records,
    SUM(is_imputed) AS rows_with_imputed_values,
    SUM(imputed_fields_count) AS total_fields_imputed,
    SUM(is_outlier) AS statistical_outliers_normalized,
    ROUND(AVG(price_per_sqft_raw), 2) AS avg_ppsf_before_normalization,
    ROUND(AVG(price_per_sqft_normalized), 2) AS avg_ppsf_after_normalization,
    ROUND(MAX(price_per_sqft_raw), 2) AS max_raw_ppsf_outlier,
    ROUND(MAX(price_per_sqft_normalized), 2) AS max_normalized_ppsf_cap
FROM clean_listings;
