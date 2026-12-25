"""Portfolio analytics, correlation/covariance matrices, and risk metrics."""

from typing import Dict, List

import numpy as np
import pandas as pd


def compute_risk_metrics(
    returns: pd.Series,
    risk_free_rate: float = 0.04,
    periods_per_year: int = 252,
) -> Dict[str, object]:
    """
    Compute cumulative return, annualized return/vol, Sharpe, Sortino, Max Drawdown,
    Calmar ratio, Historical VaR (95%), and CVaR (95%).
    """
    clean = pd.to_numeric(returns, errors="coerce").dropna().to_numpy(dtype=float)
    n = len(clean)
    if n < 2:
        return {"sufficient_data": False, "n_obs": n}

    cum_curve = np.cumprod(1.0 + clean)
    cum_return = float(cum_curve[-1] - 1.0)
    ann_return = float((cum_curve[-1] ** (periods_per_year / n)) - 1.0) if cum_curve[-1] > 0 else -1.0
    ann_vol = float(np.std(clean, ddof=1) * np.sqrt(periods_per_year))

    rf_per_period = risk_free_rate / periods_per_year
    excess = clean - rf_per_period
    sharpe = float((np.mean(excess) / np.std(excess, ddof=1)) * np.sqrt(periods_per_year)) if np.std(excess, ddof=1) > 0 else 0.0

    downside = np.minimum(0.0, excess)
    downside_dev = float(np.sqrt(np.mean(downside ** 2)) * np.sqrt(periods_per_year))
    sortino = float((ann_return - risk_free_rate) / downside_dev) if downside_dev > 0 else 0.0

    running_max = np.maximum.accumulate(cum_curve)
    drawdowns = (cum_curve - running_max) / running_max
    max_dd = float(np.min(drawdowns))
    calmar = float(ann_return / abs(max_dd)) if max_dd < 0 else 0.0

    var_95 = float(np.percentile(clean, 5))
    tail = clean[clean <= var_95]
    cvar_95 = float(np.mean(tail)) if len(tail) > 0 else var_95

    return {
        "sufficient_data": True,
        "n_obs": n,
        "risk_free_rate": risk_free_rate,
        "periods_per_year": periods_per_year,
        "cumulative_return_pct": round(cum_return * 100.0, 2),
        "annualized_return_pct": round(ann_return * 100.0, 2),
        "annualized_volatility_pct": round(ann_vol * 100.0, 2),
        "sharpe_ratio": round(sharpe, 3),
        "sortino_ratio": round(sortino, 3),
        "max_drawdown_pct": round(max_dd * 100.0, 2),
        "calmar_ratio": round(calmar, 3),
        "var_95_daily_pct": round(var_95 * 100.0, 2),
        "cvar_95_daily_pct": round(cvar_95 * 100.0, 2),
    }


def compute_correlation_and_covariance(
    returns_df: pd.DataFrame,
) -> Dict[str, object]:
    """Compute aligned asset correlation and annualized covariance matrices (inner-join alignment)."""
    aligned = returns_df.dropna(how="any")
    if aligned.empty or len(aligned) < 2:
        return {"sufficient_data": False, "n_aligned_obs": len(aligned)}
    corr = aligned.corr().round(4)
    cov_ann = (aligned.cov() * 252.0).round(6)
    return {
        "sufficient_data": True,
        "n_aligned_obs": len(aligned),
        "alignment_policy": "inner_join_dropna",
        "correlation_matrix": corr.to_dict(),
        "annualized_covariance_matrix": cov_ann.to_dict(),
    }


def analyze_portfolio(
    returns_df: pd.DataFrame,
    weights: Dict[str, float],
    risk_free_rate: float = 0.04,
) -> Dict[str, object]:
    """Compute weighted portfolio return, volatility, and risk metrics."""
    cols: List[str] = [s for s in weights if s in returns_df.columns]
    if not cols:
        raise ValueError("No matching asset symbols in returns DataFrame.")
    w = np.array([weights[s] for s in cols], dtype=float)
    if abs(np.sum(w) - 1.0) > 1e-4:
        w = w / np.sum(w)

    aligned = returns_df[cols].dropna(how="any")
    port_ret = pd.Series(aligned.to_numpy(dtype=float) @ w, index=aligned.index)
    metrics = compute_risk_metrics(port_ret, risk_free_rate=risk_free_rate)
    return {
        "weights_normalized": {s: round(float(wt), 4) for s, wt in zip(cols, w)},
        "rebalance_assumption": "daily_constant_weight_rebalance",
        "metrics": metrics,
    }
