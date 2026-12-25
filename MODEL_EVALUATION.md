# Model Evaluation – MarketPulse AI

All metrics below were computed directly on `data/raw/retail_price.csv` using chronological train/test splits (75% train / 25% holdout) and `statsmodels` OLS log-log regression with controls (`seasonality_index`, `customers`).

## 1. Price Elasticity Estimation (Log-Log OLS)

| Product | n (Months) | Elasticity | p-value | R² | Interpretation & Caveat |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `bed1` | 16 | -13.9282 | 0.0004 | 0.7730 | Strong negative price-demand association; observational data only (not causal). |
| `garden5` | 14 | -2.3622 | 0.5173 | 0.0715 | Statistically insignificant (p > 0.05); high demand variance. |
| `watches1` | 17 | -1.9213 | 0.0980 | 0.6962 | Moderate negative slope; borderline significance (p = 0.098). |
| `health1` | 9 | N/A | N/A | N/A | Correctly refused: < 2 distinct price points in sample. |

## 2. Demand Forecasting (Chronological Holdout)

| Product | Best Model | Best MAE | Best RMSE | Naive MAE | Baseline Improvement |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `bed1` | `naive_baseline` | 6.000 | 6.124 | 6.000 | 0.00% |
| `garden5` | `exponential_smoothing` | 8.500 | 8.588 | 9.000 | +5.56% |
| `watches1` | `ridge_regression` | 7.684 | 8.873 | 9.500 | +19.11% |
| `health1` | `naive_baseline` / `exponential_smoothing` | 4.000 | 4.123 | 4.000 | 0.00% |

**Key Takeaway**: Simple baselines (`naive_baseline`, `exponential_smoothing`) are competitive on short monthly retail series (9–17 observations); Ridge regression only outperforms when price variation and trend are informative (`watches1`, +19.11%).

## 3. AI Market Research Assistant Evaluation (30 Questions)

Evaluated via `src/marketpulse/ai/evaluator.py` in offline deterministic tool-orchestration mode:
- **Tool Selection Accuracy**: `100.0%` (30/30)
- **Numerical Correctness**: `100.0%` (30/30)
- **Citation Correctness**: `100.0%` (30/30)
- **Unsupported Claim Rate**: `0.0%` (0/30)
- **Error / Out-of-Scope Handling**: `100.0%` (30/30)
