"""Competitive benchmarking and discount analysis."""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


@dataclass
class BenchmarkResult:
    own_price: Optional[float]
    competitor_count: int
    comp_mean: Optional[float]
    comp_median: Optional[float]
    comp_min: Optional[float]
    comp_max: Optional[float]
    price_spread: Optional[float]
    own_price_gap: Optional[float]
    pct_price_gap: Optional[float]
    lowest_retailer: Optional[str]
    highest_retailer: Optional[str]
    retailer_rankings: List[Dict[str, object]]


def compute_product_benchmark(
    own_price: Optional[float],
    competitor_prices: Dict[str, Optional[float]],
    own_retailer_name: str = "own_store",
) -> BenchmarkResult:
    """Compute competitive price benchmarks, handling missing competitors gracefully."""
    valid_comps = {
        k: float(v)
        for k, v in competitor_prices.items()
        if v is not None and not np.isnan(float(v)) and float(v) > 0
    }

    all_prices: Dict[str, float] = dict(valid_comps)
    if own_price is not None and not np.isnan(float(own_price)) and float(own_price) > 0:
        all_prices[own_retailer_name] = float(own_price)

    rankings = [
        {"rank": idx + 1, "retailer": ret, "price": round(pr, 2)}
        for idx, (ret, pr) in enumerate(sorted(all_prices.items(), key=lambda x: x[1]))
    ]

    if not valid_comps:
        return BenchmarkResult(
            own_price=round(float(own_price), 2) if own_price is not None else None,
            competitor_count=0,
            comp_mean=None,
            comp_median=None,
            comp_min=None,
            comp_max=None,
            price_spread=None,
            own_price_gap=None,
            pct_price_gap=None,
            lowest_retailer=rankings[0]["retailer"] if rankings else None,
            highest_retailer=rankings[-1]["retailer"] if rankings else None,
            retailer_rankings=rankings,
        )

    vals = np.array(list(valid_comps.values()), dtype=float)
    comp_mean = float(np.mean(vals))
    comp_median = float(np.median(vals))
    comp_min = float(np.min(vals))
    comp_max = float(np.max(vals))
    spread = comp_max - comp_min

    gap = None
    pct_gap = None
    if own_price is not None and float(own_price) > 0:
        own_val = float(own_price)
        gap = own_val - comp_mean
        pct_gap = (gap / comp_mean) * 100.0 if comp_mean > 0 else None

    return BenchmarkResult(
        own_price=round(float(own_price), 2) if own_price is not None else None,
        competitor_count=len(valid_comps),
        comp_mean=round(comp_mean, 2),
        comp_median=round(comp_median, 2),
        comp_min=round(comp_min, 2),
        comp_max=round(comp_max, 2),
        price_spread=round(spread, 2),
        own_price_gap=round(gap, 2) if gap is not None else None,
        pct_price_gap=round(pct_gap, 2) if pct_gap is not None else None,
        lowest_retailer=rankings[0]["retailer"] if rankings else None,
        highest_retailer=rankings[-1]["retailer"] if rankings else None,
        retailer_rankings=rankings,
    )


def compute_discount_percentage(
    listed_price: Optional[float], selling_price: Optional[float]
) -> Optional[float]:
    """Calculate discount_percentage = ((listed_price - selling_price) / listed_price) * 100."""
    if listed_price is None or selling_price is None:
        return None
    lp = float(listed_price)
    sp = float(selling_price)
    if lp <= 0 or sp <= 0 or sp > lp:
        return None
    return round(((lp - sp) / lp) * 100.0, 2)


def analyze_discounts(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize discount patterns where reliable listed_price exists."""
    if df.empty or "listed_price" not in df.columns or "selling_price" not in df.columns:
        return pd.DataFrame(
            columns=["retailer_code", "category", "discounted_count", "avg_discount_pct", "max_discount_pct"]
        )

    valid = df[
        df["listed_price"].notna()
        & (df["listed_price"] > 0)
        & (df["selling_price"] > 0)
        & (df["listed_price"] >= df["selling_price"])
    ].copy()
    if valid.empty:
        return pd.DataFrame(
            columns=["retailer_code", "category", "discounted_count", "avg_discount_pct", "max_discount_pct"]
        )

    valid["discount_pct"] = ((valid["listed_price"] - valid["selling_price"]) / valid["listed_price"]) * 100.0
    grouped = (
        valid.groupby(["retailer_code", "category"], as_index=False)
        .agg(
            discounted_count=("discount_pct", "count"),
            avg_discount_pct=("discount_pct", "mean"),
            max_discount_pct=("discount_pct", "max"),
        )
    )
    grouped["avg_discount_pct"] = grouped["avg_discount_pct"].round(2)
    grouped["max_discount_pct"] = grouped["max_discount_pct"].round(2)
    return grouped.sort_values("avg_discount_pct", ascending=False).reset_index(drop=True)
