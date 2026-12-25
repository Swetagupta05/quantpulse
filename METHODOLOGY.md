# Quantitative Methodology

## 1. Competitive Benchmarking
For each matched product, MarketPulse AI compares `own_store` against verified competitor observations:
- **Competitor Mean / Median / Min / Max**: Computed strictly over non-null, positive competitor prices (`> 0`). Missing competitors are excluded rather than imputed with `0`.
- **Price Spread**: `max(comp_prices) - min(comp_prices)`.
- **Own Price Gap**: `own_price - comp_mean`.
- **Percentage Price Gap**: `((own_price - comp_mean) / comp_mean) * 100`.

## 2. Discount Analysis
`discount_percentage = ((listed_price - selling_price) / listed_price) * 100`
Discounts are only computed when a reliable `listed_price > 0` exists and `listed_price >= selling_price`.

## 3. Price Volatility
- Sample standard deviation (`ddof=1`), sample variance, Coefficient of Variation (`CV% = std / mean * 100`), and maximum period-over-period rolling percentage change.
- Requires `>= 3` observations by default; otherwise marked `sufficient_data = False`.

## 4. Price Elasticity Estimation
Estimated via log-log OLS (`statsmodels.api.OLS`):
`log(quantity) = intercept + elasticity * log(price) + controls + error`
Available controls (`seasonality_index`, `customers`) are evaluated when degrees of freedom permit. Results include p-value, R², and explicit observational limitations—never claiming causality from observational data.

## 5. Demand Forecasting
Evaluated on strict chronological train/test splits (default 75% train / 25% holdout):
- **Naive Baseline**: Last observed training quantity.
- **Moving Average (3-period)**.
- **Simple Exponential Smoothing** (`statsmodels`).
- **Ridge Regression** (`scikit-learn`) on time index and unit price.
Metrics: MAE, RMSE, MAPE (for `actual > 0`), and percentage improvement over the Naive Baseline.

## 6. Pricing Scenario Simulator & Recommendations
Constant-elasticity approximation (`Q_new = Q_base * (P_new / P_cur)^elasticity`) across central, conservative, and optimistic bounds. Every recommendation (`MAINTAIN_PRICE`, `REVIEW_ABOVE_MARKET_PRICING`, `INVESTIGATE_UNDERPRICING`, `CONSIDER_PROMOTIONAL_PRICING`, `COLLECT_ADDITIONAL_DATA`, `INSUFFICIENT_EVIDENCE`) includes supporting observations, calculation method, period, confidence, assumptions, and limitations.
