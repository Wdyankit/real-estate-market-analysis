# Data Quality & Preprocessing Audit Report

## Pipeline Record Counts
- **Raw records extracted (SQL staging):** 1,350
- **Duplicate MLS rows removed:** 45
- **Unrecoverable invalid records dropped:** 3
- **Physical anomalies repaired via imputation:** 7
- **Clean analytical records loaded:** 1,302

## Missing Value Resolution
- **Rows containing imputed fields:** 583
- **Total missing fields resolved:** 748

| Column | Missing Before | Missing After |
|---|---:|---:|
| `bedrooms` | 51 | 0 |
| `bathrooms` | 61 | 0 |
| `sqft` | 69 | 0 |
| `lot_size_sqft` | 99 | 0 |
| `year_built` | 75 | 0 |
| `condition_score` | 85 | 0 |
| `garage_spaces` | 64 | 0 |
| `hoa_fee` | 117 | 0 |
| `days_on_market` | 46 | 0 |
| `estimated_monthly_rent` | 81 | 0 |

## Outlier Normalization Impact (Price per SqFt)
- **Statistical outliers flagged & normalized:** 58

| Metric | Raw (Before) | Normalized (After) |
|---|---:|---:|
| Mean (₹/sqft) | ₹30,224.30 | ₹27,871.47 |
| Std Dev (₹/sqft) | ₹24,481.68 | ₹7,804.30 |
| Skewness | 8.346 | 0.762 |
| Min (₹/sqft) | ₹3,292.14 | ₹5,019.75 |
| Max (₹/sqft) | ₹346,966.27 | ₹62,831.68 |
