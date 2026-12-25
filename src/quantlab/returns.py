"""Vectorized financial returns and volatility analytics."""

from typing import Dict

import numpy as np
import pandas as pd

ANNUALIZATION_FACTORS: Dict[str, int] = {
    "D": 252,
    "1d": 252,
    "W": 52,
    "1wk": 52,
    "M": 12,
    "ME": 12,
    "1mo": 12,
}


def compute_simple_returns(prices: pd.Series) -> pd.Series:
    """Simple return R_t = (P_t / P_{t-1}) - 1, guarding against non-positive prices."""
    clean = pd.to_numeric(prices, errors="coerce").where(lambda s: s > 0)
    return clean.pct_change()


def compute_log_returns(prices: pd.Series) -> pd.Series:
    """Log return r_t = ln(P_t / P_{t-1}), guarding against non-positive prices."""
    clean = pd.to_numeric(prices, errors="coerce").where(lambda s: s > 0)
    return np.log(clean / clean.shift(1))


def resample_prices(df: pd.DataFrame, date_col: str = "observation_date", price_col: str = "close_price", freq: str = "W") -> pd.Series:
    """Resample price series to daily ('D'), weekly ('W'), or month-end ('ME') frequency."""
    work = df.copy()
    work[date_col] = pd.to_datetime(work[date_col])
    s = work.set_index(date_col)[price_col].astype(float).sort_index()
    if freq in ("D", "1d"):
        return s
    rule = "ME" if freq in ("M", "ME", "1mo") else "W"
    return s.resample(rule).last().dropna()


def compute_volatility_series(
    returns: pd.Series,
    window: int = 21,
    freq: str = "1d",
) -> Dict[str, object]:
    """Compute rolling and annualized historical volatility with documented frequency assumptions."""
    ann_factor = ANNUALIZATION_FACTORS.get(freq, 252)
    clean_ret = returns.dropna()
    rolling_vol = clean_ret.rolling(window=window).std() * np.sqrt(ann_factor)
    hist_vol = float(clean_ret.std(ddof=1) * np.sqrt(ann_factor)) if len(clean_ret) >= 2 else None
    return {
        "annualization_periods": ann_factor,
        "window": window,
        "historical_annualized_volatility": round(hist_vol, 6) if hist_vol is not None else None,
        "latest_rolling_volatility": round(float(rolling_vol.dropna().iloc[-1]), 6)
        if not rolling_vol.dropna().empty
        else None,
        "rolling_series": rolling_vol,
    }
