// ============================================================================
// power_query_m.pq
// Power Query M Scripts to load Star Schema Warehouse CSVs into Power BI
// Set the Power BI parameter `WarehouseFolderPath` to your local path:
// e.g. "C:\Users\ankit\Downloads\real-estate-market-analysis\data\warehouse"
// ============================================================================

// --- Query 1: dim_neighborhood ---
let
    Source = Csv.Document(File.Contents(WarehouseFolderPath & "\dim_neighborhood.csv"), [Delimiter=",", Columns=4, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"neighborhood_id", Int64.Type},
        {"neighborhood_name", type text},
        {"region", type text},
        {"submarket_tier", type text}
    })
in
    TypedTable

// --- Query 2: dim_property_type ---
/*
let
    Source = Csv.Document(File.Contents(WarehouseFolderPath & "\dim_property_type.csv"), [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"property_type_id", Int64.Type},
        {"property_type_name", type text},
        {"category_group", type text}
    })
in
    TypedTable
*/

// --- Query 3: dim_date ---
/*
let
    Source = Csv.Document(File.Contents(WarehouseFolderPath & "\dim_date.csv"), [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"date_key", Int64.Type},
        {"full_date", type date},
        {"year", Int64.Type},
        {"quarter", Int64.Type},
        {"month", Int64.Type},
        {"month_name", type text},
        {"year_month", type text},
        {"is_peak_season", Int64.Type}
    })
in
    TypedTable
*/

// --- Query 4: fact_listings ---
/*
let
    Source = Csv.Document(File.Contents(WarehouseFolderPath & "\fact_listings.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"listing_id", type text},
        {"address", type text},
        {"neighborhood_id", Int64.Type},
        {"neighborhood_name", type text},
        {"region", type text},
        {"property_type_id", Int64.Type},
        {"property_type_name", type text},
        {"listing_status", type text},
        {"list_date", type date},
        {"list_date_key", Int64.Type},
        {"close_date", type date},
        {"close_date_key", Int64.Type},
        {"year_month", type text},
        {"days_on_market", Int64.Type},
        {"sqft", type number},
        {"bedrooms", Int64.Type},
        {"bathrooms", type number},
        {"lot_size_sqft", type number},
        {"year_built", Int64.Type},
        {"property_age", Int64.Type},
        {"condition_score", Int64.Type},
        {"garage_spaces", Int64.Type},
        {"hoa_fee", type number},
        {"list_price", Currency.Type},
        {"sale_price", Currency.Type},
        {"effective_price", Currency.Type},
        {"price_per_sqft_raw", Currency.Type},
        {"price_per_sqft_normalized", Currency.Type},
        {"price_normalized", Currency.Type},
        {"log_price_normalized", type number},
        {"ppsf_mod_zscore", type number},
        {"sale_to_list_ratio", Percentage.Type},
        {"estimated_monthly_rent", Currency.Type},
        {"gross_rental_yield_pct", type number},
        {"net_cap_rate_pct", type number},
        {"is_imputed", Int64.Type},
        {"imputed_fields_count", Int64.Type},
        {"is_outlier", Int64.Type},
        {"outlier_reason", type text}
    })
in
    TypedTable
*/

// --- Query 5: fact_cma_opportunities ---
/*
let
    Source = Csv.Document(File.Contents(WarehouseFolderPath & "\fact_cma_opportunities.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"listing_id", type text},
        {"neighborhood_name", type text},
        {"property_type_name", type text},
        {"list_price", Currency.Type},
        {"sqft", type number},
        {"price_per_sqft", Currency.Type},
        {"comp_count", Int64.Type},
        {"comp_listing_ids", type text},
        {"comp_avg_ppsf", Currency.Type},
        {"cma_comp_value", Currency.Type},
        {"hedonic_fair_value", Currency.Type},
        {"blended_fair_value", Currency.Type},
        {"discount_vs_comps_pct", type number},
        {"discount_vs_model_pct", type number},
        {"blended_discount_pct", type number},
        {"potential_equity_upside", Currency.Type},
        {"estimated_monthly_rent", Currency.Type},
        {"estimated_gross_yield_pct", type number},
        {"estimated_net_cap_rate_pct", type number},
        {"price_to_rent_ratio", type number},
        {"opportunity_score", type number},
        {"deal_tier", type text}
    })
in
    TypedTable
*/

// --- Query 6: agg_submarket_trends ---
/*
let
    Source = Csv.Document(File.Contents(WarehouseFolderPath & "\agg_submarket_trends.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    TypedTable = Table.TransformColumnTypes(PromotedHeaders, {
        {"neighborhood_id", Int64.Type},
        {"neighborhood_name", type text},
        {"region", type text},
        {"total_listings", Int64.Type},
        {"sold_count", Int64.Type},
        {"active_count", Int64.Type},
        {"closed_sales_volume", Currency.Type},
        {"median_sold_price", Currency.Type},
        {"median_sold_ppsf", Currency.Type},
        {"avg_active_ppsf", Currency.Type},
        {"avg_days_on_market", type number},
        {"avg_sale_to_list_ratio", type number},
        {"yoy_ppsf_growth_pct", type number},
        {"avg_gross_yield_pct", type number},
        {"avg_net_cap_rate_pct", type number},
        {"avg_cma_discount_pct", type number},
        {"undervalued_active_count", Int64.Type},
        {"submarket_yield_score", type number},
        {"market_quadrant", type text}
    })
in
    TypedTable
*/
