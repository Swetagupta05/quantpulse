"""Price volatility and historical trend analysis."""

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np
import pandas as pd


@dataclass
class VolatilityResult:
    observation_count: int
    sufficient_data: bool
    mean_price: Optional[float]
    std_dev: Optional[float]
    variance: Optional[float]
    coeff_variation_pct: Optional[float]
    max_rolling_change_pct: Optional[float]


def compute_volatility_metrics(
    prices: Sequence[float], min_observations: int = 3
) -> VolatilityResult:
    """Compute price volatility metrics, requiring sufficient observations for reliable ranking."""
    clean = [float(p) for p in prices if p is not None and not np.isnan(float(p)) and float(p) > 0]
    n = len(clean)
    if n < min_observations:
        return VolatilityResult(
            observation_count=n,
            sufficient_data=False,
            mean_price=round(float(np.mean(clean)), 2) if n > 0 else None,
            std_dev=None,
            variance=None,
            coeff_variation_pct=None,
            max_rolling_change_pct=None,
        )

    arr = np.array(clean, dtype=float)
    mean_val = float(np.mean(arr))
    std_val = float(np.std(arr, ddof=1))
    var_val = float(np.var(arr, ddof=1))
    cv_pct = (std_val / mean_val) * 100.0 if mean_val > 0 else None

    s = pd.Series(arr)
    pct_changes = s.pct_change().dropna().abs() * 100.0
    max_roll = float(pct_changes.max()) if not pct_changes.empty else 0.0

    return VolatilityResult(
        observation_count=n,
        sufficient_data=True,
        mean_price=round(mean_val, 2),
        std_dev=round(std_val, 4),
        variance=round(var_val, 4),
        coeff_variation_pct=round(cv_pct, 2) if cv_pct is not None else None,
        max_rolling_change_pct=round(max_roll, 2),
    )


def compute_price_trends(df: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    """Compute chronological price trends, moving averages, and period-over-period changes."""
    if df.empty:
        return pd.DataFrame(
            columns=["observation_date", "avg_price", "moving_avg", "pct_change"]
        )

    work = df.copy()
    work["observation_date"] = pd.to_datetime(work["observation_date"])
    agg = (
        work.groupby("observation_date", as_index=False)["price"]
        .mean()
        .rename(columns={"price": "avg_price"})
        .sort_values("observation_date")
        .reset_index(drop=True)
    )
    agg["moving_avg"] = agg["avg_price"].rolling(window=window, min_periods=1).mean().round(2)
    agg["pct_change"] = (agg["avg_price"].pct_change() * 100.0).round(2)
    agg["avg_price"] = agg["avg_price"].round(2)
    return agg
