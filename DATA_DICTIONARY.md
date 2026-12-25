# Data Dictionary

## 1. Historical Benchmark Schema (`data/raw/retail_price.csv`)

| Column | Type | Description |
| :--- | :--- | :--- |
| `product_id` | string | Product identifier (e.g., `bed1`, `garden5`) |
| `product_category_name` | string | Product category slug (9 categories) |
| `month_year` | date (`DD-MM-YYYY`) | First day of the observation month |
| `qty` | integer | Units sold in the month |
| `total_price` | decimal | Total monthly sales revenue for the product |
| `freight_price` | decimal | Average/unit freight (shipping) price |
| `unit_price` | decimal | Average selling unit price in the month |
| `product_name_lenght` | integer | Character length of product title (upstream spelling preserved) |
| `product_description_lenght` | integer | Character length of product description |
| `product_photos_qty` | integer | Number of product photos |
| `product_weight_g` | integer | Product weight in grams |
| `product_score` | decimal | Product review score (1.0–5.0) |
| `customers` | integer | Number of customers in the category/period |
| `weekday` | integer | Number of weekdays in the month |
| `weekend` | integer | Number of weekend days in the month |
| `holiday` | integer | Number of holidays in the month |
| `month` | integer | Calendar month (1–12) |
| `year` | integer | Calendar year (2017–2018) |
| `s` | decimal | Upstream seasonality/sales index |
| `volume` | integer | Product package volume (cm³) |
| `comp_1`, `comp_2`, `comp_3` | decimal | Competitor 1, 2, 3 unit prices |
| `ps1`, `ps2`, `ps3` | decimal | Competitor 1, 2, 3 product scores |
| `fp1`, `fp2`, `fp3` | decimal | Competitor 1, 2, 3 freight prices |
| `lag_price` | decimal | Previous period unit price |

## 2. Standard Competitor Observation Schema

Every live or manually verified competitor observation supports:

| Field | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `observation_id` | UUID / string | Unique observation identifier |
| `product_id` | string | Canonical MarketPulse product ID |
| `retailer_id` | string | Canonical retailer code (e.g., `amazon_in`, `flipkart`, `croma`, `reliance_digital`) |
| `retailer_product_name` | string | Exact listing title on the retailer's site |
| `brand` | string | Normalized brand name |
| `model_number` | string | Manufacturer model/part number (nullable) |
| `category` | string | Canonical category name |
| `listed_price` | decimal | MRP / strikethrough price (nullable; required for discount calculation) |
| `selling_price` | decimal | Actual offered price (> 0) |
| `currency` | string(3) | ISO 4217 currency code (e.g., `INR`, `BRL`, `USD`) |
| `shipping_cost` | decimal | Shipping/freight cost (>= 0, nullable) |
| `availability` | string | `IN_STOCK`, `OUT_OF_STOCK`, `LIMITED`, `UNKNOWN` |
| `product_url` | string | Source listing URL |
| `observation_timestamp` | datetime (TZ) | UTC timestamp when price was observed |
| `source_type` | string | `HISTORICAL_BENCHMARK`, `MANUAL_VERIFIED`, `CSV_IMPORT`, `PERMITTED_API` |
| `verification_status` | string | `VERIFIED`, `UNVERIFIED`, `SUSPICIOUS`, `REJECTED` |
| `matching_confidence` | float | Confidence score in `[0.0, 1.0]` |
