# Implementation Roadmap

1. **Phase 0**: Workspace audit & integration planning (Complete).
2. **Phase 1–2**: Shared infrastructure (`datasets`, `model_experiments`, `model_artifacts`, `evaluation_results`) + QuantLab DB models & Alembic migration `0002_quantpulse_integration`.
3. **Phase 3**: QuantLab domain (`src/quantlab/`): real market data ingestion (`yfinance` / CSV), returns, volatility, technical indicators (SMA, EMA, RSI, MACD, Bollinger Bands, ATR), correlation/covariance, risk metrics (Sharpe, Sortino, Max Drawdown, Calmar, VaR, CVaR), portfolio analytics, and look-ahead-free backtesting engine.
4. **Phase 4**: Shared ML & Experiment Framework (`src/shared/ml/`): Scikit-learn, Statsmodels, XGBoost, and PyTorch LSTM sequence experiment with chronological validation and baseline comparison.
5. **Phase 5–6**: FastAPI `/api/v1/{retail,quant,experiments}/*` routers, 3-workspace Streamlit app (MarketPulse + QuantLab + Research Laboratory), and React console updates.
6. **Phase 7–8**: Dual-domain AI assistant (14 tools), comprehensive unit/integration/regression/E2E tests, full documentation suite, and Git commit.
