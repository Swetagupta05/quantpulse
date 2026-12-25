# QuantLab Data Sources & Provenance

- **Provider**: `yfinance` (Yahoo Finance public market data API) + validated OHLCV CSV ingestion (`src/quantlab/ingestion.py`).
- **Benchmark Instruments**: `SPY`, `AAPL`, `MSFT` (2-year daily OHLCV bars stored as immutable CSVs under `data/raw/quant/` and persisted in `ohlcv_observations`).
- **Adjustment Policy**: `close_price` and `adj_close_price` are stored separately with explicit `is_adjusted` flags; adjusted and unadjusted series are never silently mixed.
- **Validation**: Rejects missing/non-positive prices, `high < low`, OHLC envelope violations (`high < max(open, close)` or `low > min(open, close)`), invalid dates, and duplicate `(instrument_id, observation_date, interval)` records. Never fabricates OHLCV bars.
- **Verification Audit**: `SPY`, `AAPL`, and `MSFT` CSVs each contain 501 bars (`2024-12-26` to `2026-12-24`), `0` duplicate timestamps, `0` OHLC envelope violations, `0` non-positive prices, and `0` gaps > 4 calendar days.
