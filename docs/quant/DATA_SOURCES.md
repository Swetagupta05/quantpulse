# QuantLab Data Sources & Provenance

- **Provider**: `yfinance` (Yahoo Finance public market data API) + validated OHLCV CSV ingestion (`src/quantlab/ingestion.py`).
- **Benchmark Instruments**: `SPY`, `AAPL`, `MSFT` (2-year daily OHLCV bars stored as immutable CSVs under `data/raw/quant/` and persisted in `ohlcv_observations`).
- **Adjustment Policy**: `close_price` and `adj_close_price` are stored separately with explicit `is_adjusted` flags; adjusted and unadjusted series are never silently mixed.
- **Validation**: Rejects missing/non-positive prices, `high < low`, invalid dates, and duplicate `(instrument_id, observation_date, interval)` records. Never fabricates OHLCV bars.
