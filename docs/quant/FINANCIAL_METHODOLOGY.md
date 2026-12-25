# Financial Quantitative Methodology

- **Simple Return**: $R_t = \frac{P_t}{P_{t-1}} - 1$
- **Log Return**: $r_t = \ln\left(\frac{P_t}{P_{t-1}}\right)$
- **Annualized Volatility**: $\sigma_{\text{ann}} = \sigma_{\text{period}} \times \sqrt{N}$ where $N = 252$ (daily), $52$ (weekly), or $12$ (monthly).
- **Technical Indicators** (`src/quantlab/indicators.py`): SMA, EMA, Wilder RSI(14), MACD(12,26,9), Bollinger Bands(20, 2$\sigma$), and ATR(14) with strict warm-up `NaN` preservation and zero look-ahead bias.
- **Correlation & Covariance**: Computed on inner-joined aligned return series (`dropna(how="any")`).
