# Automated CMA & Submarket Investment Yield Report

## Hedonic Statistical Model Performance (5-Fold CV)
- **Training Sample (Clean Sold Comps):** 1,002 records

| Modeling Dataset | R² | RMSE (INR) | MAE (INR) | MAPE (%) |
|---|---:|---:|---:|---:|
| Raw Sold Data (With Outliers) | 0.1832 | ₹45,139,217 | ₹10,546,705 | 14.36% |
| Normalized Clean Sold Data | 0.9608 | ₹4,040,619 | ₹2,901,123 | 5.76% |

## Submarket Yield & Undervaluation Leaderboard
| Neighborhood | Region | Median Sold ₹/SqFt | YoY Growth | Avg Net Cap Rate | Avg CMA Discount | Yield Score | Quadrant |
|---|---|---:|---:|---:|---:|---:|---|
| Southpark Commons | South | ₹18,366.88 | 15.0% | 5.93% | 7.46% | 78.9 | High-Yield Undervalued |
| Northgate Village | North-East | ₹19,967.64 | 14.7% | 5.31% | 6.89% | 72.4 | High-Yield Undervalued |
| Eastside Arts | East | ₹24,565.38 | 9.5% | 5.02% | 4.17% | 60.8 | High-Yield Undervalued |
| Riverside Heights | Central-East | ₹28,405.06 | 12.2% | 3.85% | 5.57% | 56.9 | High-Yield Undervalued |
| Tech Corridor | North | ₹30,947.26 | 6.5% | 3.68% | 2.20% | 40.3 | Overheated / Low Yield |
| Cedar Ridge | North-West | ₹22,302.43 | 5.5% | 3.69% | 2.85% | 39.8 | High-Yield Core |
| Harbor View | South-West | ₹32,697.72 | 9.6% | 2.84% | 1.86% | 37.2 | Appreciation / Premium |
| Downtown Core | Central | ₹40,940.96 | 8.1% | 2.65% | 3.42% | 35.9 | Overheated / Low Yield |
| Westlake Hills | West | ₹37,662.34 | 4.7% | 2.53% | 3.81% | 29.8 | Overheated / Low Yield |
| Oakwood Estates | West | ₹25,219.45 | 1.5% | 2.95% | -0.35% | 21.0 | Overheated / Low Yield |

## Top 10 Undervalued Active Listings (Automated CMA)
| Listing ID | Neighborhood | Type | List Price (INR) | Fair Value (INR) | Discount | Equity Upside (INR) | Net Cap Rate | Score |
|---|---|---|---:|---:|---:|---:|---:|---:|
| MLS-101270 | Southpark Commons | Single Family | ₹33,900,000 | ₹42,823,166 | 20.8% | ₹8,923,166 | 7.35% | 93.1 |
| MLS-100501 | Eastside Arts | Townhouse | ₹32,200,000 | ₹43,881,678 | 26.6% | ₹11,681,678 | 6.84% | 92.7 |
| MLS-100371 | Southpark Commons | Single Family | ₹33,000,000 | ₹41,146,467 | 19.8% | ₹8,146,467 | 7.45% | 92.3 |
| MLS-101173 | Riverside Heights | Single Family | ₹52,650,000 | ₹68,244,236 | 22.9% | ₹15,594,236 | 5.74% | 85.7 |
| MLS-101206 | Southpark Commons | Single Family | ₹39,350,000 | ₹47,360,745 | 16.9% | ₹8,010,745 | 6.29% | 80.8 |
| MLS-100961 | Northgate Village | Townhouse | ₹31,350,000 | ₹40,340,777 | 22.3% | ₹8,990,777 | 5.03% | 80.4 |
| MLS-101295 | Northgate Village | Townhouse | ₹32,900,000 | ₹39,017,078 | 15.7% | ₹6,117,078 | 6.24% | 78.7 |
| MLS-101262 | Northgate Village | Single Family | ₹33,050,000 | ₹37,507,646 | 11.9% | ₹4,457,646 | 6.97% | 77.9 |
| MLS-100352 | Southpark Commons | Single Family | ₹46,100,000 | ₹51,652,856 | 10.8% | ₹5,552,856 | 7.05% | 76.8 |
| MLS-101055 | Southpark Commons | Townhouse | ₹21,700,000 | ₹25,661,160 | 15.4% | ₹3,961,160 | 5.95% | 76.5 |