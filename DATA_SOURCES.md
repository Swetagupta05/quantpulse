# Data Sources & Provenance Policy

## 1. Historical Benchmark Dataset

- **Dataset Name**: Retail Price Optimization Dataset (`retail_price.csv`)
- **Repository**: https://github.com/ayush714/retail-price-optimization
- **File Path**: `data/raw/retail_price.csv` (immutable raw copy)
- **Verified Audit Summary**:
  - **Records**: 676 monthly product-level observations
  - **Columns**: 30
  - **Unique Products**: 52 (`bed1`..`bed5`, `garden1`..`garden10`, etc.)
  - **Categories**: 9 (`bed_bath_table`, `garden_tools`, `consoles_games`, `health_beauty`, `cool_stuff`, `perfumery`, `computers_accessories`, `watches_gifts`, `furniture_decor`)
  - **Time Range**: January 2017 (`01-01-2017`) to August 2018 (`01-08-2018`), 20 distinct months
  - **Competitor Fields**: `comp_1`, `comp_2`, `comp_3` (with corresponding ratings `ps1`..`ps3` and freight `fp1`..`fp3`)
- **Currency & Semantics Notes**:
  - Derived from Brazilian e-commerce (Olist-style) monthly aggregated retail pricing data; prices are unit-agnostic in the raw CSV (historically BRL in Olist) and are stored as `BRL` (or source-tagged `HISTORICAL_BENCHMARK`) without fabricating USD/INR conversions.
  - **License & Redistribution Note**: The upstream repository (`ayush714/retail-price-optimization`) does not declare an explicit open-source license file, and the underlying Olist dataset on Kaggle is published under CC BY-NC-SA 4.0 (non-commercial, share-alike). `retail_price.csv` is included strictly for non-commercial educational/research reproducibility; for commercial use, supply your own licensed retail CSV via `POST /ingestion/csv`.

## 2. Supplementary Competitor Observation System

- **Research Target**: 30 matched products × up to 4 retailers × 4 weekly observations (~480 expected product-retailer-time combinations).
- **Target Retailers**: Amazon India, Flipkart, Croma, Reliance Digital (or any permitted retailer feed).
- **Compliance & Provenance Rules**:
  - **No unauthorized scraping**: Never bypass authentication, CAPTCHAs, rate limits, or `robots.txt` / Terms of Service restrictions.
  - **No fabricated observations**: MarketPulse AI never generates synthetic competitor prices, URLs, or timestamps as actual market observations.
  - **Supported Workflows**: CSV import (`data/raw/competitor_observations_template.csv`), FastAPI manual observation entry (`POST /observations`), and permitted API/feed adapters.
  - Every observation records `source_type` (`HISTORICAL_BENCHMARK`, `MANUAL_VERIFIED`, `CSV_IMPORT`, `PERMITTED_API`), `verification_status` (`VERIFIED`, `UNVERIFIED`, `SUSPICIOUS`, `REJECTED`), and `matching_confidence` (`0.0` to `1.0`).
