# API Reference – MarketPulse AI

Base URL: `http://localhost:8000` (interactive OpenAPI docs at `/docs` and `/redoc`).
Administrative/mutating routes require the `X-API-Key` header matching `API_ADMIN_KEY`.

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Health & PostgreSQL connectivity check |
| `GET` | `/overview` | Public | Executive KPIs computed from DB |
| `GET` | `/products` | Public | Paginated & searchable product catalog |
| `POST` | `/products` | Admin | Create canonical product |
| `GET` | `/retailers` | Public | List registered retailers |
| `GET` | `/categories` | Public | Category-wise pricing summary |
| `POST` | `/observations` | Admin | Submit standardized competitor observation |
| `POST` | `/ingestion/csv` | Admin | Upload & idempotently ingest CSV (`historical` or `competitor`) |
| `GET` | `/analytics/benchmark` | Public | Product benchmark or top price gaps |
| `GET` | `/analytics/trends` | Public | Historical price trends & moving averages |
| `GET` | `/analytics/volatility` | Public | Product price volatility metrics |
| `POST` | `/analytics/elasticity` | Public | Log-log price elasticity estimation |
| `POST` | `/forecast` | Public | Chronological demand forecast evaluation |
| `POST` | `/recommendations/simulate` | Public | What-if pricing simulation & recommendation |
| `POST` | `/reports/generate` | Public | Generate & persist research report |
| `POST` | `/ai/query` | Public | Evidence-grounded AI assistant query |
| `GET` | `/data-sources` | Public | Registered sources & recent ingestion runs |
| `GET` | `/validation-issues` | Public | List validation errors & anomaly flags |
| `POST` | `/validation-issues/{id}/resolve` | Admin | Approve or dismiss validation issue |
| `GET` | `/matches` | Public | List product matching review queue |
| `POST` | `/matches/{id}/review` | Admin | Approve or reject product match |
