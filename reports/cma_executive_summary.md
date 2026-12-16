# Automated CMA & Submarket Investment Yield Report

## Hedonic Statistical Model Performance (5-Fold CV)
- **Training Sample (Clean Sold Comps):** 1,002 records

| Modeling Dataset | R² | RMSE ($) | MAE ($) | MAPE (%) |
|---|---:|---:|---:|---:|
| Raw Sold Data (With Outliers) | 0.1832 | $530,910 | $124,040 | 14.36% |
| Normalized Clean Sold Data | 0.9609 | $47,469 | $34,142 | 5.78% |

## Submarket Yield & Undervaluation Leaderboard
| Neighborhood | Region | Median Sold $/SqFt | YoY Growth | Avg Net Cap Rate | Avg CMA Discount | Yield Score | Quadrant |
|---|---|---:|---:|---:|---:|---:|---|
| Southpark Commons | South | $215.60 | 14.6% | 5.92% | 7.33% | 78.7 | High-Yield Undervalued |
| Northgate Village | North-East | $235.20 | 14.9% | 5.31% | 7.10% | 72.7 | High-Yield Undervalued |
| Eastside Arts | East | $289.02 | 9.5% | 5.02% | 4.17% | 60.8 | High-Yield Undervalued |
| Riverside Heights | Central-East | $334.35 | 12.2% | 3.84% | 5.59% | 56.9 | High-Yield Undervalued |
| Tech Corridor | North | $364.10 | 6.6% | 3.68% | 2.21% | 40.4 | Overheated / Low Yield |
| Cedar Ridge | North-West | $262.43 | 5.4% | 3.69% | 2.86% | 39.7 | High-Yield Core |
| Harbor View | South-West | $384.81 | 9.7% | 2.84% | 1.88% | 37.5 | Appreciation / Premium |
| Downtown Core | Central | $481.73 | 8.2% | 2.65% | 3.41% | 35.9 | Overheated / Low Yield |
| Westlake Hills | West | $443.13 | 4.7% | 2.53% | 3.81% | 29.8 | Overheated / Low Yield |
| Oakwood Estates | West | $296.76 | 1.5% | 2.95% | -0.34% | 21.0 | Overheated / Low Yield |

## Top 10 Undervalued Active Listings (Automated CMA)
| Listing ID | Neighborhood | Type | List Price | Fair Value | Discount | Equity Upside | Net Cap Rate | Score |
|---|---|---|---:|---:|---:|---:|---:|---:|
| MLS-101270 | Southpark Commons | Single Family | $399,000 | $503,746 | 20.8% | $104,746 | 7.35% | 93.0 |
| MLS-100501 | Eastside Arts | Townhouse | $379,000 | $516,256 | 26.6% | $137,256 | 6.84% | 92.6 |
| MLS-100371 | Southpark Commons | Single Family | $388,000 | $484,039 | 19.8% | $96,039 | 7.42% | 92.1 |
| MLS-101173 | Riverside Heights | Single Family | $619,500 | $803,109 | 22.9% | $183,609 | 5.73% | 85.7 |
| MLS-101206 | Southpark Commons | Single Family | $463,000 | $557,180 | 16.9% | $94,180 | 6.28% | 80.7 |
| MLS-100961 | Northgate Village | Townhouse | $368,500 | $474,864 | 22.4% | $106,364 | 5.04% | 80.6 |
| MLS-101295 | Northgate Village | Townhouse | $387,000 | $459,272 | 15.7% | $72,272 | 6.25% | 78.8 |
| MLS-101262 | Northgate Village | Single Family | $389,000 | $441,380 | 11.9% | $52,380 | 6.98% | 77.9 |
| MLS-100352 | Southpark Commons | Single Family | $542,000 | $607,534 | 10.8% | $65,534 | 7.07% | 77.0 |
| MLS-101055 | Southpark Commons | Townhouse | $255,000 | $301,756 | 15.5% | $46,756 | 5.93% | 76.4 |