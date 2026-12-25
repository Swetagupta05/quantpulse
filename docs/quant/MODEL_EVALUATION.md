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

### Why `pytorch_lstm` has higher directional accuracy (53.12%) but higher RMSE (0.012444) than `naive_zero_return` (0.00%, 0.011710)
1. Under `np.sign(y_true) == np.sign(y_pred)`, `np.sign(0.0)` is `0.0`, which never matches non-zero daily returns (`+1` or `-1`), giving `naive_zero_return` a 0% directional score by definition.
2. `pytorch_lstm` outputs small non-zero predictions (mean bias `+0.002876` during an upward market), capturing ~53% direction while incurring slightly higher squared error from prediction variance.
3. **Reproducibility**: Verified identical test metrics (`mae=0.008494`, `rmse=0.012444`, `directional_accuracy_pct=53.12%`) across two independent runs with `seed=42`.
4. **Alignment**: Both `financial_models.py` (`split_idx = int(n * 0.80)`) and `lstm_experiment.py` (`val_end = int(n * 0.80)`, `v_end = val_end - seq_len`) evaluate on the exact same test observations (`2026-08-10` to `2026-12-23`).

## 3. Expanding-Window Walk-Forward Evaluation (`SPY`, 5 Non-Overlapping Windows)

Evaluated via `src/shared/ml/walk_forward.py` (`min_train_size=200`, `test_window_size=50`, 5 windows, `StandardScaler` fit strictly per training window):

| Model | Windows | RMSE Mean | RMSE Median | RMSE Std | MAE Mean | Dir. Acc. Mean |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `arima_1_0_0` | 5 | 0.008482 | 0.008601 | 0.001560 | 0.006437 | 51.20% |
| `naive_zero_return` | 5 | 0.008491 | 0.008676 | 0.001524 | 0.006412 | 0.00% |
| `random_forest` | 5 | 0.008609 | 0.008458 | 0.001682 | 0.006530 | 45.20% |
| `ridge_regression` | 5 | 0.008760 | 0.009344 | 0.001468 | 0.006695 | 45.20% |
| `xgboost_regressor` | 5 | 0.009199 | 0.008383 | 0.002212 | 0.006932 | 48.00% |
| `naive_last_return` | 5 | 0.013047 | 0.010975 | 0.004394 | 0.011069 | 46.40% |
