# Business Findings – MarketPulse AI

All findings are derived strictly from the audited `retail_price.csv` benchmark dataset (676 records, 52 products, 9 categories, Jan 2017 – Aug 2018).

## 1. Competitive Positioning Summary
- **Coverage**: 100% across `own_store`, `comp_1`, `comp_2`, and `comp_3` (52/52 products).
- **Benchmark Gaps**: Out of 52 products, **29** are priced above the competitor mean, **21** below, and **2** at parity. The overall average percentage price gap is **+36.51%**.
- **Largest Above-Market Gaps**:
  - `health5` (`health_beauty`): Own `364.00` vs Competitor Mean `55.27` (**+558.62%**)
  - `health2` (`health_beauty`): Own `330.00` vs Competitor Mean `55.27` (**+497.10%**)
  - `garden8` (`garden_tools`): Own `139.00` vs Competitor Mean `49.90` (**+178.54%**)
  - `cool4` (`cool_stuff`): Own `169.99` vs Competitor Mean `84.95` (**+100.10%**)
  - `watches5` (`watches_gifts`): Own `199.00` vs Competitor Mean `113.77` (**+74.91%**)

## 2. Category-Level Pricing Structure
| Category | Products | Observations | Avg Price | Min Price | Max Price |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `watches_gifts` | 8 | 412 | 150.63 | 77.82 | 348.80 |
| `computers_accessories` | 6 | 276 | 126.06 | 66.34 | 178.06 |
| `cool_stuff` | 5 | 228 | 102.92 | 29.50 | 176.99 |
| `perfumery` | 2 | 104 | 89.35 | 49.99 | 142.50 |
| `health_beauty` | 10 | 520 | 78.90 | 19.99 | 364.00 |
| `bed_bath_table` | 5 | 244 | 77.30 | 39.24 | 215.00 |
| `furniture_decor` | 4 | 192 | 65.37 | 34.58 | 103.23 |
| `garden_tools` | 10 | 640 | 64.06 | 49.90 | 187.85 |
| `consoles_games` | 2 | 88 | 27.03 | 19.90 | 36.20 |

## 3. Data Quality & Limitations
- **Revenue vs Unit Price Audit**: 75 of 676 records show `abs(qty * unit_price - total_price) > 0.05` because `unit_price` is a monthly average across orders while `total_price` sums exact order-item prices. These are preserved and flagged (`PRICE_TOTAL_MISMATCH`), not silently modified.
- **Sample Length**: Monthly series range from 9 to 17 observations per product, limiting seasonal ARIMA modeling and requiring conservative interpretation of elasticity estimates.
- **Live Retailer Data**: No live competitor observations have been ingested yet; the platform is ready for permitted CSV/manual observations via `data/raw/competitor_observations_template.csv` or the React Research Management Console.
