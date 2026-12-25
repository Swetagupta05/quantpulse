# MarketPulse AI – System Architecture

## Overview

**MarketPulse AI** is a modular monolithic competitive market intelligence and pricing decision platform. It separates data acquisition, data engineering, relational persistence, quantitative analytics, API delivery, user interfaces, and AI orchestration into distinct, testable layers.

## Layered Architecture

```mermaid
flowchart TB
    subgraph LayerA["Layer A: Data Sources"]
        CSV["Historical Benchmark CSV<br/>(retail_price.csv)"]
        Manual["Manually Verified<br/>Competitor Observations"]
        Feeds["Permitted Retailer Feeds /<br/>Public Datasets"]
    end

    subgraph LayerB["Layer B: Data Acquisition"]
        Ingest["CSV / API / Manual Ingestion<br/>Source Registry & Run Tracking"]
    end

    subgraph LayerC["Layer C: Data Engineering"]
        Validate["Schema & Business Validation<br/>Normalization & Product Matching<br/>Duplicate & Anomaly Flagging"]
    end

    subgraph LayerD["Layer D: PostgreSQL Database"]
        PG[("PostgreSQL 18<br/>SQLAlchemy 2.0 + Alembic<br/>Normalized Schema & Analytical SQL")]
    end

    subgraph LayerE["Layer E: Quantitative Analytics Engine"]
        Bench["Competitive Benchmarking & Discounts"]
        Trend["Historical Trends & Volatility"]
        ML["Price Elasticity & Demand Forecasting"]
        Sim["Pricing Simulator & Recommendations"]
    end

    subgraph LayerF["Layer F: FastAPI Backend"]
        API["REST API + OpenAPI Docs<br/>Pydantic Schemas + RBAC"]
    end

    subgraph LayerG["Layer G: User Interfaces"]
        ST["Streamlit + Plotly<br/>9-Page Analytical Dashboard"]
        React["React + TypeScript + Vite<br/>Research Management Console"]
    end

    subgraph LayerH["Layer H: AI & Voice"]
        AI["AI Research Assistant<br/>Allowlisted Tool Calling"]
        Voice["Optional Voice Extension<br/>Whisper + Kokoro + FFmpeg"]
    end

    LayerA --> LayerB --> LayerC --> LayerD
    LayerD --> LayerE --> LayerF
    LayerF --> ST
    LayerF --> React
    LayerF --> AI
    Voice -.-> AI
```

## Layer Responsibilities

1. **Layer A – Data Sources**: Preserves raw source files (`data/raw/retail_price.csv`) and supports structured competitor observation templates without fabricating market data.
2. **Layer B – Data Acquisition (`src/marketpulse/ingestion/`)**: Tracks `data_sources` and `ingestion_runs`, computes file/payload hashes for idempotency, and records timestamps and provenance.
3. **Layer C – Data Engineering (`src/marketpulse/pipeline/`)**: Validates schemas, types, currencies, and business rules; separates accepted vs. rejected records; logs `validation_issues`; normalizes brands/titles and computes product matching confidence.
4. **Layer D – Database (`src/marketpulse/db/`)**: Normalized PostgreSQL schema managed with SQLAlchemy 2.0 and Alembic migrations, plus analytical SQL queries using CTEs and window functions.
5. **Layer E – Analytical Engine (`src/marketpulse/analytics/`)**: Pure, reusable Python/Pandas/NumPy/Statsmodels/Scikit-learn modules independent of UI and web frameworks.
6. **Layer F – FastAPI Backend (`src/marketpulse/api/`)**: Dependency-injected routers, service layer, repository layer, structured logging, CORS, and admin key protection for mutating/admin routes.
7. **Layer G – User Interfaces**:
   - `streamlit_app/`: Primary 9-page analytical dashboard powered by FastAPI/DB queries and Plotly.
   - `frontend/`: Supplementary React + TypeScript + Tailwind CSS console for product catalogue, observation submission, matching review, suspicious record approval, and data source management.
8. **Layer H – AI & Optional Voice (`src/marketpulse/ai/`, `src/marketpulse/voice/`)**: Provider-abstracted tool-calling assistant (OpenRouter-compatible + deterministic offline fallback) restricted to allowlisted analytical tools—never unrestricted SQL. Voice extension (Whisper/Kokoro/FFmpeg) is strictly optional and isolated.
