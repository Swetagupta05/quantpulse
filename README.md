# QuantPulse — Unified Quantitative Research & Market Intelligence Platform

## 1. Overview
**QuantPulse** is a modular monolithic platform uniting two independent analytical domains—**MarketPulse** (competitive retail pricing and demand intelligence) and **QuantLab** (financial quantitative research, portfolio analytics, and strategy backtesting)—on shared data-engineering, experiment-tracking, API, and dashboard infrastructure.

## 2. Problem Statement
Retail pricing teams and quantitative financial researchers face parallel engineering challenges:
- Raw datasets arrive with schema drift, timezone inconsistencies, duplicate records, and missing values.
- Time-series evaluations frequently suffer from look-ahead bias, data leakage in scalers, and ungrounded model claims.
- Analytical logic often gets duplicated across notebooks, APIs, and dashboards.

QuantPulse solves this by separating domain-specific quantitative logic from shared ingestion, validation, experiment tracking, and serving layers.

## 3. Two Independent Analytical Domains
- **MarketPulse (Retail Intelligence)** (`src/marketpulse/`): Competitive price benchmarking, discount analysis, price volatility, log-log price elasticity, chronological demand forecasting, interactive pricing scenario simulation, and explainable recommendations.
- **QuantLab (Financial Quantitative Research)** (`src/quantlab/`): Historical OHLCV ingestion (`yfinance` / CSV), simple & log returns, annualized volatility, technical indicators (SMA, EMA, RSI, MACD, Bollinger Bands, ATR), correlation/covariance, portfolio & risk analytics, and look-ahead-free strategy backtesting.

## 4. Architecture Diagram
```mermaid
flowchart TB
    subgraph Sources["Data Sources"]
        RCSV["Retail CSV (retail_price.csv)"]
        FCSV["Financial OHLCV (yfinance / CSV)"]
    end

    subgraph Shared["Shared Infrastructure (src/shared/)"]
        Ingest["Idempotent Ingestion & Dataset Registry"]
        Valid["Schema & OHLC/Business Validation"]
        ML["Experiment Registry & Chronological ML/LSTM"]
        DB[("Relational DB<br/>SQLAlchemy 2.0 + Alembic")]
    end

    subgraph Domains["Domain Analytics (Strictly Separated)"]
        MP["MarketPulse (src/marketpulse/)<br/>Benchmarking, Elasticity, Simulator"]
        QL["QuantLab (src/quantlab/)<br/>Returns, Indicators, Risk, Backtester"]
    end

    subgraph Apps["Application & AI Layer"]
        API["FastAPI (/api/v1/retail, /quant, /experiments)"]
        ST["Streamlit (3 Workspaces, 24 Pages)"]
        React["React + TypeScript Console"]
        AI["AI Assistant (14 Allowlisted Tools)"]
    end

    Sources --> Ingest --> Valid --> DB
    DB --> MP --> API
    DB --> QL --> API
    ML --> MP
    ML --> QL
    API --> ST
    API --> React
    API --> AI
```

## 5. Technology Stack
- **Language & Core**: Python 3.11+ (tested on 3.14.6), Pandas, NumPy, Pydantic v2
- **Database & Migrations**: PostgreSQL / SQLAlchemy 2.0, Alembic (`psycopg[binary]`)
- **ML & Deep Learning**: Scikit-learn, Statsmodels, XGBoost, PyTorch (LSTM with `Dataset`, `DataLoader`, early stopping, checkpointing)
- **Backend & Dashboards**: FastAPI, Uvicorn, Streamlit, Plotly, ReportLab
- **Frontend**: React 19, TypeScript 5.7, Vite 6, Tailwind CSS 4, React Router 7
- **Quality & CI**: Pytest, Ruff, Docker / Docker Compose, GitHub Actions

## 6. Repository Structure
```text
├── alembic/                  # Database migrations (0001_initial, 0002_quantpulse)
├── data/raw/                 # Immutable retail & financial benchmark CSVs
├── docker/                   # API, Streamlit, and Frontend Dockerfiles
├── docs/                     # Architecture, retail, quant, engineering, experiment docs
├── frontend/                 # React + TypeScript + Vite management console
├── src/
│   ├── marketpulse/          # Retail intelligence domain, FastAPI app, AI assistant
│   ├── quantlab/             # Financial research domain, backtester, quant API router
│   └── shared/               # Shared DB models, experiment tracking, ML & LSTM
├── streamlit_app/            # Unified 3-workspace Streamlit + Plotly application
└── tests/                    # Unit, integration, E2E, and verification audit tests
```

## 7. Setup Instructions

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
```

### Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 8. Environment Configuration
Copy `.env.example` to `.env` and set your local values (never commit `.env`):
```bash
cp .env.example .env
```
Key variables: `DATABASE_URL`, `API_ADMIN_KEY`, `CORS_ORIGINS`, `AI_PROVIDER` (`offline` or `openrouter`), `OPENROUTER_API_KEY`.

## 9. Database Configuration and Migrations
> **Verification Status**: Live PostgreSQL **16** (`postgres:16-alpine`) migrations (`alembic upgrade head`) and PostgreSQL-specific integration tests (`tests/test_postgres_integration.py`) are executed continuously in GitHub Actions CI. Local PostgreSQL 18 verification requires configuring your local instance password in `.env`.

When connecting to your PostgreSQL instance:
```powershell
.venv\Scripts\alembic.exe upgrade head
```

## 10. Backend Startup (FastAPI)
```powershell
$env:PYTHONPATH="src"
.venv\Scripts\uvicorn.exe marketpulse.api.main:app --host 0.0.0.0 --port 8000
```
OpenAPI documentation: `http://localhost:8000/docs`.

## 11. Streamlit Startup
```powershell
.venv\Scripts\streamlit.exe run streamlit_app/app.py --server.port 8501
```
Includes **Workspace 1 — MarketPulse** (9 pages), **Workspace 2 — QuantLab** (11 pages), and **Workspace 3 — Research Laboratory** (4 pages).

## 12. React Frontend Startup
```powershell
cd frontend
npm ci
npm run dev
```

## 13. Testing Commands
```powershell
.venv\Scripts\pytest.exe
.venv\Scripts\ruff.exe check src tests
cd frontend && npm ci && npm run build
```

## 14. Data Sources and Provenance
- **Retail Benchmark**: `data/raw/retail_price.csv` from [ayush714/retail-price-optimization](https://github.com/ayush714/retail-price-optimization) — 676 monthly records, 52 products, 9 categories, Jan 2017 – Aug 2018. 75 rows where `abs(qty * unit_price - total_price) > 0.05` are preserved and flagged (`PRICE_TOTAL_MISMATCH`).
- **Financial OHLCV**: `data/raw/quant/{SPY,AAPL,MSFT}_1d.csv` via `yfinance` — 501 daily bars each (`2024-12-26` to `2026-12-24`), 0 duplicate timestamps, 0 OHLC envelope violations.

## 15. Financial Model Evaluation Methodology
- Models (`naive_zero_return`, `naive_last_return`, `arima_1_0_0`, `ridge_regression`, `random_forest`, `xgboost_regressor`, `pytorch_lstm`) are evaluated on strict chronological holdout and 5-window expanding walk-forward splits (`min_train_size=200`, `test_window_size=50`).
- `StandardScaler` is fit exclusively on each training split to prevent data leakage.
- **Empirical Finding**: On daily `SPY` returns (`2026-08-10` to `2026-12-23`), `naive_zero_return` achieved lower RMSE (`0.011710`) than `pytorch_lstm` (`0.012444`), and across 5 walk-forward windows `arima_1_0_0` (`0.008482`) and `naive_zero_return` (`0.008491`) achieved the lowest mean RMSE. No predictive alpha is claimed. See [docs/quant/MODEL_EVALUATION.md](docs/quant/MODEL_EVALUATION.md).

## 16. Backtesting Assumptions
- Signals computed from bar $t$ close are shifted by 1 bar (`shift(1)`) and executed on bar $t+1$ to prevent look-ahead bias.
- Default execution costs: `10 bps` transaction cost + `5 bps` slippage per side.
- Reported gross equity, net equity, and buy-and-hold benchmark are historical simulations, not guarantees of future returns. See [docs/quant/BACKTESTING_METHODOLOGY.md](docs/quant/BACKTESTING_METHODOLOGY.md).

## 17. Risk Metric Definitions
- Annualized using `252` trading days/year (daily), `52` (weekly), or `12` (monthly), with default risk-free rate `4.0%`.
- Includes Cumulative/Annualized Return, Annualized Volatility, Sharpe Ratio, Sortino Ratio, Maximum Drawdown, Calmar Ratio, Historical VaR (95%), and CVaR (95%). See [docs/quant/RISK_METRICS.md](docs/quant/RISK_METRICS.md).

## 18. AI Assistant and 14 Allowlisted Tools
- **Retail (7)**: `get_product_benchmark`, `get_category_trends`, `get_price_volatility`, `get_competitor_comparison`, `get_forecast_metrics`, `simulate_pricing`, `get_data_quality_summary`.
- **QuantLab (7)**: `get_instrument_returns`, `get_volatility_analysis`, `get_correlation_analysis`, `get_portfolio_metrics`, `get_forecast_results`, `get_backtest_metrics`, `get_model_experiment`.
- Unrestricted AI-generated SQL is prohibited; supports OpenRouter-compatible providers and offline deterministic mode.

## 19. Known Limitations
- Live PostgreSQL 18 integration has not yet been executed locally due to unconfigured instance credentials in `.env`.
- Docker is not installed in the local Windows development environment.
- Retail historical series are short (9–17 monthly observations per product), limiting seasonal modeling.

## 20. Roadmap
- Execute live PostgreSQL 18 migration and integration test verification.
- Add permitted live retailer feed adapters alongside manual CSV verification.
- Add optional Whisper/Kokoro voice model weights when audio hardware is present.

## 21. License Status
No license file is currently committed to this repository. All rights reserved by the repository author until an open-source license (e.g., MIT) is explicitly added.
