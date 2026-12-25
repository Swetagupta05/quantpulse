# Integration Architecture – QuantPulse

```mermaid
flowchart TB
    subgraph Sources["Data Sources"]
        RCSV["Retail CSV (retail_price.csv)"]
        FAPI["Financial Market Data (yfinance / CSV)"]
    end

    subgraph SharedCore["Shared Quantitative Infrastructure"]
        Ingest["Ingestion & Dataset Registry"]
        Valid["Validation & Cleaning"]
        Exp["Experiment Tracking & Evaluation Framework"]
        DB[("PostgreSQL 18<br/>Shared + Retail + Quant Schemas")]
    end

    subgraph Domains["Domain-Specific Analytics (Strictly Separated)"]
        MP["MarketPulse (Retail)<br/>Benchmarking, Elasticity, Simulator"]
        QL["QuantLab (Finance)<br/>Returns, Indicators, Risk, Portfolio, Backtesting"]
    end

    subgraph Apps["Application Services"]
        API["FastAPI (/api/v1/retail, /quant, /experiments)"]
        ST["Unified Streamlit (3 Workspaces)"]
        React["React + TS Console"]
        AI["Dual-Domain AI Assistant (14 Tools)"]
    end

    Sources --> Ingest --> Valid --> DB
    DB --> MP --> API
    DB --> QL --> API
    Exp --> MP
    Exp --> QL
    API --> ST
    API --> React
    API --> AI
```
