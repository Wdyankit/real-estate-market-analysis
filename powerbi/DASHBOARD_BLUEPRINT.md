# Power BI Dashboard Blueprint & Assembly Guide

This folder contains everything needed to assemble the interactive **Real Estate Market Analysis & Automated CMA Dashboard** in Microsoft Power BI Desktop using the Star Schema warehouse outputs in `data/warehouse/`.

## 1. Star Schema Data Model

Load the CSV tables from `data/warehouse/` (using `power_query_m.pq` or `Get Data -> Text/CSV`), then configure single-direction (`1:*`) relationships in **Model View**:

```
dim_neighborhood (1) ──────> (*) fact_listings
dim_neighborhood (1) ──────> (1) agg_submarket_trends
dim_property_type (1) ─────> (*) fact_listings
dim_date (1) ──────────────> (*) fact_listings [list_date_key]
fact_listings (1) ─────────> (0..1) fact_cma_opportunities [listing_id]
```

> **Tip:** Right-click `dim_date` -> **Mark as date table** using `full_date` so `SAMEPERIODLASTYEAR`, `TOTALYTD`, and `DATESINPERIOD` in `dax_measures.dax` evaluate seamlessly.

## 2. Import Theme & Measures

1. In Power BI Desktop: **View -> Themes -> Browse for themes** -> select `powerbi/real_estate_theme.json`, and format currency measures/columns as **₹ English (India)** (`₹ #,##,##0`).
2. Create a dedicated `_Measures` table (`Enter Data` -> blank table named `_Measures`), then paste measures from `powerbi/dax_measures.dax`.

## 3. Recommended 3-Page Interactive Layout

### Page 1: Executive Market Overview & Valuation Trends
- **Top Slicer Bar:** `dim_neighborhood[neighborhood_name]`, `dim_property_type[property_type_name]`, `fact_listings[listing_status]`, `dim_date[year_month]` (between slider), `fact_listings[is_outlier]` (`0` default).
- **KPI Cards (Row 1):**
  - `Median Price per SqFt` (with `YoY PPSF Growth %` callout)
  - `Total Closed Sales Volume` (`Closed Sales Count` subtitle)
  - `Avg Days on Market` (`Avg Sale to List Ratio` tooltip)
  - `Evaluated Active Opportunities` (`Undervalued Share %`)
  - `Avg Est Net Cap Rate %`
  - `Total Potential Equity Upside`
- **Visual 1 (Left 60%):** *Line and Clustered Column Chart* — X-axis: `dim_date[year_month]`, Column Y-axis: `Total Closed Sales Volume`, Line Y-axis: `Median Price per SqFt`.
- **Visual 2 (Right 40%):** *Clustered Bar Chart* — Y-axis: `dim_neighborhood[neighborhood_name]`, X-axis: `Median Price per SqFt`, Tooltips: `Closed Sales Count`, `Avg Days on Market`.
- **Visual 3 (Bottom Split):** *Donut Chart* (`dim_property_type[property_type_name]` share of sales volume) + *Clustered Column Chart* (`Raw Avg Price per SqFt` vs `Weighted Avg Price per SqFt` showing outlier normalization impact).

### Page 2: Undervalued Submarket & Yield Quadrant
- **Visual 1 (Main 65%):** *Scatter Chart*
  - Details: `agg_submarket_trends[neighborhood_name]`
  - X-Axis: `Avg CMA Discount %`
  - Y-Axis: `Avg Est Net Cap Rate %`
  - Size: `Total Closed Sales Volume`
  - Legend: `agg_submarket_trends[market_quadrant]`
  - Add Analytics **Constant Lines** at median Cap Rate and median CMA Discount to reveal the top-right **High-Yield Undervalued** quadrant.
- **Visual 2 (Right 35%):** *Matrix / Ranked Table* — `neighborhood_name`, `Median Sold ₹/SqFt`, `YoY Growth %`, `Avg Net Cap Rate %`, `Avg CMA Discount %`, `Submarket Yield Score` (conditional data bars).

### Page 3: Automated CMA Deal Finder & Comps Inspector
- **Slicers:** `deal_tier` (`Strong Buy (Undervalued)`, `Value Opportunity`), `neighborhood_name`, `property_type_name`, `Opportunity Score` slider (`>= 60`).
- **Main Visual:** *Interactive Table* from `fact_cma_opportunities`:
  - Columns: `listing_id`, `neighborhood_name`, `property_type_name`, `list_price`, `blended_fair_value`, `blended_discount_pct`, `potential_equity_upside`, `estimated_net_cap_rate_pct`, `opportunity_score`, `deal_tier`, `comp_listing_ids`.
  - Apply conditional formatting to `deal_tier` using the `Deal Tier Color` measure.
- **Drill-Through Tooltip:** Show `cma_comp_value` vs `hedonic_fair_value` vs `list_price` and `comp_listing_ids` when hovering over any opportunity row.
