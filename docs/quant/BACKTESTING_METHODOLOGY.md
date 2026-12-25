# Backtesting Methodology

Implemented in `src/quantlab/backtester.py`:
- **Signal Timing**: Strategy signals computed at close of bar $t$ are shifted by 1 bar (`position = raw_signal.shift(1).fillna(0)`) so trades execute on bar $t+1$, eliminating look-ahead bias.
- **Execution Costs**: Both transaction costs (`transaction_cost_bps`, default 10 bps) and slippage (`slippage_bps`, default 5 bps) are deducted on every position change.
- **Benchmarking**: Every backtest reports gross equity, net equity (after costs), and buy-and-hold benchmark equity alongside total trades and turnover.
- **Disclaimer**: Backtest results are historical simulations and do not imply future profitability.
