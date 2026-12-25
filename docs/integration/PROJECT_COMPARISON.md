# Project Comparison – MarketPulse AI vs. QuantLab

| Dimension | MarketPulse AI (Existing) | QuantLab (New Domain in QuantPulse) | Shared Infrastructure |
| :--- | :--- | :--- | :--- |
| **Core Entity** | Retail Products & Retailer Listings | Financial Instruments & Exchanges | `data_sources`, `datasets`, `ingestion_runs`, `validation_issues` |
| **Primary Observations** | `price_observations`, `sales_observations` | `ohlcv_observations`, `corporate_actions` | Chronological splitting, missing-value & duplicate checks |
| **Domain Analytics** | Benchmarking, Discounts, Elasticity, Pricing Simulator | Simple/Log Returns, Volatility, SMA/EMA/RSI/MACD/BB/ATR, Risk (Sharpe/Sortino/VaR/CVaR/Drawdown), Portfolio, Backtesting | NumPy/Pandas vectorization, Statsmodels, Scikit-learn, XGBoost, PyTorch |
| **ML Targets** | Monthly unit demand (`qty`) | Next-period return / direction / price level | `model_experiments`, `model_artifacts`, `evaluation_results` |
| **API Namespace** | `/api/v1/retail/*` (+ legacy routes preserved) | `/api/v1/quant/*` | `/api/v1/experiments/*`, `/api/v1/data/*` |
| **Streamlit Workspace** | Workspace 1: MarketPulse (9 pages) | Workspace 2: QuantLab (11 pages) | Workspace 3: Research Laboratory (6 pages) |
