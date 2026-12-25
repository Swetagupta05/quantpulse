# QuantLab Model Evaluation & Backtest Results

All metrics below were computed on real 2-year daily OHLCV data (`2024-12-26` to `2026-12-24`, 501 bars per instrument) retrieved via `yfinance` (`data/raw/quant/{SPY,AAPL,MSFT}_1d.csv`).

## 1. Risk & SMA(20,50) Backtest Summary (10 bps cost + 5 bps slippage)

| Symbol | Cum. Return | Ann. Return | Ann. Vol | Sharpe | Max DD | SMA(20,50) Net Equity | Buy & Hold Equity | Trades |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `SPY` | +23.10% | +11.04% | 17.78% | 0.452 | -19.00% | $120,071.13 | $123,096.74 | 4 |
| `AAPL` | +33.45% | +15.66% | 29.19% | 0.506 | -32.54% | $119,418.73 | $133,453.03 | 14 |
| `MSFT` | +6.51% | +3.23% | 30.33% | 0.122 | -34.91% | $92,797.11 | $106,509.79 | 8 |

## 2. Next-Day Return Forecasting Comparison (`SPY`, Chronological Holdout)

Test period: `2026-08-10` to `2026-12-23` (strictly out-of-sample, scaler fit on training split only).

| Model | MAE | RMSE | R² | Directional Accuracy |
| :--- | :---: | :---: | :---: | :---: |
| `naive_zero_return` (Baseline) | **0.007944** | **0.011710** | -0.0011 | 0.00% |
| `arima_1_0_0` | 0.008025 | 0.011755 | -0.0088 | 45.83% |
| `ridge_regression` | 0.008102 | 0.011926 | -0.0384 | 48.96% |
| `random_forest` | 0.008249 | 0.012189 | -0.0846 | 42.71% |
| `pytorch_lstm` (`seq_len=20`, 20 epochs) | 0.008494 | 0.012444 | -0.1305 | **53.12%** |
| `xgboost_regressor` | 0.008963 | 0.013586 | -0.3475 | **53.12%** |

**Key Empirical Finding**: Consistent with financial econometrics, `naive_zero_return` achieves the lowest point-prediction RMSE (`0.011710`) on daily equity returns, while `pytorch_lstm` and `xgboost_regressor` achieve `53.12%` directional accuracy. Neither model claims predictive alpha.
