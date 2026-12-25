# Risk & Performance Metrics

Implemented in `src/quantlab/risk.py`:
- **Cumulative & Annualized Return**: Geometric compounding over $N$ periods ($252$ trading days/year).
- **Sharpe Ratio**: Annualized excess return over `risk_free_rate` (default `4.0%`) divided by annualized excess return volatility.
- **Sortino Ratio**: Excess return divided by annualized downside deviation.
- **Maximum Drawdown**: Minimum peak-to-trough percentage decline on cumulative wealth curve.
- **Calmar Ratio**: Annualized return divided by `|max_drawdown|`.
- **Historical VaR (95%) & CVaR (95%)**: 5th percentile of empirical daily returns and expected shortfall below that threshold.
