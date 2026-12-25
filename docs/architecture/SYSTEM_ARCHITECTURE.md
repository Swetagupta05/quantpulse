# QuantPulse System Architecture

QuantPulse is a modular monolithic quantitative research and market intelligence platform uniting:
1. **MarketPulse** (`src/marketpulse/`): Retail competitive pricing, elasticity, demand forecasting, and pricing simulation.
2. **QuantLab** (`src/quantlab/`): Financial OHLCV ingestion, returns, volatility, technical indicators, risk/portfolio analytics, and look-ahead-free backtesting.
3. **Shared Infrastructure** (`src/shared/`): Dataset registry, experiment tracking, chronological evaluation, XGBoost/Scikit-learn/Statsmodels/PyTorch LSTM pipelines, FastAPI, Streamlit, and React.

See [INTEGRATION_ARCHITECTURE.md](../integration/INTEGRATION_ARCHITECTURE.md) for the full Mermaid system diagram.
