# Integration Decisions

1. **Package Layout**: Preserve `src/marketpulse/` intact so zero existing imports or tests break; add `src/shared/` (shared DB/ML/experiment infrastructure) and `src/quantlab/` (financial research domain) under `src/`.
2. **Database Namespace**: Keep all 14 MarketPulse tables intact, add shared experiment/dataset tables and QuantLab tables in Alembic revision `0002_quantpulse_integration`.
3. **Strict Domain Separation**: Never mix retail price observations with financial OHLCV observations, or pricing simulations with trading backtests.
4. **Backwards-Compatible API**: Keep existing MarketPulse root routes (`/products`, `/analytics/*`, etc.) working while adding clean `/api/v1/retail/*`, `/api/v1/quant/*`, `/api/v1/experiments/*`, and `/api/v1/data/*` routers.
5. **Real Financial Data**: Fetch real historical daily OHLCV data for liquid benchmark instruments (e.g., `SPY`, `AAPL`, `MSFT`, `GOOGL`, `QQQ`) via `yfinance` and persist to `data/raw/quant/` as immutable CSVs + database records; never fabricate OHLCV data.
