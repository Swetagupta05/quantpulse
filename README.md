# QuantPulse — Unified Quantitative Research & Market Intelligence Platform

## Overview
**QuantPulse** is a modular monolithic platform uniting two independent analytical domains on shared data-engineering, experiment-tracking, API, and dashboard infrastructure:

1. **MarketPulse (Retail Intelligence)** — Competitive price benchmarking, discount analytics, log-log price elasticity, demand forecasting, pricing simulation, and explainable recommendations.
2. **QuantLab (Financial Quantitative Research)** — OHLCV ingestion (`yfinance` / CSV), simple & log returns, annualized volatility, technical indicators (SMA, EMA, RSI, MACD, Bollinger Bands, ATR), correlation/covariance, portfolio & risk analytics (Sharpe, Sortino, Max Drawdown, Calmar, VaR, CVaR), and look-ahead-free strategy backtesting.
3. **Shared Quantitative & ML Infrastructure** — Dataset registry, experiment tracking (`model_experiments`, `model_artifacts`, `evaluation_results`), Scikit-learn, Statsmodels, XGBoost, and PyTorch LSTM sequence modeling.

## Architecture
See [INTEGRATION_ARCHITECTURE.md](docs/integration/INTEGRATION_ARCHITECTURE.md) and [DOMAIN_BOUNDARIES.md](docs/architecture/DOMAIN_BOUNDARIES.md).

## Technology Stack
- **Data & Backend**: Python 3.14, Pandas, NumPy, PostgreSQL, SQLAlchemy 2.0, Alembic, Pydantic, FastAPI, Uvicorn
- **ML & Deep Learning**: Scikit-learn, Statsmodels, XGBoost, PyTorch (LSTM with Dataset/DataLoader, early stopping, checkpointing)
- **Dashboards & UI**: Streamlit (3 Workspaces: MarketPulse 9 pages, QuantLab 11 pages, Research Lab 4 pages), Plotly, React 19 + TypeScript + Vite + Tailwind CSS
- **AI Assistant**: 14 allowlisted analytical tools (7 Retail + 7 QuantLab) with OpenRouter-compatible provider abstraction and offline deterministic mode
- **Quality & Ops**: Pytest, Ruff, Docker / Docker Compose, GitHub Actions CI

## Data Sources
- **Retail**: `data/raw/retail_price.csv` (676 records, 52 products, 9 categories, Jan 2017 – Aug 2018; 75 `PRICE_TOTAL_MISMATCH` warnings preserved transparently).
- **Financial**: `data/raw/quant/{SPY,AAPL,MSFT}_1d.csv` (501 daily OHLCV bars each via `yfinance`, `2024-12-26` to `2026-12-24`).

## Setup & Startup
```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
.venv\Scripts\alembic.exe upgrade head
```
- **FastAPI**: `$env:PYTHONPATH="src"; .venv\Scripts\uvicorn.exe marketpulse.api.main:app --host 0.0.0.0 --port 8000`
- **Streamlit**: `.venv\Scripts\streamlit.exe run streamlit_app/app.py --server.port 8501`
- **React Console**: `cd frontend; npm install; npm run dev`

## Testing
```powershell
.venv\Scripts\pytest.exe
.venv\Scripts\ruff.exe check src tests
cd frontend; npm run build
```

## Empirical Results
- **Retail**: See [BUSINESS_FINDINGS.md](BUSINESS_FINDINGS.md) and [MODEL_EVALUATION.md](MODEL_EVALUATION.md).
- **QuantLab & PyTorch LSTM**: See [docs/quant/MODEL_EVALUATION.md](docs/quant/MODEL_EVALUATION.md).
