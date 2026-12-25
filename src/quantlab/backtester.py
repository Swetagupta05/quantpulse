"""Look-ahead-free strategy backtesting engine with transaction costs and slippage."""

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

from quantlab.indicators import compute_sma
from quantlab.risk import compute_risk_metrics


@dataclass
class BacktestResult:
    strategy_name: str
    initial_capital: float
    final_equity_gross: float
    final_equity_net: float
    benchmark_final_equity: float
    total_trades: int
    turnover: float
    exposure_pct: float
    metrics_net: Dict[str, object]
    metrics_gross: Dict[str, object]
    benchmark_metrics: Dict[str, object]
    equity_curve: List[Dict[str, object]]
    trades: List[Dict[str, object]]
    execution_assumptions: str


def run_sma_crossover_backtest(
    df: pd.DataFrame,
    fast_window: int = 20,
    slow_window: int = 50,
    initial_capital: float = 100000.0,
    transaction_cost_bps: float = 10.0,
    slippage_bps: float = 5.0,
) -> BacktestResult:
    """
    Backtest a long/flat SMA crossover strategy without look-ahead bias:
      - Signal computed at close of day t.
      - Position applied to return of day t+1 via .shift(1).
    """
    work = df.sort_values("observation_date").reset_index(drop=True).copy()
    close = pd.to_numeric(work["close_price"], errors="coerce")
    if close.isna().any() or (close <= 0).any():
        work = work.loc[close.notna() & (close > 0)].reset_index(drop=True)
        close = work["close_price"].astype(float)
    if len(work) < 2:
        raise ValueError("Insufficient valid positive close prices for backtesting.")
    sma_fast = compute_sma(close, fast_window)
    sma_slow = compute_sma(close, slow_window)

    raw_signal = (sma_fast > sma_slow).astype(int)
    # Shift by 1 bar to prevent look-ahead bias
    position = raw_signal.shift(1).fillna(0).astype(int)
    asset_ret = close.pct_change().fillna(0.0)

    pos_change = position.diff().abs().fillna(0.0)
    total_cost_rate = (transaction_cost_bps + slippage_bps) / 10000.0

    gross_ret = position * asset_ret
    net_ret = gross_ret - (pos_change * total_cost_rate)

    gross_eq = initial_capital * (1.0 + gross_ret).cumprod()
    net_eq = initial_capital * (1.0 + net_ret).cumprod()
    bench_eq = initial_capital * (1.0 + asset_ret).cumprod()

    trades: List[Dict[str, object]] = []
    for idx in range(1, len(work)):
        if position.iloc[idx] != position.iloc[idx - 1]:
            side = "BUY" if position.iloc[idx] == 1 else "SELL"
            px = float(close.iloc[idx])
            eq_val = float(net_eq.iloc[idx])
            trades.append(
                {
                    "date": str(work["observation_date"].iloc[idx])[:10],
                    "side": side,
                    "price": round(px, 4),
                    "cost_paid": round(eq_val * total_cost_rate, 2),
                }
            )

    curve = [
        {
            "date": str(work["observation_date"].iloc[i])[:10],
            "net_equity": round(float(net_eq.iloc[i]), 2),
            "gross_equity": round(float(gross_eq.iloc[i]), 2),
            "benchmark_equity": round(float(bench_eq.iloc[i]), 2),
        }
        for i in range(len(work))
    ]

    return BacktestResult(
        strategy_name=f"SMA_Crossover_{fast_window}_{slow_window}",
        initial_capital=initial_capital,
        final_equity_gross=round(float(gross_eq.iloc[-1]), 2),
        final_equity_net=round(float(net_eq.iloc[-1]), 2),
        benchmark_final_equity=round(float(bench_eq.iloc[-1]), 2),
        total_trades=len(trades),
        turnover=round(float(pos_change.sum()), 2),
        exposure_pct=round(float(position.mean() * 100.0), 2),
        metrics_net=compute_risk_metrics(net_ret),
        metrics_gross=compute_risk_metrics(gross_ret),
        benchmark_metrics=compute_risk_metrics(asset_ret),
        equity_curve=curve,
        trades=trades,
        execution_assumptions=(
            f"Signal at t close executed at t+1; long/flat; "
            f"cost={transaction_cost_bps}bps + slippage={slippage_bps}bps per side. "
            "Past backtest performance does not imply future returns."
        ),
    )
