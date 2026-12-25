# Database Design – MarketPulse AI

## Entity-Relationship Overview

```mermaid
erDiagram
    categories ||--o{ products : contains
    brands ||--o{ products : manufactures
    products ||--o{ retailer_product_listings : listed_as
    retailers ||--o{ retailer_product_listings : hosts
    products ||--o{ product_matches : canonical
    retailer_product_listings ||--o{ product_matches : candidate
    products ||--o{ price_observations : has_price
    retailers ||--o{ price_observations : observed_at
    ingestion_runs ||--o{ price_observations : ingests
    products ||--o{ sales_observations : has_sales
    ingestion_runs ||--o{ sales_observations : ingests
    data_sources ||--o{ ingestion_runs : triggers
    ingestion_runs ||--o{ validation_issues : logs
    products ||--o{ forecast_runs : forecasts
    products ||--o{ recommendations : recommends
```

## Normalized Tables (14)

1. `categories`: Canonical product categories (`slug`, `display_name`).
2. `brands`: Normalized brands (`name`, `canonical_name`).
3. `products`: Canonical product catalog (`product_code`, `title`, `category_id`, `brand_id`, `model_number`, `sku`, `weight_g`, `volume_cm3`, `avg_score`).
4. `retailers`: Marketplaces & retailers (`retailer_code`, `name`, `domain`, `is_own_store`).
5. `retailer_product_listings`: Retailer-specific listing metadata (`product_id`, `retailer_id`, `retailer_product_name`, `product_url`, `sku_at_retailer`).
6. `product_matches`: Matching audit & manual review queue (`listing_id`, `matched_product_id`, `confidence`, `match_method`, `review_status`, `reviewed_by`).
7. `price_observations`: Timestamped price & discount observations (`product_id`, `retailer_id`, `ingestion_run_id`, `listed_price`, `selling_price`, `currency`, `shipping_cost`, `availability`, `observation_timestamp`, `source_type`, `verification_status`, `matching_confidence`).
8. `sales_observations`: Historical monthly sales & demand records (`product_id`, `ingestion_run_id`, `observation_date`, `qty`, `total_price`, `unit_price`, `freight_price`, `customers`, `weekday`, `weekend`, `holiday`, `seasonality_index`, `lag_price`).
9. `data_sources`: Registered datasets and permitted feeds (`source_code`, `name`, `source_type`, `attribution_url`, `description`).
10. `ingestion_runs`: Idempotent run tracking (`data_source_id`, `file_hash`, `status`, `total_rows`, `accepted_rows`, `rejected_rows`, `duplicate_rows`, `started_at`, `completed_at`).
11. `validation_issues`: Row-level errors & anomaly warnings (`ingestion_run_id`, `row_index`, `issue_type`, `severity`, `field_name`, `message`, `resolution_status`).
12. `forecast_runs`: Saved demand model configurations & evaluation metrics (`product_id`, `model_name`, `train_size`, `test_size`, `mae`, `rmse`, `mape`, `baseline_improvement`, `config_json`).
13. `recommendations`: Explainable pricing recommendations (`product_id`, `action`, `current_price`, `recommended_price`, `confidence_level`, `calculation_method`, `evidence_json`, `assumptions`, `limitations`).
14. `research_reports`: Generated analytical reports (`report_type`, `title`, `parameters_json`, `summary_markdown`, `created_at`).
